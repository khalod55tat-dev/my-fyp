# TeLLMe v2: An Efficient End-to-End Ternary LLM Prefill and Decode Accelerator with Table-Lookup Matmul on Edge FPGAs
**Authors / venue / year:** Ye Qiao, Zhiheng Chen, Yifan Zhang, Yian Wang, Sitao Huang (University of California, Irvine). arXiv:2510.15926v2, 21 Oct 2025. The page's conference field is blank. An earlier version is "TeLLMe: An Energy-Efficient Ternary LLM Accelerator for Prefill and Decode on Edge FPGAs", arXiv:2504.16266. · **Link:** https://arxiv.org/html/2510.15926v2 · **Read from:** full text (arXiv HTML)

## The problem
Most edge-FPGA LLM accelerators (B1, B2, B3) focus on **decode** and ignore **prefill**, the phase that processes the user's prompt before the first output token. On a long prompt, prefill can dominate the wait the user feels. This wait is called **TTFT, time-to-first-token**. Prefill is compute-heavy (matrix × matrix), so a decode-only design that is good at streaming weights is poor at it.

At the same time, even 4-bit weights need DSP multipliers and a lot of bandwidth. **Ternary** models such as BitNet b1.58 restrict every weight to {−1, 0, +1}. Then "multiply" becomes add, subtract or skip, and the weight takes about 1.58 bits. The question is how to build one low-power KV260 design that handles **both** prefill and decode for a ternary model end to end. The paper says earlier table-lookup FPGA work targeted convolutions or small models.

## Background you need
- **Ternary weights / BitNet b1.58.** Weights are in {−1, 0, +1}, and log2(3) ≈ 1.58 bits of information each. A dot product becomes a signed sum of selected activations. Here activations are 8-bit ("W1.58-A8").
- **Table-lookup (TL) matmul.** Take G weights at a time. With ternary weights there are only 3^G possible patterns. For a fixed group of G activations, **precompute all 3^G possible signed sums once**. Each weight group then becomes a table **index**, and the dot product becomes "look up and add". With G = 3 there are 27 entries.
- **LUTRAM / distributed RAM.** FPGA LUTs can act as tiny, fast RAMs. They are ideal for many small tables that must be read in parallel.
- **URAM.** UltraRAM, the large on-chip SRAM blocks in UltraScale+. The paper reports each as 72 bits × 4096 deep. The XCK26 has 64 of them.
- **Online softmax / FlashAttention.** Softmax can be computed in one streaming pass by keeping a running max and running sum and rescaling as new scores arrive. The full N×N score matrix is never stored.
- **Causal mask.** In prefill, token *i* may attend only to tokens ≤ *i*, so half the score matrix is unused.
- **RoPE, RMSNorm, ABSMAX quantisation.** ABSMAX quantisation scales activations by their maximum absolute value so they fit in INT8.
- **HLS dataflow.** In Vitis HLS (High-Level Synthesis, C++ to RTL), a "dataflow" region runs functions as concurrent pipelined stages connected by streams.

## Key idea in one paragraph
TeLLMe v2 replaces multipliers with **table lookups**. Ternary weights are grouped in threes and encoded as **5-bit indices** (27 patterns fit in 5 bits). The 27 possible partial sums of each 3-activation group are precomputed once by small adder/subtractor trees into LUTRAM tables. Each weight group then becomes "index → read → accumulate". The tables are duplicated so that **448 lookups happen per cycle**. Weight indices stream from DDR into URAM per linear layer, so the TL engine always has its next indices ready. Around this engine sit fused element-wise units (dequantisation, SiLU, residual, RoPE), a fused RMSNorm-plus-max unit, a **reverse-ordered FlashAttention-style prefill attention** and a **separate memory-bound decode attention**. The paper reports up to 143 tok/s prefill and 25 tok/s decode for BitNet 0.73B at 4.8 W on a KV260.

## How it works — architecture and microarchitecture

### 1. Platform and SoC partition
- **Board:** AMD Kria KV260 (XCK26). Built with Vitis HLS 2024.1 and Vivado 2024.1. The final bitstream runs at **250 MHz**.
- **Model:** BitNet 0.73B. The paper reports 680M parameters in decoder layers and 49M in the LM head plus embedding.
- **PS (Arm):** runs the **LM head** in W8A8 using ARM NEON. The paper reports this takes 9 ms. It was moved off the PL because of "routing and placement constraints".
- **PL:** everything else (all decoder layers, attention, norms).
- All modules are written in HLS dataflow style with function-level pipelining.

### 2. The TLMM (table-lookup matmul) engine
Parameters reported by the paper: **G = 3, T = 28, Q = 16, U = 48, B_idx = 5**.
1. **Grouping.** Weights are grouped G = 3 at a time. There are 3^3 = 27 patterns, which need a ⌈log2 27⌉ = **5-bit index**.
   - My derivation: 5 bits for 3 weights is about 1.67 bits per weight.
2. **Table precompute.** For each group of 3 activations (INT8), adder/subtractor trees compute all 27 signed sums. Each entry is 8 + ⌈log2 3⌉ bits wide so it cannot overflow.
3. **Full storage.** All 27 entries are stored. Storing only half and fixing up the sign by symmetry would add logic. The paper's ablation gives TLMM LUTs of 43,176 naive, 35,200 with partial storage and **23,082 with full storage**.
4. **Parallel reads.** Tables live in **LUTRAM**. Each table is **duplicated Q = 16 times** so 16 different weight indices can read it in the same cycle. With **T = 28** tables, the engine produces **Q × T = 448 lookup outcomes per cycle** with an initiation interval of 1, meaning a new set every cycle.
5. **Index vector.** A weight index word is T × B_idx = 28 × 5 = **140 bits**.
6. **Accumulate.** The looked-up partial sums are added in INT32, then dequantised to FP16 in the fused stage.

Why this is efficient: one 5-bit index replaces three multiplies. A 27-entry table is built once per activation group and reused by every output row, so the table-build cost is amortised over all rows.

### 3. Weight memory path (DDR → URAM → TLMM)
- Weights are **streamed per linear operation** from DDR into **URAM**. They are not all resident. A layer's weight-index load is issued "in a single pack of DDR loading requests" and runs **decoupled from compute**, which amounts to double-buffering.
- URAMs are 72 b × 4096. The paper says T was chosen so the URAM is "fully utilized". Note that 140-bit index words span two 72-bit URAM widths.
- **AXI:** three HP ports (**HP0, HP1, HP3**), each configured **256 bits wide, burst length 16, 16 outstanding transactions**. That gives 768 bits per AXI cycle combined.
  - Note (mine, from B1's statement that PS ports are at most 128 bits): a 256-bit HLS master on a 128-bit HP port goes through a width converter.
- Separate DDR address ports serve weights, K cache, V cache and four temporary buffers.

### 4. Fused element-wise and normalisation units
- **TLMM-FUSE:** dequantise (INT32 → FP16), SiLU, residual add and RoPE are fused onto the TLMM output stream, so there are no extra DDR round trips.
- **RoPE:** uses consecutive pairing (elements 2i, 2i+1), with the Q/K weights re-indexed offline to match. Sin/cos tables are precomputed in DDR.
- **RMS-MAX:** computes RMSNorm with FP32 accumulation, then the channel-wise max needed for ABSMAX INT8 quantisation of the next layer's input. One pass serves both.

### 5. Prefill attention: RPA (reversed-order prefill attention)
- FlashAttention-2-style fused kernel with online softmax and block size 1. The N×N score matrix never goes to DDR.
- **Reverse scheduling:** processing starts from the *last* query and runs backward. The paper uses reversed token ordering and a reversed RoPE cache so AXI bursts still run forward in address order, because reverse bursts are not efficient.
- Parallelism is N_pe. The ablation uses N_pe = 8. The paper reports latency at prefill length 128 of **7.6 ms vs 14.3 ms** for a naive schedule, using 115 vs 105 DSPs.

### 6. Decode attention: DA
- During decode there is one query vector. **Q is preloaded on-chip**, and **K and V are streamed from DDR**.
- QKᵀ and the V aggregation are **decoupled** because both are memory-bound.
- Softmax is online and partly fused with QKᵀ. Intermediate scores stay in an on-chip stream buffer.

### 7. One decode token (reconstructed)
1. The embedding row is fetched. RMS-MAX normalises it and quantises it to INT8.
2. Q, K and V projections: build the 27-entry tables from the INT8 activations. Stream weight indices DDR → URAM → TLMM. TLMM-FUSE dequantises and applies RoPE.
3. Write the new K and V to the DDR KV cache. DA streams K, computes scores with online softmax, then streams V and accumulates.
4. Output projection plus residual (TLMM + FUSE). Then RMS-MAX.
5. FFN: gate/up (TLMM), SiLU (FUSE), down (TLMM) plus residual.
6. Repeat for all layers. The final hidden state goes to the **PS**, which runs the LM head (9 ms) and sampling.

The paper reports control and communication logic at 9,114 LUTs. It gives no instruction set.

## Worked example
*Illustrative (my arithmetic).*
- **Decoder weight bytes per token:** 680M weights × (5 bits / 3 weights) ÷ 8 ≈ **141.7 MB**. Compare 4-bit: 340 MB, and FP16: 1.36 GB.
- **At the reported 25 tok/s decode:** 141.7 MB × 25 ≈ **3.5 GB/s** of weight traffic. That is only about 18% of the KV260's 19.2 GB/s DDR peak (B1's figure). Decode here is therefore **not** limited by weight bandwidth. Much of the 40 ms per token goes elsewhere: the PS LM head alone is 9 ms (the paper's figure), plus KV streaming, attention and pipeline fill/drain.
- **One TLMM cycle:** 448 lookups × 3 weights = 1,344 ternary "MACs" per cycle. At 250 MHz that is about 336 G ternary-MAC/s, using about 23K LUTs and no DSPs for the matmul.

## Results the paper reports
- **Board:** KV260, 250 MHz, 4.8 W.
- **Model:** BitNet 0.73B, W1.58-A8. WikiText-2 perplexity 12.79.
- **Throughput:** up to **143 tok/s prefill**, **25 tok/s decode**. TTFT 0.45–0.96 s for 64–128-token prompts. For prompts under 256 tokens, decode stays above 16 tok/s and prefill under 2.25 s.
- **Energy:** 29.8 tok/J prefill, 5.2 tok/J decode.
- **Resources:** LUT 98,303 (84%), FF 136,721 (28%), BRAM 98.5 (68%), URAM 60 (94%), DSP 610 (49%).
- **Baselines (as reported):** SECDA on Pynq-Z2 0.6 tok/s (TeLLMe 41.7× faster). LLaMAF on ZCU102 1.5 tok/s (16.7× faster, 17.9× more energy-efficient). MEADOW on ZCU102 (OPT-1.3B) 100 prefill / 2 decode tok/s (decode 12.5× faster). Jetson Orin Nano 67.6 tok/s decode (TeLLMe has 1.9× better decode energy efficiency). Raspberry Pi 5 16.6 tok/s (2.45× better).

## Limitations and open questions
- The **LM head runs on the CPU** because the PL ran out of routing.
- Very little headroom: URAM 94%, LUT 84%.
- One model only. Perplexity (12.79) is worse than the LLaMA-based baselines. The authors attribute this to the BitNet model's training, not the hardware.
- Ternary weights require a model **trained** as ternary. You cannot apply this to an existing FP16 or INT4 checkpoint.
- Decode speed falls as context grows, because K and V stream from DDR. B4 (PD-Swap) reports TeLLMe dropping to about 5 tok/s at 2048 tokens.
- Missing: control/ISA details, the URAM cascade factor, PS vs PL clocks, and exact per-stage latencies (shown only in a figure).

## What it means for BitSieve
- **Not a like-for-like baseline**, because the model is different (ternary BitNet vs BitSieve's post-training 4/8-bit). It is the closest **"multiplier-free" relative**, though. Both designs turn weight bits into add/subtract or select operations instead of DSP multiplies. Cite it when arguing why multiplier-free lanes are a good idea on the KV260.
- **Key contrast to state in the thesis:** TeLLMe gets cheap compute by *changing the model* (training ternary weights). BitSieve gets fewer bytes by *choosing per column per token* what to fetch from an ordinary quantised model, so no retraining is needed.
- **Ideas worth borrowing:**
  - **Table-lookup for bit-planes.** A bit-plane of a weight column is binary. For a group of G activations there are only 2^G possible sums. BitSieve's 64 lanes per slice could share small precomputed tables instead of per-lane shift-add logic, as long as LUT cost is checked.
  - **Decoupled weight prefetch into URAM** (issue a whole layer's loads as one batch, then compute) to keep the DDR busy.
  - **Fused element-wise stages** on the output stream, and a fused norm-plus-max for activation quantisation.
- **Match:** report prefill as well as decode if possible, or state clearly that BitSieve is decode-only like B1/B2. Report tok/J (energy per token) because TeLLMe and PD-Swap use it.

## Diagram
```mermaid
flowchart LR
  subgraph PS["PS - Arm"]
    LMH["LM head<br/>W8A8 NEON, 9 ms"]
    DDR["DDR4<br/>5-bit ternary indices,<br/>KV cache, sin/cos"]
  end
  subgraph PL["PL - 250 MHz, HLS dataflow"]
    URAM["URAM weight buffer<br/>72b x 4096 each"]
    TAB["Table builder<br/>27 sums per 3 activations<br/>LUTRAM x16 copies"]
    TLMM["TLMM engine<br/>T=28 tables x Q=16<br/>448 lookups per cycle"]
    FUSE["TLMM-FUSE<br/>dequant, SiLU,<br/>residual, RoPE"]
    RMS["RMS-MAX<br/>RMSNorm + absmax quant"]
    RPA["Prefill attention RPA<br/>reverse order, online softmax"]
    DA["Decode attention DA<br/>Q on-chip, K/V streamed"]
  end
  DDR -->|"HP0, HP1, HP3 x 256b, burst 16"| URAM
  URAM -->|"140-bit index words"| TLMM
  RMS -->|"INT8 activations"| TAB
  TAB --> TLMM
  TLMM --> FUSE
  FUSE --> DA
  FUSE --> RPA
  DDR -->|"K/V stream"| DA
  DA --> RMS
  RPA --> RMS
  RMS -->|"final hidden state"| LMH
```
