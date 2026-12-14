# FlexLLM: Composable HLS Library for Flexible Hybrid LLM Accelerator Design
**Authors / venue / year:** Jiahao Zhang, Zifan He, Yizhou Sun, Jason Cong (UCLA); Nicholas Fraser, Michaela Blott (AMD, Dublin). arXiv preprint 2601.15710 (cs.AR), January 2026. No venue is named. · **Link:** https://arxiv.org/html/2601.15710v1 · **Read from:** full text (HTML; the later part covering detailed HMT results and the conclusion was not read)

## The problem
LLM inference has two phases with opposite needs. **Prefill** is compute-bound (many tokens, big matrix multiplies). **Decode** is memory-bandwidth-bound (one token, every weight read once). A single fixed accelerator architecture ends up tuned for one and wasteful for the other.

Building FPGA LLM accelerators by hand is also slow. The paper cites over 100K lines of RTL and 1–2 year development cycles. And many FPGA designs use naive integer quantisation: the paper says INT4 SmoothQuant or GPTQ pushes Llama 3.2-1B perplexity above 100 on WikiText-2, i.e. the model becomes unusable. FlexLLM aims to make it quick to build an accelerator whose prefill and decode parts are each tuned separately, with modern quantisation built in.

## Background you need
- **HLS (high-level synthesis).** Describing hardware in C/C++ and letting a tool produce RTL. Pragmas control pipelining and parallelism. **II (initiation interval)** = clock cycles between accepting new inputs; II = 1 means one new input per cycle.
- **TAPA.** A UCLA HLS framework for task-parallel dataflow designs (tasks connected by FIFOs), with better floorplanning and frequency than plain Vitis HLS.
- **Temporal architecture.** A few large shared engines are reused for every layer in turn. Small area, but intermediate data often goes off-chip (FlightLLM is the paper's example).
- **Spatial (dataflow) architecture.** Each layer gets its own hardware module and data streams between them on-chip. No off-chip round-trips, but if one module is slower the others stall (FINN, hls4ml, Allo, StreamTensor).
- **Hybrid.** Mix both (SSR, InTAR), but prior hybrids use one configuration for both phases.
- **Rotation-based quantisation (SpinQuant) and Fast Hadamard Transform (FHT).** Multiply activations and weights by an orthogonal matrix so outliers are spread out and low-bit quantisation loses less accuracy. FHT is a fast way to apply one such matrix.
- **ILP (integer linear programming).** An optimisation method used here to choose parallelism parameters under resource limits.

## Key idea in one paragraph
Provide a **library of parameterised HLS modules** (linear layers, non-linear layers, quantisers) that can be composed into a **stage-customised hybrid** accelerator: the prefill part and the decode part are built from the same modules but with different parallelism and different temporal/spatial reuse choices. Prefill uses 2D systolic arrays fed by many tokens at once; decode uses several 1D arrays that split one long dot product. Parameters are tuned by ILP and analytic latency/bandwidth models. Quantisation (including rotation and FHT) is a module too, so accuracy-preserving schemes such as SpinQuant drop in. The paper claims it is the first to support stage-customised hybrid designs.

## How it works — architecture and microarchitecture

### 1. Library modules (the paper's Table III)
1. **Linear layer.** Parameters: data type, token parallelism (TP, prefill), block parallelism (BP, decode), weight parallelism (WP), number of heads, maximum dimensions.
   - *Prefill form:* a **2D systolic array of TP × WP PEs** at II = 1. TP tokens and WP weight columns are processed each cycle. *Why:* prefill has many tokens, so each weight read can be reused TP times.
   - *Decode form:* **BP sets of 1D systolic arrays, each with WP/BP PEs**. *Why:* decode has one token, so there is no token reuse; instead, the same WP multipliers are arranged to split the weight stream into BP parallel blocks, keeping all PEs busy from one vector.
2. **Non-linear layers** (RoPE, Softmax, LayerNorm and others). They share the TP/BP and head-parallelism settings so they keep pace with the linear layers.
3. **Quantiser / dequantiser.** Static or dynamic scales; symmetric or asymmetric; per-tensor, per-token or per-channel. Includes rotation and FHT for outliers.
4. The paper reports the library is over 10K lines of parameterised code.

### 2. Prefill architecture
1. Q and K projections share one linear module and one RoPE module; V and O projections share another (temporal reuse). *Why:* these pairs have the same shape, so sharing halves hardware.
2. K and V are written to off-chip HBM (they form the KV cache).
3. Everything else is a fully pipelined streaming dataflow (spatial).
4. TP and WP are chosen by ILP under resource and bandwidth limits, using the paper's latency/bandwidth models.

### 3. Decode architecture
1. Quantisation, linear and non-linear modules are reused temporally across layers.
2. Inside multi-head attention, modules stay in dataflow form, using parallelism within the token's vector and overlap between heads.
3. Very large linear modules are split into identical sub-modules. *Why:* smaller, identical blocks are easier to place on the FPGA and reach a higher clock.

### 4. Quantisation case study (Llama 3.2-1B + SpinQuant)
- Boundary rotations are absorbed into neighbouring weights (so they cost nothing at run time).
- Attention is INT8 (static symmetric per-tensor); other linear layers INT4 (dynamic asymmetric per-token); lm_head INT4. Final scheme **W4A4KV8**.
- WikiText-2 perplexity: BF16 8.94; original SpinQuant 13.30; dynamic INT8 attention 12.07; static INT8 attention 12.28; final 12.68.

### 5. HMT plug-in (long context)
The Hierarchical Memory Transformer compresses past context segments into memory embeddings and retrieves them by memory attention, so long-context cost grows linearly rather than quadratically. It is added as a plug-in module.

### 6. Platforms
AMD Alveo U280 (measured) and AMD Alveo V80 (estimated; the paper marks these with an asterisk).

## Worked example
*Illustrative (my numbers), showing why prefill and decode use different shapes of the same multipliers.*
Suppose the budget is 64 multipliers and a layer has K = 2048 inputs, N = 2048 outputs.
- **Prefill, 128 tokens, TP = 8, WP = 8 (2D array of 64 PEs):** each cycle, 8 tokens meet 8 weights. Each weight read from memory is used 8 times. Total MACs = 128 × 2048 × 2048 ≈ 537M; at 64 per cycle that is about 8.4M cycles.
- **Decode, 1 token:** the same 8×8 2D array would have only 1 of 8 token rows busy, so 8 of 64 PEs work. Using the paper's decode form with WP = 64 and BP = 8 gives 8 sets of 1D arrays with 64/8 = 8 PEs each. Each set takes a different block of the weight stream, so all 64 PEs work on the single token's dot products. Speed is then limited by how fast weights arrive from HBM, not by idle PEs.
- The point: the same multipliers, rearranged per phase, avoid the 8× idle loss in decode.

## Results the paper reports
- **U280 (measured):** prefill 304 MHz, 1.65 s per 1k tokens; decode 292 MHz, 6.94 s per 1k tokens; HMT 290 MHz, 8.44 ms per segment. Prefill uses 66% CLB, 29% DSP, 39% LUT, 24% FF, 35% BRAM, 11% URAM; decode uses 76% CLB, 18% DSP, 44% LUT, 28% FF, 41% BRAM, 15% URAM.
- **V80 (estimated):** prefill 0.61 s per 1k tokens, decode 1.68 s per 1k tokens, HMT 6.50 ms per segment, all at 300 MHz.
- **Versus NVIDIA A100 running BF16:** U280 gives 1.29× end-to-end speed-up, 1.64× decode throughput and 3.14× energy efficiency; V80 (projected) gives 4.71×, 6.55× and 4.13×.
- **HMT:** 23.23× lower prefill latency; context window extended by over 64×; 1.10× (U280) / 4.86× (V80) lower end-to-end latency; 5.21× / 6.27× energy efficiency; under 7.5% resource and 0.6% latency overhead.
- **Effort:** Llama 3.2-1B design about 600 lines of code and about 4 person-weeks; SpinQuant modules about 200 lines and 1 person-week; HMT about 200 lines and 1 person-week; whole system under 1K lines of C++ and under two months.

## Limitations and open questions
- Only Llama 3.2-1B is evaluated end-to-end.
- V80 results are projections, not measurements.
- The baseline is A100 in BF16, not in INT4/INT8, so the speed-up partly reflects lower precision.
- Decode on U280 is slow in absolute terms (6.94 s per 1k tokens, about 7 ms per token) and uses the most fabric (76% CLB).
- The paper says the library will be open-sourced on publication; it was not yet available.
- PE internals (e.g. how an INT4 multiply is mapped to DSP or LUT) are not described in the part I read.

## What it means for BitSieve
- **Methodology reference rather than a datapath rival.** FlexLLM is about *how* to build and tune FPGA LLM accelerators in HLS. If BitSieve is written in HLS, this is the main citation for "parameterised HLS modules with per-phase parallelism".
- **Decode form matches BitSieve.** FlexLLM's decode linear layer uses BP parallel 1D arrays splitting one token's dot products, which is close to BitSieve's 4 slices × 64 lanes working on one token. FlexLLM uses multipliers (DSPs) in those PEs; BitSieve uses multiplier-free select-and-add lanes. That is the key difference to state.
- **Quantisation lesson.** FlexLLM's evidence that naive INT4 breaks a 1B model (perplexity above 100) and that rotation (SpinQuant) fixes much of it is relevant to BitSieve's 2-bit chunked weights with 8-bit scales: BitSieve's accuracy story should name its quantiser.
- **Benchmark.** Both target Llama-class 1B models on AMD FPGAs, so FlexLLM's U280 decode figure (about 7 ms per token) is a useful, honest yardstick, noting the U280 has HBM and the KV260 does not.
- **Related-work row:** yes.

## Diagram
```mermaid
flowchart TB
  subgraph LIB["FlexLLM HLS library on TAPA"]
    LIN["Linear module<br/>TP, BP, WP params"]
    NL["Non-linear modules<br/>RoPE, Softmax, LayerNorm"]
    QZ["Quantiser and dequantiser<br/>rotation, FHT"]
  end
  ILP["ILP plus latency models<br/>choose TP and WP"]
  subgraph PRE["Prefill design"]
    P2D["2D systolic array<br/>TP x WP PEs, II 1"]
    PSH["Shared QK and VO modules<br/>streaming dataflow"]
  end
  subgraph DEC["Decode design"]
    D1D["BP sets of 1D arrays<br/>WP over BP PEs each"]
    DMHA["MHA dataflow<br/>head overlap"]
  end
  HBM["HBM<br/>weights and KV cache"]
  HMT["HMT plug-in<br/>memory attention"]
  LIB --> PRE
  LIB --> DEC
  ILP -.-> PRE
  P2D --> PSH
  PSH -->|"K and V"| HBM
  HBM --> D1D
  D1D --> DMHA
  HMT -.-> PRE
```
