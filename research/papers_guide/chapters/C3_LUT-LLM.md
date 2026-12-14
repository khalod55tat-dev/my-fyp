# LUT-LLM: Efficient Large Language Model Inference with Memory-based Computations on FPGAs
**Authors / venue / year:** Zifan He (UCLA), Shengyu Ye, Rui Ma, Yang Wang (Microsoft Research), Jason Cong (UCLA). arXiv preprint 2511.06174 (cs.AR), v1 Nov 2025, v2 revised Mar 2026. No venue is named on the page. · **Link:** https://arxiv.org/html/2511.06174v2 · **Read from:** full text (HTML v2; the extracted text did not include the per-resource utilisation table or the exact buffer sizes)

## The problem
FPGAs have far fewer arithmetic units than GPUs. The paper argues that recent GPU software and hardware improvements have narrowed the efficiency gap that used to favour FPGAs for LLM inference. What FPGAs *do* have in abundance is **distributed on-chip memory**: thousands of small block RAMs (BRAM), larger UltraRAMs (URAM), and LUTs that can be used as tiny RAMs (LUTRAM). The question is whether LLM inference can be shifted from "arithmetic" to "memory lookups" so the FPGA's strongest resource does the work.

Earlier memory-based (lookup) accelerators only handled networks with under about 10 million parameters. The paper names two challenges for scaling to LLMs: (C1) lookup tables become huge and inefficient at scale, and (C2) LLM-specific problems, especially that **centroid search** (finding which codebook entry an activation is closest to) is hard to pipeline in decode. The paper says LUT-DLA's single-pipeline centroid search becomes the decode bottleneck.

## Background you need
- **Vector quantisation (VQ).** Group v numbers into a short vector and replace it with the index of the nearest *centroid* in a codebook. Here v = 2.
- **Weight VQ** uses a codebook of c_w centroids per group of G vectors. **Activation VQ** uses c_a centroids. The paper gives equivalent bit-widths log(c_w)/v for weights and log(c_a)/v for activations. With c_w = 16, v = 2 that is 2 bits per weight; with c_a = 64, v = 2 it is 3 bits per activation (my arithmetic from the paper's formula).
- **Memory-based compute.** If both operands come from small sets, every possible product (or dot product) can be stored, and "compute" becomes "read". The paper quotes that a memory-based multiply-accumulate uses "only 3.8 pJ in 7 nm", which it reports is 2.4× less than the arithmetic version.
- **HLS (high-level synthesis).** Writing hardware in C++ and letting a tool (here Vitis HLS with the TAPA framework) generate RTL.
- **Chebyshev (L∞) distance.** The largest absolute coordinate difference; cheaper than Euclidean because it needs no squaring.

## Key idea in one paragraph
Quantise **both** activations and weights with VQ (activation-weight co-quantisation). Then for each group, every pair (activation centroid, weight centroid) has a fixed dot product that can be **precomputed into a 2D table** (rows = activation centroids, columns = weight centroids). At run time the chip (1) finds the nearest activation centroid for each input group, (2) uses that index to fetch one *row* of the table, and (3) uses each weight's index to pick entries out of that row and add them. The paper's cycle model example shows why both are needed: weight-only VQ took 1090 cycles, activation-only 8256, co-quantisation 569 (for M = 512, D = 32, G = 256, c_w = 16, v = 2, L = 1, C = 64).

## How it works — architecture and microarchitecture

### 1. Top level
1. **LUTLinear engine** for all linear layers, with a global on-chip buffer.
2. **Dataflow attention engine:** two FP32 GEMM/GEMV engines that compute softmax(QKᵀ)V, with RoPE and softmax between them. Attention is *not* done by lookup.
3. **Two special-function units** for SwiGLU and LayerNorm.
4. KV cache: streamed to HBM during prefill; in decode it is prefetched while the first linear projection runs.

### 2. Inside the LUTLinear engine
The engine is a chain of four blocks:
1. **BPCSU — bandwidth-aware parallel centroid search unit.** For each 2-element activation group it finds the nearest of c_a = 64 centroids using Chebyshev distance. Distance PEs (dPEs) are arranged as several **pipeline chains feeding a small reduction tree**, rather than one long chain (slow to finish) or one full binary tree (too wide). For Qwen3-1.7B with c_a = 64 and c_w = 16 the chain length is l = 16, giving a **16×4 array of dPEs with a 2-level reduction tree** per BPCSU. *Why (my reading of 16 × 4 = 64):* each chain walks through 16 centroids; 4 chains in parallel cover 64; the tree picks the best of 4. The parallelism is sized so the search keeps up with the bandwidth at which lookup tables arrive.
2. **2D-PSum — 2D lookup-table prefix-sum engine.** It uses the activation centroid index to fetch one **row** of the 2D table (that row holds "this activation centroid · every weight centroid"). Multiplexers then use each weight's centroid index to pick its entry from the row. Registers are duplicated to cut fan-out (one register driving many MUXes is slow on FPGAs). Results are accumulated by a **SIMD adder cascaded across engines**.
3. **Accumulator** sums partial results across groups.
4. **Dequantiser** converts outputs to FP32 for the attention and special-function units.

### 3. Where the tables live
The 2D table buffer is spread across **BRAM, URAM and LUTRAM**. The paper reports tables are INT8. Because tables are big (the paper's roofline notes naive activation VQ needs tables and codebooks 16× larger than FP16 weights), most tables stream from HBM. The paper reports 32 HBM channels read lookup tables and weight indices, 4 carry inputs, and 4 carry outputs and KV cache; each channel is 256 bits wide; effective table-loading bandwidth is 250 GB/s.

### 4. Spatial-temporal hybrid
LUTLinear is reused *sequentially* (temporal) across all linear layers, while attention runs as a *spatial dataflow* pipeline. The paper reports this saves 14% on-chip resources versus a fully sequential design.

### 5. Platform and model
AMD Alveo V80 (7 nm), 250 MHz. Toolchain: Vitis HLS 2024.2 with TAPA, RapidStream floorplanning, Vivado 2024.2. The paper reports all resource types are at or below 50% use except CLBs at 80%. Model: Qwen3-1.7B with G = 512, v = 2, c_w = 16, c_a = 64. The paper reports training the quantised model took about 10 A100 GPU hours instead of over 1,000.

## Worked example
*Illustrative (my numbers; tiny codebooks).*
Activation codebook (v = 2): a0 = (0, 0), a1 = (1, 1), a2 = (2, −1). Weight codebook: w0 = (1, 0), w1 = (0, 1), w2 = (1, −1).
Precomputed 2D table T[a][w] = a·w:
- row a0: 0, 0, 0
- row a1: 1, 1, 0
- row a2: 2, −1, 3
Input group x = (1.8, −0.7).
1. **Centroid search (Chebyshev):** to a0: max(1.8, 0.7) = 1.8; to a1: max(0.8, 1.7) = 1.7; to a2: max(0.2, 0.3) = 0.3. Nearest is a2.
2. **Row fetch:** read row a2 = (2, −1, 3) once.
3. **Column select:** three output neurons with weight indices w2, w0, w1 get 3, 2, −1.
4. **Accumulate** into each neuron's sum.
The exact products would be 1.8+0.7 = 2.5, 1.8, −0.7, so the result is approximate; that is the accuracy cost of quantising activations.

## Results the paper reports
- **Arithmetic:** the abstract reports arithmetic operations reduced by 4×.
- **Versus GPUs (geomean):** 3.29× lower latency than AMD MI210 (INT8); 1.46× speed-up over A100 FP16; 1.21× over A100 INT8; 1.10× decode speed-up over A100 INT4. Energy efficiency 6.6× higher than MI210 and 3.05–5.94× higher than A100 (tokens per joule). The abstract summarises 1.10–3.29× faster and 3.05–6.60× more energy efficient than GPUs.
- **Extrapolated to Qwen3-32B:** 1.2× over A100 INT8, but 0.8× against A100 INT4.
- **Versus FPGA accelerators:** the paper reports 5.6× and 1.9× faster than Allo and InTAR, and 1.6× faster end-to-end than FlightLLM.
- **Accuracy:** geomean drop of 1.8% versus SpinQuant.
- **Platform figures (from the paper's table):** V80 250 MHz, 819 GB/s, 190 W peak.

## Limitations and open questions
- Only Qwen3-1.7B is prototyped.
- Lookup tables are large; the design depends on the V80's very wide HBM (250 GB/s just for tables). This does not transfer to a DDR4-only board.
- Attention and non-linear ops stay in floating point.
- The paper admits gains against INT4 GPUs may not hold for larger models (0.8× at 32B).
- Activation VQ needs a retrained/calibrated model.
- I could not see the exact LUT/FF/DSP/BRAM/URAM counts in the extracted text.

## What it means for BitSieve
- **Shared philosophy, different balance.** LUT-LLM says "FPGAs should use memory, not DSPs". BitSieve also avoids DSP multiplies in the lanes but uses *logic* (MUX + shift + add) instead of RAM tables. BitSieve's table is only 4 entries and is regenerated each activation, so it never leaves the fabric. LUT-LLM's tables are big and stream from HBM.
- **Activation quantisation.** BitSieve keeps activations exact (x, 2x, 3x are exact integers), so it avoids LUT-LLM's activation-VQ error and its centroid search. That is a clean point of contrast.
- **Bandwidth reality.** LUT-LLM relies on 32 HBM channels; the KV260 has a single DDR4 interface. This supports BitSieve's choice of a tiny on-the-fly table.
- **Related-work row:** yes, as the main "memory-based FPGA LLM" comparison, with the platform gap (V80 HBM vs KV260 DDR4) stated.
- **Idea to borrow:** the "chains plus small reduction tree" pattern is a nice general way to size a search or reduction to the input rate.

## Diagram
```mermaid
flowchart LR
  HBM["HBM<br/>tables, weight indices, KV"]
  subgraph LUTL["LUTLinear engine"]
    BPCSU["BPCSU<br/>16 x 4 dPE chains<br/>Chebyshev distance"]
    PSUM["2D-PSum<br/>fetch table row<br/>MUX by weight index"]
    ACC["SIMD accumulator"]
    DQ["Dequantiser to FP32"]
  end
  TBUF["2D table buffer<br/>BRAM, URAM, LUTRAM"]
  subgraph ATT["Dataflow attention engine"]
    QK["FP32 QK GEMV<br/>RoPE, softmax"]
    AV["FP32 AV GEMV"]
  end
  SFU["SFUs<br/>SwiGLU, LayerNorm"]
  HBM --> TBUF
  BPCSU -->|"activation centroid index"| PSUM
  TBUF -->|"one row"| PSUM
  HBM -->|"weight centroid indices"| PSUM
  PSUM --> ACC
  ACC --> DQ
  DQ --> QK
  QK --> AV
  AV --> SFU
```
