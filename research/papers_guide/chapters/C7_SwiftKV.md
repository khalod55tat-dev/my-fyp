# SwiftKV: An Edge-Oriented Attention Algorithm and Multi-Head Accelerator for Fast, Efficient LLM Decoding
**Authors / venue / year:** Junming Zhang, Qinyan Zhang, Huajun Sun, Feiyang Gao, Sheng Hu, Rui Nie, Xiangshui Miao (Huazhong University of Science and Technology). arXiv preprint 2601.10953, January 2026. Written as an IEEE brief; no venue is named on the page. · **Link:** https://arxiv.org/html/2601.10953v1 · **Read from:** full text (HTML)

## The problem
In decode, each new token's query must be compared with every cached key and used to weight every cached value. The paper reports attention is 33.5% and 43% of end-to-end latency on edge hardware in two cited works, and 60.2% at 16K context in a third. So attention, not just the linear layers, limits decode speed on small devices.

Existing fixes do not fit decode on an FPGA well. **Online softmax** only fuses the softmax, not the QKᵀ and PV products, so traffic remains. **FlashAttention** works on blocks of keys and is built for GPU prefill/training; in decode, the paper argues, block boundaries stall when new tokens cross them, and block-level parallelism is not available with a single compute set. Also, fast attention normally needs high-precision multipliers and an exponential per step, which clash with edge accelerators built around low-bit integer GEMV multiply arrays. The paper also says existing accelerators lack a complete single-head attention flow and do not optimise RoPE for decode.

## Background you need
- **KV cache.** Keys and values of all earlier tokens, stored so they need not be recomputed. Decode reads the whole cache every token.
- **Softmax and the max trick.** softmax(s)_t = e^(s_t) / Σ e^(s_j). To avoid overflow you subtract the maximum score first. Normally that needs two passes: find the max, then exponentiate.
- **Online softmax.** Keep a running max μ and running sum Z. When a bigger score appears, rescale the old sum by e^(old max − new max). One pass, no stored scores.
- **RoPE (rotary position embedding).** Rotates each pair of query/key channels by an angle m·ω_i, where m is the token position. Only the new token's q and k need rotating in decode.
- **Fixed point Q15.17.** A 32-bit number with 15 integer bits and 17 fraction bits (the paper calls it FXP32).
- **DSP48E2.** The Xilinx UltraScale+ DSP block, with a 27×18-bit multiplier.
- **Alveo U55C.** An AMD/Xilinx data-centre FPGA card with HBM (the paper uses 460 GB/s).

## Key idea in one paragraph
Process each cached (k_t, v_t) pair **exactly once, in order**, and fold the value accumulation into the online-softmax update. Keep three running values per head: max μ, denominator Z and weighted value sum Y. For each new score s_t, compare it with μ. If it is not larger, scale only the new term by β = e^(s_t − μ). If it is larger, scale the old Z and Y by α = e^(μ − s_t) and make s_t the new max. At the end, divide once: output = Y/Z. Because α and β always lie in (0, 1], a small exp unit with a 32-entry table suffices. Each head gets its own processor, and the same DSPs serve both the W4A8 linear layers and the FXP32 attention.

## How it works — architecture and microarchitecture

### 1. The SwiftKV update (per head, per cached token)
1. Score: s_t = q·k_tᵀ / √d.
2. If s_t ≤ μ: β = exp(s_t − μ); Z ← Z + β; Y ← Y + β·v_t; μ unchanged.
3. If s_t > μ: α = exp(μ − s_t); Z ← α·Z + 1; Y ← α·Y + v_t; μ ← s_t.
4. After the last token: attention output = Y / Z (one division).
The paper notes the update is pipelined: while the result of q·k_(t−1) is being post-processed, k_t is being fetched. *Why the branch:* exactly one exp is needed per token, and its argument is always ≤ 0, so its result is in (0, 1].

### 2. Exponential unit
- exp(x) = 2^(x·log2 e) = 2^(n + f), with n an integer and f in (−1, 0].
- 2^n is a **bit shift**.
- f is split into a 5-bit index f1 and 12 remaining bits f2. 2^f ≈ δ_i·f2 + LUT[i], with LUT[i] = 2^(−i/32) for i = 0…31 and a slope δ_i per entry (linear interpolation).
- The paper reports maximum relative error 0.00586% over (−1, 0].

### 3. SwiftKV core (one per head)
One q·k dot-product unit, a compare-and-select unit (the branch above), the exp unit and an update unit for Z and Y.

### 4. SwiftKV-MHA accelerator (top level)
1. **SKV Processor Array:** 32 SKV Processors. Each has an **SKV Unit** (RoPE, attention core and a shared "public" MAC array) and a **KV-Weight Memory** holding its share of weights and its head's KV cache.
2. **Dispatcher:** splits the input x (1×4096) across the 32 processors and gathers results.
3. **SFU:** element-wise add (EM-Add, used to sum the 32 partial GEMV results), quantisation/casting, Hadamard product, SiLU and RMS normalisation.
4. **Global Buffer:** holds Q, K, V, attention outputs, FFN activations and layer inputs/outputs.
5. **Memory controller** to HBM (460 GB/s). KV is read one (k_t, v_t) at a time in a pipelined stream into each processor's memory.

### 5. Parallelism
- **Heads:** the 32 heads of a 4096-dim model map one per processor, all running in parallel.
- **GEMV:** each processor takes a 128-dim chunk of the input; the 32 partial results are summed in the SFU.

### 6. Dual-mode DSP sharing (the public MAC array)
- 128 DSPs per SKV Unit.
- **GEMV mode (W4A8):** one INT4×INT8 product per DSP → 128-dim dot product per cycle per processor, 4096-dim across all 32.
- **Attention mode (FXP32):** one FXP32×FXP32 product needs 4 DSP48E2 blocks → 32-dim dot product per cycle, so each q·k takes 4 cycles and N tokens take about 4N cycles.
- *Why:* the DSPs are needed for both phases but never at the same time, so one array serves both.

### 7. Decode-specialised RoPE
Stores cos θ_i and sin θ_i per channel pair and the previous step's cos(mθ_i), sin(mθ_i). Uses the angle-addition formulas to step to m+1 with only four multipliers, pipelined over three cycles. *Why:* computing cos/sin of large angles directly (e.g. CORDIC, which the paper says covers only [−π/2, π/2]) is expensive. The rotated k is written back to HBM as part of the KV cache; the rotated q stays local.

### 8. Precision
Attention in FXP32 (Q15.17); linear layers W4A8 with INT32 accumulation; conversions INT32 → FXP32 → INT8 in the SFU, mostly overlapped with compute.

## Worked example
*Illustrative (my numbers).* One head, three cached tokens, 1-element values for clarity.
Scores s = (1.0, 3.0, 2.0); values v = (10, 20, 30). Start: μ = −∞, Z = 0, Y = 0 (first token takes the "larger" branch).
1. t=1, s=1.0 > μ: α = e^(−∞) = 0 → Z = 1, Y = 10, μ = 1.0.
2. t=2, s=3.0 > 1.0: α = e^(1−3) = e^(−2) ≈ 0.1353 → Z = 0.1353·1 + 1 = 1.1353; Y = 0.1353·10 + 20 = 21.353; μ = 3.0.
3. t=3, s=2.0 ≤ 3.0: β = e^(2−3) ≈ 0.3679 → Z = 1.5032; Y = 21.353 + 0.3679·30 = 32.390.
4. Output = Y/Z ≈ 32.390 / 1.5032 ≈ 21.55.
Check with ordinary softmax: weights ∝ (e^1, e^3, e^2) = (2.718, 20.09, 7.389), sum 30.19 → output = (27.18 + 401.7 + 221.7)/30.19 ≈ 21.55. Same answer, one pass, one division, and every exp argument was ≤ 0.

## Results the paper reports
- **Platform:** AMD Alveo U55C, Vivado 2022.2, 225 MHz.
- **Resources (Table II):** total LUT 517K (39.6%), FF 408K (15.6%), BRAM 406 (20.1%), DSP 4518 (50.1%). Processor Array alone: 355K LUT, 328K FF, 224 BRAM, 4480 DSP.
- **Attention algorithm (context 512, native attention = 1):** FlashAttention (block 32) 1.46×, Streaming Attention 2.15×, SwiftKV 7.16×.
- **Attention share:** 3.19% of total inference time, versus 43.0% in a cited work; the paper calls this a 13.48× reduction.
- **End-to-end LLaMA2-7B:** 12.3 ms/token, 81.5 tokens/s (the paper says 17.4% above EdgeLLM's 69.4 tokens/s), 33.8 W system power (chip 18.3 W, HBM about 15.5 W), 2.41 tokens/J (1.98× the previous best of 1.22 tokens/J).
- **ChatGLM-6B:** 10.4 ms, 96.3 tokens/s, 2.85 tokens/J.
- **Throughput:** text gives 1836 GOPS for GEMV; Table IV gives 1100.3 GOPS and 60.12 GOPS/W.
- **Accuracy (LLaMA2-7B, 100 PG-19 sequences of 512, against desktop W4A8):** Top-1 100%, Top-2 100%, Top-3 99%, Top-5 98%.

## Limitations and open questions
- Accuracy checked only on one model, 100 sequences of length 512, and against W4A8 (not full precision).
- The 7.16× and 13.48× figures are at one context length (512); the 13.48× compares against a different model and platform.
- DSP count is inconsistent: text implies 128 × 32 = 4096, table shows 4480.
- Buffer sizes, URAM use, HBM channel mapping, divider design and pipeline depth are not given.
- Only 32-head multi-head attention is considered; grouped-query attention (GQA) is not discussed.

## What it means for BitSieve
- **Closest match to BitSieve's VU.** SwiftKV's per-token update is an online softmax with the value sum folded in, which is what BitSieve's online-softmax vector unit (VU) does. It is the best paper to cite for that block, and its exp design (shift for the integer part, 32-entry table plus linear interpolation for the fraction) is a ready reference for BitSieve's exp unit.
- **The branch trick.** Choosing between α and β keeps every exp argument ≤ 0 and needs only one exp per token. If BitSieve's VU computes two exps (old-max rescale and new term), this halves exp work.
- **DSP sharing.** SwiftKV reuses one DSP array for W4A8 GEMV and FXP32 attention. BitSieve uses LUT lanes for GEMV and 4 DSPs per slice for scales; those scale DSPs could, in principle, be time-shared with the VU's dot products in the same way.
- **Scale of platform.** SwiftKV uses about 4,500 DSPs and HBM on a U55C; the KV260 has far fewer resources and DDR4. A related-work row should state this.
- **Related-work row:** yes, for FPGA decode attention.

## Diagram
```mermaid
flowchart LR
  HBM["HBM 460 GB/s<br/>weights and KV cache"]
  DISP["Dispatcher<br/>split x into 32 chunks"]
  subgraph PROC["SKV Processor x 32, one per head"]
    KVM["KV-Weight memory"]
    MAC["Public MAC array<br/>128 DSPs, W4A8 or FXP32"]
    ROPE["RoPE unit<br/>angle-addition update"]
    CMP["Compare and select<br/>alpha or beta branch"]
    EXP["Exp unit<br/>shift plus 32-entry LUT"]
    UPD["Update Z and Y"]
  end
  SFU["SFU<br/>EM-Add, RMSNorm, SiLU, Y over Z"]
  GBUF["Global buffer"]
  HBM --> KVM
  DISP --> MAC
  KVM -->|"k_t, v_t stream"| MAC
  ROPE --> MAC
  MAC -->|"score s_t"| CMP
  CMP --> EXP
  EXP --> UPD
  UPD --> SFU
  MAC -->|"GEMV partials"| SFU
  SFU --> GBUF
```
