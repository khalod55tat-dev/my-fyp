# EVA: Accelerating LLM Decoding via an Efficient Vector Quantization Architecture
**Authors / venue / year:** Bowen Duan, Cong Guo, Chiyue Wei, Haoxuan Shan, Yuzhe Fu, Xinhua Chen, Yifan Xu, Ziyue Zhang, Changchun Zhou, Hai Li, Yiran Chen (Duke University). arXiv preprint 2605.24144 (cs.AR), May 2026. No venue is named. Code: github.com/dbw6/Eva · **Link:** https://arxiv.org/html/2605.24144v1 · **Read from:** full text (HTML; the last part, after Table X of the scaling study, was not read)

## The problem
During LLM decoding, one token is produced at a time. For a single user (batch 1) every linear layer is a **GEMV** (matrix × vector). A GEMV reads every weight once and does only one multiply-add with it, so it is **memory-bound**: the chip waits for DRAM, and a large multiply array built for GEMM sits mostly idle.

**Vector quantisation (VQ)** compresses weights very hard (2–4 bits per weight) by replacing groups of weights with indices into a shared table of representative vectors (a *codebook*). This cuts DRAM traffic. But decoding the weights means looking up the codebook at random addresses. Many lanes hitting the same memory bank in one cycle cause **bank conflicts** (a bank can serve only one address per cycle). The paper notes that VQ can even run *slower* than FP16 on GPUs. Earlier LUT accelerators avoid conflicts by copying or broadcasting the codebook to every lane, which, the paper says, limits them to about 16 codebook entries. That is far too small for good VQ (which wants 256 entries or more).

## Background you need
- **Vector quantisation.** Split each weight row into short vectors of d elements (d = 8 here). Each vector is replaced by an n-bit index (n = 8) into a codebook of 2^n = 256 centroids (each centroid is a d-element FP16 vector).
- **Additive VQ (AQLM style).** Use C codebooks (C = 2 to 4) and add the C chosen centroids together. Effective bits per weight is q = C·n/d. With d = 8, n = 8: C = 2 → 2 bits, C = 3 → 3 bits, C = 4 → 4 bits.
- **Systolic array.** A grid of multiply-accumulate PEs that pass operands to neighbours each cycle. Good at GEMM, poor at GEMV because only one row/column is busy.
- **Weight-stationary / input-stationary.** Which operand stays fixed in each PE while the others stream past.
- **Epilogue.** Extra work done after the main GEMM, before writing results.

## Key idea in one paragraph
Do the multiply **before** decoding the weights. Instead of rebuilding the weight matrix W from the codebook B and then computing W·x, EVA reshapes the input x into a V×d matrix X (V = K/d groups) and computes **O = X·B**, an "output codebook" of size V×256. Entry O[v, j] is "input group v dotted with centroid j". Every possible product the layer could need is now precomputed. The real output is then obtained by **looking up** O with the weight indices and **adding** the selected values (no multipliers). Three things follow: (1) the GEMV becomes a real GEMM with M = V rows (the paper says typically over 512), so the systolic array is busy; (2) each lookup fetches one FP16 scalar instead of an 8-element centroid, cutting lookup bandwidth by d = 8×; (3) each row v of O lives in its own memory bank, so lookups across v never conflict.

## How it works — architecture and microarchitecture

### 1. The maths, step by step
1. Weight row has K inputs, split into V = K/d vectors. Each vector has C indices, each 8 bits.
2. Input x (length K) is reshaped to X with V rows and d = 8 columns.
3. GEMM: O = X·B, with B the codebook (d × 256). O is V × 256.
4. For output neuron i, for each group v and codebook c: read O_c[v, I_c[i, v]] and add. Sum over v and c gives y_i.
The paper reports that for N ≈ 4096 output neurons the operation count falls about 16× (N / 2^n = 4096/256), because the 256 dot products per group are shared by all 4096 outputs.

### 2. Compute core: reconfigurable systolic array
- The base array is **32×32 INT8, weight-stationary**. It is used for prefill in INT8.
- For VQ decode the array is reconfigured to **32×8 FP16, input-stationary** (the "mixed-precision unit").
- **FP16 from INT8 hardware:** each FP16 multiply is split into four INT8 multiplies on the mantissa parts. A small 6-bit adder handles exponents and XOR gates handle signs. An alignment unit lines up the products, and the existing INT32 accumulator is reused. *Why:* one array serves both INT8 prefill and FP16 VQ-GEMM, with small added logic.

### 3. Epilogue units (EUs)
- There are **4 EUs**. Each performs an 8-bit index lookup into the output codebook (256 entries) followed by add-only reduction. No multipliers.
- Each tile reads v = 32 weight indices in parallel and fetches FP16 values from the output codebook.
- Each EU has **32 adders**, each accumulating d = 8 dot-product results. With C = 2, the 32 adders process 32·d/C = 128 weight elements.
- Two accumulation modes: a **vertical 32-input adder tree** for single-codebook execution, and **diagonal accumulation** for reducing across codebooks C0–C3 in parallel.
- **Conflict-free banking:** rows of O are assigned to dedicated memory banks, so the 32 parallel lookups (one per group v) go to 32 different banks. Two lookups to the same row never happen in the same cycle.
- The EU runs in parallel with the GEMM pipeline (the next tile's O is computed while the EU consumes the current one).

### 4. Tiling and buffers
- Tile parameters v = 32, d = 8. Input tiles and weight-index tiles stream from DRAM. The weight codebook and output codebook stay in on-chip SRAM.
- Buffers total **528 KB**: 16 KB weight codebook, 256 KB weight, 32 KB input, 192 KB output codebook, 32 KB output.
- Off-chip: DDR4, 4 channels × 16 GB/s = 64 GB/s.
- **Why 4 EUs:** the paper reports latency stops improving beyond 4 EUs. Four EUs consume 4 × 32 = 128 weight indices per cycle, which matches 64 GB/s at 500 MHz (my check: 128 one-byte indices per cycle × 500 MHz = 64 GB/s).
- **Why 256 centroids:** one VQ-GEMM tile takes 256 cycles while an EU pass for N = 4096 takes 4096 cycles, so the EU is the critical path; larger codebooks would make the GEMM side dominate and waste centroids.

### 5. Implementation
TSMC 28 nm, Cadence Genus synthesis, 500 MHz; SRAM by CACTI 7.0; DRAM by DRAMsim3; performance from a simulator built on ANT's open-source simulator.

## Worked example
*Illustrative (my numbers; d = 2 and a 4-entry codebook to keep it small).*
Input x = (1, 2, 3, 4). Split into V = 2 groups: X = [[1, 2], [3, 4]].
Codebook B has 4 centroids: c0 = (1, 0), c1 = (0, 1), c2 = (1, 1), c3 = (1, −1).
1. **GEMM:** O = X·B.
   - Row 0 (group [1,2]): c0→1, c1→2, c2→3, c3→−1.
   - Row 1 (group [3,4]): c0→3, c1→4, c2→7, c3→−1.
2. **Weights as indices:** output neuron y0 has indices (2, 1), i.e. its weights are c2 for group 0 and c1 for group 1 → weights (1,1,0,1). Neuron y1 has indices (3, 0) → weights (1,−1,1,0).
3. **Epilogue:** y0 = O[0][2] + O[1][1] = 3 + 4 = 7. Check: 1+2+0+4 = 7. y1 = O[0][3] + O[1][0] = −1 + 3 = 2. Check: 1−2+3+0 = 2.
The two lookups for one neuron go to row 0 and row 1, which are in different banks, so they never conflict. With thousands of neurons, the 8 dot products in O are reused thousands of times.

## Results the paper reports
- **Hardware (28 nm, 500 MHz, 528 KB, 64 GB/s, Table VIII):** EVA 1.414 mm², 3.117 W on-chip, 498.49 GOPs, 352.54 GOPs/mm², 159.94 GOPs/W. For comparison the paper lists a plain systolic array at 1.256 mm², 1.647 W, 15.75 GOPs, and FIGLUT at 1.582 mm², 4.037 W, 44.49 GOPs.
- **Speed (single-batch FC layers):** EVA-A16W2 is 31.56× faster than a systolic array, 32.53× than ANT, 33.50× than FIGNA and 11.17× than FIGLUT.
- **Energy efficiency:** 12.48× (SA), 15.96× (ANT), 14.96× (FIGNA), 7.17× (FIGLUT).
- **End-to-end (Dolly, LLaMA-2-7B):** 17.06× average decode speed-up over baselines; 8.20× to 24.49× end-to-end.
- **MoE:** 1.13× to 2.28× on Arxiv (prefill-heavy); 5.01× to 18.92× on GSM8K (decode-heavy).
- **Accuracy (WikiText-2 perplexity):** LLaMA-2-7B FP16 5.12, EVA 4-bit 5.43, 2-bit 6.69; LLaMA-2-13B FP16 4.57, 4-bit 4.76, 2-bit 5.63.
- **Area note:** the paper says the EUs add about 3.5% of PE-array area when the EU count is small.

## Limitations and open questions
- Only the first Transformer block of each model is simulated.
- If 2^n > N (more centroids than output neurons), many entries of O are never used: "spurious" multiplications.
- The paper reports that above batch 32, EVA-A16W2 has higher latency and energy than EVA-A8W8; the trick is a batch-1/small-batch win.
- EVA does not have the smallest area or power among the compared designs.
- Attention stays in FP16 and is not accelerated by the VQ path.
- It needs a VQ-quantised model (AQLM etc.), which is costly to produce.

## What it means for BitSieve
- **Same principle as BitSieve's bus.** BitSieve precomputes {0, x, 2x, 3x} once and lets the 2-bit code pick one. EVA precomputes X·B (all group × centroid products) and lets an 8-bit index pick one. Both turn multiplies into "select and add". EVA is the extreme version: precompute per 8-element *group* instead of per scalar.
- **Bank conflicts.** BitSieve avoids them entirely by broadcasting (every lane sees all 4 values on wires). EVA cannot broadcast 256 values, so it banks by row. This is a good thesis point: BitSieve's tiny table is what allows a pure broadcast.
- **Batch-1 match.** EVA targets exactly BitSieve's regime (single-batch decode). It is a strong related-work row, with the caveat that it is an ASIC simulation at 28 nm with 64 GB/s DDR4, versus BitSieve's KV260.
- **Idea to borrow:** EVA's argument for EU count (match index consumption to DRAM bandwidth) is the same sizing argument BitSieve should make: 4 slices × 64 lanes × 2 bits per cycle versus the KV260 DDR4 bandwidth.

## Diagram
```mermaid
flowchart LR
  subgraph DRAM["DDR4 64 GB/s"]
    XIN["Input x<br/>reshaped V x 8"]
    IDX["Weight indices<br/>8-bit, C codebooks"]
  end
  subgraph CORE["Reconfigurable systolic array"]
    SA["32 x 8 FP16 mode<br/>built from INT8 PEs"]
  end
  WC["Weight codebook SRAM<br/>16 KB, 256 centroids"]
  OC["Output codebook SRAM<br/>192 KB, one bank per row"]
  subgraph EPI["4 Epilogue units"]
    LK["32 parallel lookups<br/>conflict-free"]
    ADD["32 adders<br/>tree or diagonal sum"]
  end
  OUTB["Output buffer 32 KB"]
  XIN --> SA
  WC --> SA
  SA -->|"O = X times B"| OC
  IDX -->|"index"| LK
  OC --> LK
  LK --> ADD
  ADD --> OUTB
```
