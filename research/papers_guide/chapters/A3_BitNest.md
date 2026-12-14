# BitNest: Bit-Nested Speculative Decoding for Memory-Efficient LLM Inference Acceleration

**Authors / venue / year:** Chence Yang, Ningxi Cheng, Arash Akbari, Qitao Tan, Qingchan Zhu, Ci Zhang, Changdi Yang, Yanzhi Wang, Wei Niu, Jinhui Wang, Jin Lu, Geng Yuan (University of Georgia, Northeastern University, XPeng Motors, University of Alabama) · arXiv preprint 2610.02800 (2026; the text names no venue) · **Link:** https://arxiv.org/pdf/2610.02800 · **Read from:** full text

## The problem

Decoding one token at a time is slow because each token needs a full pass over the weights, and that pass is limited by memory bandwidth. **Speculative decoding** speeds this up. A small, fast "draft" model guesses several tokens ahead, then the big "target" model checks all of them in one pass. Checking many tokens at once costs about the same weight traffic as producing one, so every accepted guess is nearly free.

The catch is memory. A separate draft model needs its own weights, and on an edge device (for example a Jetson board) there may be no room. "Self-speculative" methods reuse the target's own weights for drafting, but the paper says they trade off draft quality, target quality and storage against each other. The question is: can the draft and the target share *one* stored copy of the weights, with the draft simply reading fewer bits?

## Background you need

- **Speculative decoding.** Draft γ tokens cheaply, verify them with the target in one batched pass, accept the longest correct prefix, and throw away the rest. The **acceptance rate** is the fraction of drafted tokens the target agrees with. High acceptance means high speedup.
- **W4 / W8 / A8.** Weights at 4 or 8 bits, activations at 8 bits. "W8A8" = 8-bit weights, 8-bit activations.
- **GPTQ.** A PTQ method that rounds weights group-by-group (here group size 128) to minimize output error.
- **Rotation (SpinQuant).** Multiply weights by an orthogonal matrix (and undo it on the activations) to spread out outliers before quantizing. It does not change the model's function.
- **Nibble.** 4 bits, half a byte. Memory is byte-addressable, so you cannot fetch just one nibble of every byte.
- **KV cache.** The stored keys and values of past tokens used by attention. At long context it can be as large as the weights.

## Key idea in one paragraph

BitNest stores each weight as an 8-bit value made of two 4-bit parts: a **base** code q4 and a **refinement** code qr. The base alone is a decent W4 model, used as the draft. Base plus refinement is a W8 model, used as the target. The base is fitted first (with GPTQ) and frozen. Then the refinement is fitted to the leftover error, with a scale exactly 1/16 of the base scale, so the 8-bit value is (16·q4 + qr)·s4/16. Base and refinement are stored as **two separate 4-bit planes**, so drafting reads only half the bytes, verification reads both, and the total storage equals one W8 model. The same trick is applied to the KV cache (KV4 draft, KV8 target).

## How it works — architecture and microarchitecture

BitNest is a quantization scheme plus custom GPU kernels (Triton). There is no custom silicon.

### Offline: building the nested weights

1. **Rotate.** Fold function-preserving rotations (SpinQuant, per the appendix) into the pretrained weights to get W′. This makes the weights easier to quantize.
2. **Base (draft) quantization.** Run GPTQ with group size 128 on W′. This gives integer codes q4 ∈ [−8, 7] and a per-group scale s4. The draft weight is W_draft = q4·s4.
3. **Freeze the base.** The paper stresses that the base is built *first*, not sliced from a pre-made 8-bit target. Why: if you just took the top 4 bits of an 8-bit model, the draft would be a poor 4-bit model. Fitting the base on its own makes the draft as good as a normal W4 model.
4. **Refinement.** Compute the residual ΔW = W′ − W_draft. Encode it as a 4-bit code qr with scale s_ref = s4/16. Because the refinement scale is derived from s4, no extra scale metadata is stored.
5. **Target value.** W_target = (16·q4 + qr)·s_ref. Note 16·q4·s_ref = q4·s4, so the target is exactly "draft + refinement".
6. **Dual-plane storage.** Pack all q4 codes into one 4-bit stream (N/2 bytes for N weights) and all qr codes into a second 4-bit stream (another N/2 bytes). Why two planes: memory is byte-addressed, so if q4 and qr shared each byte, the draft would have to read the whole byte anyway and save nothing.

### Offline/online: the KV cache

- Keys and values are quantized per token and per KV head with symmetric RTN, using the same base + refinement split: **KV4 base, KV8 target**.
- The draft reads KV4 at long context and KV8 at short context.
- A "Recent-N" policy keeps the most recent N entries at higher precision.
- Activations are per-token INT8.

### Online: one speculative round

1. **Draft phase.** For γ steps (default γ = 4 on LLaMA-2-7B-32K), run the model reading only the base plane (W4) and, at long context, the KV4 base. Each step makes one candidate token. Draft KV entries are temporary.
2. **Verify phase.** Run the target (base + refinement planes, W8) over all γ candidates in one pass. The target recomputes their states.
3. **Accept / reject.** Keep the accepted prefix and its KV entries; discard the rejected suffix.
4. Repeat.

### Kernels

- Custom Triton kernels for **dual-plane GEMM/GEMV** (read one or both planes and combine) and for **flash decoding** attention over the nested KV.
- For large-M prefill, the code dequantizes to FP16 and uses cuBLAS.
- The paper reports a GEMV redesign that raised W8 effective bandwidth from about 46 to 63 GB/s on the edge device.
- The paper does not describe the scheduler in more detail.

## Worked example

*Illustrative numbers, mine, using the paper's formulas.* One group, base scale s4 = 0.016, so s_ref = 0.001.

Original (rotated) weight w′ = 0.0573.
1. Base: q4 = round(0.0573/0.016) = round(3.58) = 4. W_draft = 4·0.016 = 0.064.
2. Residual: ΔW = 0.0573 − 0.064 = −0.0067. qr = round(−0.0067/0.001) = −7 (fits in [−8, 7]).
3. Target: (16·4 + (−7))·0.001 = 57·0.001 = 0.057. Error 0.0003, vs 0.0067 for the draft alone.

Storage for N = 4096 weights: base plane 2048 bytes, refinement plane 2048 bytes. The draft reads 2048 bytes; the target reads 4096 bytes. Total stored = 4096 bytes, the same as one W8 copy.

## Results the paper reports

Setup unless noted: single RTX A6000, batch 1. Baselines: QSpec, QuantSpec, Draft & Verify, 16-bit autoregressive (AR).

- Speedup over 16-bit AR (Table 1): the paper reports 1.48–1.61× across models and six workloads (WikiText-2, GSM8K, Code, ShareGPT, LongDoc, PG-19). LLaMA-2-7B 1.50–1.61×, LLaMA-3-8B 1.49–1.59×, Qwen2-7B 1.48–1.55×, Qwen2.5-7B 1.52–1.59×.
- Acceptance (Table 8): the paper reports an average of 95.2%, with per-model averages of 94.8–95.7%.
- Quality, LLaMA-3-8B GSM8K: the paper reports FP16 50.1, W8A8 50.0, BitNest 49.8, and the W4A8 base 41.4. WikiText-2 perplexity: 6.2256 for BitNest vs 6.1617 for W8A8.
- Long context (Table 10): at 32K the paper reports 1.66× with KV4 drafting, while QSpec falls from 1.42× to 1.11×. On LLaMA-2-7B-32K, KV4 drafting gives 34.3 tok/s vs 23.4 for BF16 KV drafting.
- Memory: the paper reports LLaMA-2-7B nested weights take 6.22 GiB, the same as standalone W8, vs 9.38 GiB for a separate W4 draft plus INT8 target. At 32K, peak memory 21.0 GiB vs 24.0 (QSpec) and 25.1 (QuantSpec).
- Edge, Jetson Orin NX 16 GB: the paper reports LLaMA-2-7B-32K going from 6.0 tok/s (FP16) to 9.0–9.3 tok/s, and energy from 1.52 to 0.95 J/token. Maximum context grows from 2K (FP16) and 6K (W8A8) to 10K.
- Edge, Jetson Orin NX 8 GB: the paper reports Llama-3.2-3B going from 10.6 to 15.5–16.6 tok/s, and energy from 0.768 to 0.46 J/token.
- OpenVLA-7B on LIBERO Spatial: the paper reports a 1.35× decode speedup and success 89% (BitNest) vs 86% (FP16) and 80% (W4A8). Per-action latency is 212.7 ms vs 201.5 ms for FP16, because prefill is about 1.7× slower.

## Limitations and open questions

- **Self-speculative only.** The authors say parallel drafters such as DFlash might give more speedup; combining them with nested storage is future work.
- **The W4 base is not a usable final model** on its own (41.4 vs 50.1 on GSM8K).
- **Precision is per model, not per column.** Every weight is read at 4 bits in drafting and 8 bits in verifying. There is no per-token, per-column choice.
- **Prefill is slower** than FP16 in the current implementation.
- **KV precision sensitivity is task-dependent.** The paper reports KV4 on both sides drops Qwen2.5-7B GSM8K to 78.4%.
- Baselines run at their own native precisions, and three baselines do not support Qwen. Evaluation covers 7–8B models, one GPU, batch 1.

## What it means for BitSieve

- **The nesting maths is the same as BitSieve's 4-bit/8-bit tiers.** BitSieve's P0/P1 planes are a 4-bit base and R0/R1 are residual planes that refine it to 8 bits. BitNest gives a published recipe for this: fit the 4-bit base first with GPTQ, freeze it, then fit a 4-bit residual at scale s4/16, so 8-bit = 16·q4 + qr. Cite BitNest as the source of (or as concurrent work on) this "base-first" nested format, and say which one BitSieve uses.
- **Why base-first matters.** It makes the 4-bit tier a *good* 4-bit model, not a truncated 8-bit one. It also avoids GRINQH's truncation bias, so no midpoint term is needed.
- **Separate planes for byte-addressable memory.** BitNest gives the same reason BitSieve does for storing P and R planes separately: you cannot fetch half a byte. BitSieve goes further by mixing tiers per column within one matrix and turning that into burst lists.
- **Difference in use.** BitNest switches precision *per phase* (draft vs verify). BitSieve switches *per column per token* under a budget. These could be combined: a BitSieve-style budgeted read for the draft pass, full P+R for verify. That is a possible "future work" line.
- **Compare against:** the paper's edge numbers (Jetson Orin NX, tok/s and J/token) are useful reference points for an embedded platform like the KV260.

## Diagram

```mermaid
flowchart TB
  subgraph OFF["Offline quantization"]
    W0["Pretrained W"]
    ROT["Fold rotation<br/>SpinQuant"]
    B["GPTQ base, G=128<br/>q4, scale s4"]
    RF["Residual W' - q4 s4<br/>qr at scale s4/16"]
  end
  subgraph MEM["GPU memory"]
    PB["Base plane<br/>N/2 bytes"]
    PR["Refinement plane<br/>N/2 bytes"]
    KV["KV cache<br/>KV4 base + KV8 refine"]
  end
  subgraph RUN["Speculative loop, Triton kernels"]
    DR["Draft gamma tokens<br/>W4, reads base only"]
    VF["Verify in one pass<br/>W8 = 16 q4 + qr"]
    AC["Accept prefix<br/>drop rejected KV"]
  end
  W0 --> ROT --> B --> RF
  B --> PB
  RF --> PR
  PB -->|"draft read"| DR
  PB -->|"verify read"| VF
  PR -->|"verify read"| VF
  KV --> DR
  KV --> VF
  DR --> VF --> AC
  AC -->|"next round"| DR
```
