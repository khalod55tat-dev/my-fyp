# PD-Swap: Prefill–Decode Logic Swapping for End-to-End LLM Inference on Edge FPGAs via Dynamic Partial Reconfiguration
**Authors / venue / year:** Yifan Zhang, Zhiheng Chen, Ye Qiao, Sitao Huang (University of California, Irvine). arXiv:2512.11550v1, 12 Dec 2025. No venue is named on the page. · **Link:** https://arxiv.org/html/2512.11550v1 · **Read from:** full text (arXiv HTML; the last part of the reference list was not read)

## The problem
An LLM request has two phases with opposite needs.
- **Prefill** processes the whole prompt at once. It is matrix × matrix and **compute-bound**, and its attention cost grows with the square of the prompt length.
- **Decode** produces one token at a time. It is matrix × vector and **memory-bound**: each step re-reads the weights and the whole **KV cache**.

A normal ("static") FPGA accelerator must contain hardware for both phases at the same time. On a small chip like the KV260's XCK26, that means two attention engines share a full device, and neither can be large. PD-Swap builds on the same group's TeLLMe design (B5), a static design that does both. The authors note that TeLLMe's decode slows down a lot at long context. B4 reports TeLLMe falling to about 5 tok/s at 2048 tokens, because its decode attention is starved of bandwidth and area.

## Background you need
- **Dynamic Partial Reconfiguration (DPR).** An FPGA can rewrite the configuration of *one region* while the rest keeps running.
  - The fixed part is the **static region**.
  - The swappable region is a **reconfigurable partition (RP)**.
  - Each design that can be loaded into it is a **reconfigurable module (RM)**, stored as a partial bitstream.
  - The partition must be sized for the largest RM.
- **PCAP (Processor Configuration Access Port).** The path by which the Zynq PS writes a (partial) bitstream into the PL configuration memory.
- **Time-multiplexing.** Two circuits that are never needed at the same time can share the same silicon at different times.
- **Ternary table-lookup linear layers.** See B5. Weights are in {−1, 0, +1}. Groups of weights become indices into precomputed add/subtract tables, so no multipliers are needed.
- **Roofline model.** A plot of achievable performance against arithmetic intensity (operations per byte). Low intensity means memory-bound, high intensity means compute-bound. Prefill and decode attention sit at opposite ends.
- **HP ports.** The KV260 PL has four High-Performance AXI slave ports into the PS DDR controller (HP0–HP3).

## Key idea in one paragraph
Linear layers look the same in prefill and decode, because both are ternary table-lookup matmuls. Only **attention** really differs between the phases. PD-Swap keeps the shared parts permanently in the **static region**: the table-lookup linear engine, RMSNorm, SiLU, RoPE, residuals and dequantisation. **Attention** goes into one **reconfigurable partition**. During prefill the partition holds a compute-heavy, FlashAttention-style **prefill RM**. When prefill ends, the PS reloads the partition over PCAP with a lean, bandwidth-oriented **decode RM**. That RM gives **two HP ports to K and two to V**. The reload takes about 45 ms, and it is started early so that it overlaps the last ~31 ms of prefill's linear work. Each phase gets nearly a whole chip's worth of attention logic. The paper reports 27.8 tok/s decode (vs TeLLMe's 25), with the decode advantage growing to about 2× at 2048-token context.

## How it works — architecture and microarchitecture

### 1. Platform, model, tools
- AMD Kria KV260 (Zynq UltraScale+ XCK26). Vitis HLS 2024.1 and Vivado 2024.1.
- Model: **BitNet 0.73B**, **W1.58-A8** (ternary weights, 8-bit activations). Attention and RMSNorm run in FP16.
- The clock frequency is not stated in the text I read. TeLLMe v2 (B5), the base design, reports 250 MHz.

### 2. Static region (always present)
- **Table Lookup Linear engine.** Ternary weights act as indices into precomputed add/subtract tables. For every group of activation values, "add/subtract combinations are pre-computed, followed by a parallel lookup". The paper reports 42,854 LUT, 50,752 FF, 5.5 BRAM, 0 URAM and 320 DSP.
- RMSNorm, SiLU, RoPE, residual adds and dequantisation.
- The interface to the reconfigurable partition.
- **Global controller (on the PS).** Watches execution progress and triggers reconfiguration through PCAP.

### 3. Reconfigurable partition: two modules
**Prefill RM** (the paper reports 28,400 LUT, 42,053 FF, 140 BRAM, 8 URAM, 303 DSP):
- Flash-Attention-like blocked softmax.
- Reverse attention scheduling to handle the causal mask efficiently. The figure caption gives N_pe = 4 for this scheduling and N_pe = 2 for the prefill attention architecture.

**Decode RM** (the paper reports 26,418 LUT, 27,236 FF, 16 BRAM, 8 URAM, 278 DSP):
- A single query (L = 1) against the whole KV cache. The paper writes this as q_t · K_<tᵀ → softmax → · V_<t → o_t. There is no Q reuse, so the module is pure GEMV and memory-bound.
- The KV cache is **FP16 in DDR**. The paper says FP16 Q, K, V "often exceeds on-chip URAM/BRAM capacity".
- **HP port re-assignment:** the paper says "we allocate two HP ports to K and two to V, doubling the available bandwidth for KV-cache reads". Q goes "directly into on-chip buffers", bypassing the ports. The output vector is buffered locally and written back after the KV transfers finish, so writes do not compete with reads.

Why swap instead of keeping both? The paper reports the design would need an "equivalent total" of 124,780 LUT (106% of the device) and 953 DSP (76%) if both attention modules existed at once. With swapping, the reported actual total is 102,102 LUT (87%), 176,440 FF (36%), 124.5 BRAM (85%), 62 URAM (96%) and 750 DSP (60%).

### 4. Hiding the reconfiguration time
1. Prefill runs layer by layer. Each layer does attention (prefill RM) and then linear/FFN work (static region).
2. When the **last layer's prefill attention** finishes, the partition is no longer needed for prefill. The controller **starts PCAP reconfiguration immediately**.
3. Meanwhile the static region finishes the remaining projection and FFN work. The paper reports this as about **31 ms** for sequence length 128.
4. Reconfiguration takes about **45 ms**, so only about 14 ms is exposed. The paper says this cuts the effective overhead by about 75%.
5. Decode waits until the decode bitstream is fully loaded, then runs every token with the decode RM.

### 5. Design-space exploration flow
- The paper's Fig. 4 shows a qualitative roofline analysis and an automated implementation flow. It uses these to size each RM and the shared partition.
- The partition is sized for the larger of the two RMs.

### 6. One decode token (reconstructed from the text)
1. The token embedding enters the static region. RMSNorm and INT8 quantisation run there.
2. Q/K/V projections run as token-wise ternary table-lookup GEMVs in the static region. RoPE is applied to Q and K.
3. The new K and V are appended to the FP16 KV cache in DDR.
4. **Decode RM:** Q is held on-chip. K streams in over HP ports A and B, giving scores and then softmax. V streams in over HP ports C and D for the weighted sum, giving o_t. The output is buffered and written back.
5. Output projection, residual, RMSNorm, then FFN (gate/up, SiLU, down) in the static region.
6. Repeat for every layer. The paper does not describe the LM head or sampling. In TeLLMe v2 (B5) the LM head runs on the PS.

**Note on weight storage:** the paper calls ternary weights "permanently resident on-chip" and refers to "all-on-chip linear weights". By my arithmetic, the whole 0.73B model at about 1.6 bits per weight is about 140 MB, far more than the XCK26's 64 URAMs (about 2.3 MB). The paper's own base design (B5) streams weights from DDR into URAM per layer. Treat "resident" as "held in URAM while that layer is computed", and check the PDF before quoting it.

## Worked example
*Illustrative (my numbers; the model dimensions below are invented for illustration, not BitNet 0.73B's real ones).*
- Suppose one layer's K and V for one past token are each 1,536 FP16 values, 3 KB each. At a 2,048-token context, decode attention must read 2,048 × 6 KB ≈ **12.6 MB per layer per token**.
- Suppose one HP port effectively delivers about 4 GB/s. K on one port then takes about 1.6 ms and V on another port another 1.6 ms, if they are serialised.
- With two ports on K and two on V, each stream halves to about 0.8 ms, and K and V can overlap. This is why the paper's decode speedup over TeLLMe **grows with context**: 1.11× at 64 tokens up to 2.02× at 2048 tokens (paper's figures). At short context the weights, not the KV cache, dominate.
- Reconfiguration overhead per request is a one-off ~14 ms exposed (45 − 31 ms, paper's figures). At 27.8 tok/s, that is about 0.4 of one token's time, so it is negligible for any reply longer than a few tokens.

## Results the paper reports
- **Board / model:** KV260, BitNet 0.73B, W1.58-A8.
- **Decode:** **27.8 tok/s** (Table 1; the text says "up to 27"). It stays above 10 tok/s at 2048 tokens, whereas TeLLMe drops to about 5.
- **Prefill:** 148 tok/s. Prefill time is 20–25% lower than TeLLMe (e.g. 11.10 s → 8.80 s at 768 tokens).
- **Power / energy:** 4.9 W. 30.2 tok/J prefill and 5.67 tok/J decode.
- **Same-model baseline, TeLLMe (static):** 143 prefill tok/s, 25 decode tok/s, 4.8 W, 29.8 and 5.2 tok/J.
- **Decode speedup over TeLLMe:** 1.11× (64 tokens) to 2.02× (2048 tokens). The abstract states "1.3×–2.1×" over prior work.
- **Resources:** see Section 3 above. URAM is at 96% and LUT at 87%.
- **Cross-platform rows (different models):** Raspberry Pi 5 (Qwen 0.6B) 16.6 tok/s decode. Jetson Orin Nano (TinyLLaMA 1.1B) 67.6 tok/s. LLaMAF and MEADOW are lower.

## Limitations and open questions
- Reconfiguration costs about 45 ms per request. It is hidden only for the prefill→decode switch. A multi-user server that keeps alternating phases would pay it repeatedly.
- The weight-residency wording needs clarifying (see the note above).
- No clock frequency, no GB/s figures and no per-port bandwidth measurements are given.
- One board, one ternary model, and only one same-model baseline (its own previous design).
- The device is nearly full (URAM 96%), so there is little room to grow.
- The text says reconfiguration happens "within milliseconds" but measures about 45 ms.

## What it means for BitSieve
- **Not a direct baseline** (ternary model, prefill + decode). It is very relevant on two points.
- **1. AXI port allocation is a design knob.** PD-Swap shows that *which data goes on which HP port* changes decode speed by up to 2× at long context. BitSieve assigns one port per slice for weights. Decide (and justify in the thesis) where KV-cache traffic goes. It competes with the weight stream for the same 19.2 GB/s. At long context the KV bytes can rival the budgeted weight bytes, so BitSieve's "exact byte budget" should state whether it includes KV reads.
- **2. DPR as a future-work idea.** BitSieve is decode-only. If prefill is ever added, a prefill RM could be swapped in for the bit-plane decode slices instead of growing the design. Quote PD-Swap's ~45 ms reconfiguration time and its overlap trick.
- **Fair comparison:** PD-Swap and TeLLMe report tok/J at about 4.8–4.9 W. Report BitSieve's energy per token the same way.
- **Borrow:** buffer outputs locally and write them back after the read streams finish, so writes do not break read bursts.

## Diagram
```mermaid
flowchart TB
  subgraph PSside["PS"]
    CTRL["Global controller<br/>monitors progress"]
    PCAP["PCAP<br/>partial bitstream load ~45 ms"]
    DDR["DDR4<br/>ternary weights + FP16 KV cache"]
  end
  subgraph STATIC["PL static region"]
    TLL["Table-lookup linear engine<br/>ternary, 320 DSP"]
    ELEM["RMSNorm, SiLU, RoPE,<br/>residual, dequant"]
  end
  subgraph RP["PL reconfigurable partition - attention"]
    PRE["Prefill RM<br/>FlashAttention-like,<br/>reverse scheduling"]
    DEC["Decode RM<br/>single-query GEMV over KV"]
  end
  CTRL --> PCAP
  PCAP -->|"swap after last prefill attention"| RP
  DDR -->|"weights"| TLL
  TLL --> ELEM
  ELEM --> PRE
  ELEM --> DEC
  DDR -->|"HP x2 for K"| DEC
  DDR -->|"HP x2 for V"| DEC
  DEC --> TLL
```
