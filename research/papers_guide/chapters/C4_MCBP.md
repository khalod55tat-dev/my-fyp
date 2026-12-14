# MCBP: A Memory-Compute Efficient LLM Inference Accelerator Leveraging Bit-Slice-enabled Sparsity and Repetitiveness
**Authors / venue / year:** Huizheng Wang, Yousheng Long, Yang Wang, Zichuan Wang, Taiquan Wei, Chao Li, Zhiheng Yue, Jianxun Yang, Shaojun Wei, Yang Hu, Shouyi Yin (Tsinghua University; Shanghai Jiao Tong University; Shanghai AI Laboratory). MICRO 2025 (58th IEEE/ACM International Symposium on Microarchitecture). arXiv 2509.10372. · **Link:** https://arxiv.org/html/2509.10372v1 · **Read from:** full text (HTML; a few passages were garbled by text extraction)

## The problem
LLM inference time is spent in three places: GEMM compute, loading weights, and loading the KV cache (the stored keys and values of all earlier tokens). Which one dominates depends on prompt length. The paper reports that for Llama-7B (batch 4, A100, TensorRT-LLM, 16 decode tokens) at a 1k prompt, weight loading in decode is 52.4% of latency; longer prompts shift the bottleneck to prefill GEMM and decode KV-cache loading. Earlier Transformer accelerators (SpAtten, SOFA, FACT and others) work at the **value level** (whole numbers) and mostly target attention in prefill, so each fixes only one of the three.

Value-level sparsity in LLM weights is low: a weight is zero only if *all* its bits are zero, and the paper reports this is only about 6–7% for some LLMs. But if you look at individual **bits**, the high-order bits of small weights are almost always zero. MCBP exploits this hidden bit-level structure for all three bottlenecks at once.

## Background you need
- **Bit-slice (BS) decomposition.** A k-bit integer weight matrix W can be written as Σ 2^b · W_b, where each W_b is a 0/1 matrix (a *bit-slice* or bit-plane). Multiplying by activations slice by slice and shift-adding gives the exact result. This is **bit-serial** compute.
- **Bit-slice sparsity.** Quantised LLM weights are roughly Gaussian, so most are small. In **sign-magnitude** format (one sign bit plus a magnitude), the high magnitude bits of small numbers are zero. The paper reports bit sparsity averages about 10.1× higher than value sparsity across five LLMs.
- **Bit-slice repetitiveness.** Take m rows of a 0/1 slice. Each column is an m-bit pattern. With m = 4 there are only 16 possible patterns, but there are thousands of columns, so patterns repeat. Repeated patterns can share additions.
- **CAM (content-addressable memory).** A memory you search by content: give it a key, and it tells you in one cycle which entries match.
- **Top-k attention prediction.** Estimate attention scores cheaply (e.g. with only the top bits), keep only the keys likely to matter, and compute full attention for those.

## Key idea in one paragraph
Use **one bit-slice representation everywhere**. (1) **BRCR** (BS-Repetitiveness-enabled Computation Reduction): in each 4-row group of a weight bit-slice, add together all activations whose columns share the same 4-bit pattern (merge), then expand the 16 merged sums into the 4 outputs (reconstruct); this shares additions and skips zero columns. (2) **BSTC** (BS-Sparsity-enabled Two-state Coding): compress mostly-zero slices losslessly, a zero 4-bit column becomes a single '0' bit. (3) **BGPP** (Bit-Grained Progressive Prediction): fetch keys one bit-plane at a time, most significant first, and drop keys whose partial score already shows they cannot matter. BRCR cuts compute, BSTC cuts weight traffic, BGPP cuts KV-cache traffic.

## How it works — architecture and microarchitecture

### 1. BRCR algorithm (for GEMM)
1. Split the k-bit weights into k slices. Take groups of m = 4 rows.
2. **Merge:** for each column in the group, read its 4-bit pattern p. Add that column's activation into bucket Z[p]. Pattern 0000 is skipped. Z has 2^4 = 16 entries.
3. **Reconstruct:** the 4 outputs are row-sums over patterns: output row r = Σ over patterns p with bit r set of Z[p]. The paper bounds this at m·2^(m−1) additions (32 for m = 4).
4. The paper's total: k·(H·(1 − bs) + m·2^(m−1)) additions, versus k·H·m·(1 − bs) for plain bit-serial, where H is the number of columns and bs the bit sparsity. Merge cost no longer grows with m.
5. **Why m = 4:** compute reduction rises up to m = 5 then falls (2^m reconstruction cost grows); compression peaks at m = 4; and 4 divides most hidden sizes.

### 2. CAM-based BRCR engine (the PE)
- The paper's Table 3 lists 20 PE clusters, 160 PEs. Each **PE** has one **512 B CAM**, 16 index converters, 16 **add-merge units (AMUs)** and 1 **reconstruction unit (RU)**. Clusters have 8 PEs working on bit-slices in parallel.
- **Matching:** each 4-bit column pattern is stored in the CAM, split into high and low 2-bit halves (four entries each). A search key is matched in one cycle on both halves and the results are ANDed into a bitmap of matching columns. The key 0000 is clock-gated (never searched), which is how zero columns are skipped for free.
- **AMUs:** using the bitmap, matched activations are steered (MUX/deMUX) into group-sum buffer (GSB) registers, i.e. the 16 Z buckets.
- **RU:** a fixed datapath that computes the 4 outputs from the 16 buckets in a reordered sequence with bound registers. The paper reports this cuts switching by up to 75% in one adder. One RU is time-shared across 16 AMUs, because reconstruction happens once per group while merging happens every column.
- **Shift-add:** each slice result is shifted by its bit weight and accumulated. The paper reports bit-shift overhead is 17%.

### 3. BSTC codec (for weight memory)
- Weights are stored sign-magnitude. Only slices 3–7 are compressed; slices 1, 2 and 8 stay raw because their sparsity is too low. The paper reports compression only pays off above about 65% sparsity.
- **Encoder:** a 4-bit comparator and MUX. Zero column → '0'. Non-zero column → '1' + 4 data bits (e.g. 0001 → 10001).
- **Decoder:** a 1-bit comparator, a 5-bit serial-in parallel-out register and a leading-one eliminator. A '0' emits 0000.
- **Layout:** weights split along the hidden dimension into sub-matrices in separate banks; each bank is 64 columns × 1024 rows, addressed by a 6-bit column and 10-bit row address.
- The paper reports the codec is 6.2% of area and 10% of core power.

### 4. BGPP unit (for KV cache)
- 16 bit-serial inner-product units compute Q (1×64) × K (64×16) using 64 AND-based adder trees. A sign decision unit before the trees handles sign-magnitude.
- Round r: compute partial scores from the bits fetched so far, take the row maximum, set threshold θ = max − α_r × radius (radius default 3), and mask out keys below θ. Only survivors fetch their next bit-plane.
- 4 clock-gated progressive filters, a threshold-update module (serial max/min) and a clipping module that outputs the mask.
- This is the only **lossy** part; α trades accuracy for sparsity.

### 5. Top level and memory
- Controller, data fetcher, BSTC decoders, CAM-based BRCR unit, BGPP unit, and an auxiliary processing unit (FP16 special functions by LUT + polynomial, quantiser FP16↔INT8, embedding lookup).
- SRAM: 384 KB token, 768 KB weight, 96 KB temp, 1248 KB total. Off-chip HBM2, 8 × 128-bit channels at 2 GHz, 8 GB.
- Dataflow: **output-stationary**, tiles T_M = 64, T_K = 256, T_N = 32.
- GEMMs are INT8; non-linear ops FP16.

## Worked example
*Illustrative (my numbers).* One 4-row group of one bit-slice, 6 columns, activations a = (3, 5, 2, 7, 4, 1).
Column patterns (rows r0..r3 as bits): col0 = 1010, col1 = 0000, col2 = 1010, col3 = 0110, col4 = 1010, col5 = 0110.
1. **Merge:** col1 is 0000 → skipped. Z[1010] = 3 + 2 + 4 = 9. Z[0110] = 7 + 1 = 8. (3 additions, versus counting every 1-bit: 2+0+2+2+2+2 = 10 additions for plain bit-serial.)
2. **Reconstruct:** pattern 1010 has bits on r0 and r2; 0110 has bits on r1 and r2.
   r0 = 9, r1 = 8, r2 = 9 + 8 = 17, r3 = 0.
3. **Check row r2** directly: columns with r2 = 1 are col0, col2, col3, col4, col5 → 3+2+7+4+1 = 17. Correct.
4. The 4 results are shifted by this slice's bit weight and added to the outputs.
Savings grow with more columns, because there are at most 16 patterns no matter how wide the matrix is.

## Results the paper reports
- **Implementation:** TSMC 28 nm, 1 GHz, 9.52 mm², 2.395 W total including HBM (DRAM about 48% of power). RTL synthesis plus simulation, not silicon.
- **Models:** Llama-7B, Llama-13B, Qwen-7B, Bloom-1B7, OPT-1B3.
- **Versus A100:** average 8.72× (standard) and 9.43× (aggressive) speed-up; 29.2× and 31.1× energy efficiency.
- **Versus accelerators:** abstract reports 35×, 5.2× and 3.2× energy savings over SpAtten, FACT and SOFA. Decode average 4.8× speed-up; prefill average 6.2× on MBPP.
- **Breakdown of energy gain:** BRCR 4.24×, BSTC 2.98×, BGPP 2.44×.
- **Memory access reduction** 75.8% average; computation reduction up to 72.4%.
- **Table 4:** MCBP 54,463 GOPS and 22,740 GOPS/W, versus SOFA 24,423 GOPS / 7183 GOPS/W.
- **Hardware ablation vs systolic array:** CAM adds 25% area and 47% power to the BRCR unit, but BRCR overall cuts area 45% and power 72%.
- **Accuracy (Llama-7B):** MMLU FP16 35.1%, INT8 34.7%, MCBP-S 34.6%, MCBP-A 34.1%; WikiText-2 perplexity 5.68 / 5.73 / 5.75 / 5.80.

## Limitations and open questions
- BGPP is lossy; the aggressive setting accepts about 1% accuracy loss.
- The gains need a custom ASIC; the paper reports running the algorithm naively on a GPU gives only 1.03× speed-up.
- Some numbers differ between sections of the paper (e.g. 20 vs 16 PE clusters; 3.2× vs 12.8× versus SOFA; different sparsity ratios). Quote with care.
- Evaluated with INT8 weights mainly; for PTQ INT4, the paper reports BRCR saves 51% compute versus 80% for INT8, so the benefit shrinks as bits drop.
- Simulated, not fabricated.

## What it means for BitSieve
- **Closest cousin in spirit.** Both are bit-plane machines with no multipliers in the lanes. MCBP uses 1-bit slices and groups 4 *rows*; BitSieve uses 2-bit chunks and a 4-value operand bus. Both shift-add slice results.
- **Low-bit weights cut MCBP's advantage.** MCBP's tricks feed on sparsity in the high bits of INT8 weights. BitSieve's weights are already low-bit, where MCBP itself reports smaller gains (51% at INT4). This is a good argument for why BitSieve does not need BRCR-style merging.
- **Zero skipping.** MCBP clock-gates the 0000 key. BitSieve's bus already has a "0" operand; gating the accumulator enable when the code is 00 is a cheap power idea worth noting.
- **BGPP vs online softmax.** BGPP prunes keys by MSB-first scores; BitSieve's VU does exact online softmax. BGPP could be future work for long contexts.
- **Related-work row:** yes, as the leading bit-slice ASIC (MICRO 2025), contrasted on platform (28 nm ASIC + HBM2 vs KV260 FPGA + DDR4) and on lossy KV pruning.

## Diagram
```mermaid
flowchart TB
  HBM["HBM2<br/>BSTC-coded weights, KV bit-planes"]
  subgraph MEM["On-chip SRAM 1248 KB"]
    WS["Weight SRAM 768 KB"]
    TS["Token SRAM 384 KB"]
  end
  DEC["BSTC decoder<br/>0 to 0000, 1xxxx to xxxx"]
  subgraph PE["BRCR PE"]
    CAM["CAM 512 B<br/>match 4-bit pattern"]
    AMU["16 add-merge units<br/>bucket sums Z"]
    RU["Reconstruction unit<br/>16 buckets to 4 rows"]
  end
  SH["Shift-add over bit-slices<br/>output-stationary"]
  BGPP["BGPP unit<br/>MSB-first key filtering"]
  APU["APU<br/>FP16 softmax, quantiser"]
  HBM --> WS
  WS --> DEC
  DEC --> CAM
  TS -->|"activations"| AMU
  CAM -->|"match bitmap"| AMU
  AMU --> RU
  RU --> SH
  HBM -->|"key bit-planes"| BGPP
  BGPP -->|"surviving keys"| APU
  SH --> APU
```
