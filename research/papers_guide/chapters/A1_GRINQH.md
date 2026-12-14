# GRINQH: Graded Input-based Quantization Hierarchy for Efficient LLM Generation

**Authors / venue / year:** Jette Oberländer, Jan Finkbeiner, Catherine M. Schöfmann, Emre Neftci (RWTH Aachen University, Forschungszentrum Jülich) · arXiv preprint 2606.23419v1, 22 June 2026, no venue named · **Link:** https://arxiv.org/pdf/2606.23419 · **Read from:** full text (the fetched copy cut off partway through Table 6 and the later appendices, about the last 2% of the text)

## The problem

A large language model (LLM) produces text one token at a time. This step is called *autoregressive decoding*. With one user (batch size 1), each new token is one matrix-vector product (GEMV) per layer: a vector of activations x times a big weight matrix W. Every weight is used once per token, and then it is not used again until the next token. So the hardware spends most of its time *waiting for weights to arrive from DRAM*, not doing arithmetic. We say decoding is **memory-bound**. The *prefill* phase is different. It processes the whole prompt at once, so it is a matrix-matrix product (GEMM), and it is **compute-bound**.

Standard post-training quantization (PTQ) gives every weight the same bit-width, say 4 bits, for both phases. That wastes the one thing that matters in decode, which is bytes moved. A weight that will be multiplied by a near-zero activation contributes almost nothing to the output, yet it costs the same bytes as a weight multiplied by a large activation. The paper asks: if we can see the activation *before* fetching the weights, can we fetch fewer bits for the columns that matter less, and more for the ones that matter more?

## Background you need

- **Quantization.** Store each weight as a small integer q plus a shared scale s and zero-point z, so that w ≈ s·q + z. "4-bit" means q has 16 levels. **RTN** (round-to-nearest) just rounds. **GPTQ** chooses the rounding to cancel errors using second-order information. **Weight-only** quantization keeps activations in high precision and only shrinks weights, which is what matters for a memory-bound GEMV.
- **Input channel / column.** In y = W·x, the input channel i is the i-th entry x_i and the column of W it multiplies. If x_i is small, the whole column's contribution x_i·W[:,i] is small.
- **Activation magnitude as importance.** The size |x_i| is a cheap, per-token proxy for how much column i matters *right now*. It changes every token, so a precision decision based on it is *dynamic*.
- **Bit-planes / bit-slicing.** Instead of storing each weight's bits together, you store "the top bits of all weights" in one array, "the next bits of all weights" in another, and so on. Then you can read only the top bits when lower precision is enough. GRINQH uses 2-bit slices, so each "plane" holds 2 bits of every weight.
- **Nested (any-precision) quantization.** A b-bit model is the top b bits of a bmax-bit model, so one stored copy serves every precision (see A5, Any-Precision LLM).
- **Truncation bias.** If you throw away the low bits of an integer, you always round *down*. On average the result is too small by half of the dropped range. GRINQH adds a midpoint term to fix this.

## Key idea in one paragraph

During decoding, GRINQH looks at the current activation vector, compares each |x_i| with a few precomputed thresholds, and gives that input channel a bit-width b_i from a small ladder such as {0, 2, 4, 6} (2-bit steps up to bmax, which is 4, 6 or 8). The weights are stored once at bmax bits, split into 2-bit significance slices (bit-planes). The GPU kernel then reads only the b_i/2 most significant slices for each channel, rebuilds a lower-precision weight on-chip with a midpoint correction, and runs the GEMV. Channels with b_i = 0 are skipped entirely. Prefill stays at full bmax precision. The average bit-width (and so the bytes per token) is set by choosing the thresholds offline so that, on calibration data, the fraction of channels in each tier hits a target distribution.

## How it works — architecture and microarchitecture

The paper presents GRINQH as a quantization framework plus a GPU kernel, not as custom hardware. Its Fig. 2 has three stages, below. Everything runs in software on a GPU: a custom **Triton** GEMV kernel, integrated as a selectable quantization method in **vLLM**.

### Offline step 1: quantize and lay out weights (bit-planar storage)

1. Quantize each weight matrix to bmax bits (the paper uses RTN or GPTQ at bmax ∈ {4, 6, 8}, and the Any-Precision LLM quantizer at bmax = 8).
2. Split each bmax-bit integer into bmax/2 two-bit segments, from most significant to least significant.
3. Store the matrix *transposed*, reduction-dimension (d_in) major. All weights belonging to one input channel are contiguous along the output dimension d_out. The paper explains why: the decision is per input channel, so one channel's weights must be readable as one contiguous run.
4. The 2-bit segments are stacked along d_in. In the kernel description (App. C.1), the output dimension is organized into bmax/2 "precision zones", one per 2-bit significance slice. Reading more precision for a channel means extra offset loads into the next zone.
5. Packing: segments are packed into uint32 words, each holding four bytes of four 2-bit chunks. The paper says this cuts the number of memory requests by a factor of four. Weights are pre-grouped into blocks of 16 so that rebuilding a weight from its slices needs only bitwise OR and SHIFT.

Why this layout: a byte-addressed memory cannot read "the top 2 bits of each weight" unless those top bits sit together. Putting each significance slice in its own region makes "read fewer bits" turn into "read fewer bytes".

### Offline step 2: calibrate thresholds

1. Pick a target distribution P = (p_0, p_2, p_4, …): the fraction of channels that should get 0, 2, 4, … bits. The average bit-width is Σ p_i·b_i, which must fall within a tolerance ε (e.g. 0.01) of the target b*.
2. Run 128 calibration samples from The Pile (Uncopyrighted), 2048 tokens each, through the model.
3. For each layer, compute the activation-magnitude percentiles that split channels into those fractions. Compute thresholds per sample and average them.
4. The result is a short, sorted list of thresholds θ_1 < θ_2 < … per layer, with θ_0 = 0 and θ_{n+1} = ∞.
5. The 0-bit fraction p_0 is capped at 30%; the appendix samples p_0 between 0.15 and 0.30. The paper reports that more sparsity than about 30% hurts.
6. The search over distributions P is a random sweep, not an optimizer.

The paper reports that calibration takes 42.82 s for Llama-3.1-8B on an RTX 6000 Blackwell, against 363.42 s for GPTQ and 673.14 s for AWQ (Table 8).

### Online, per decoded token (per linear layer)

1. **Dynamic precision assignment.** Take the input activation vector x. For every channel i, compare |x_i| with the layer's thresholds. If |x_i| ∈ [θ_k, θ_{k+1}), then b_i = b_k. This is a handful of comparisons per element. It is the only "decision logic", and it uses only the current token's activation.
2. **Selective fetch.** For each channel, load from DRAM only the b_i/2 most significant 2-bit segments. A 0-bit channel loads nothing. A bmax channel loads all slices.
3. **On-chip reconstruction.** Concatenate the loaded slices with SHIFT and OR into a b_i-bit integer q_b, then dequantize with the midpoint correction:
   ŵ = s·(q_b·2^(bmax−b) + φ) + z, with φ = 2^(bmax−b−1).
   The shift puts q_b back on the bmax scale. φ moves the value to the centre of the range of values that the dropped bits could have held, removing the round-down bias. For non-uniform lookup-table (LUT) quantizers, such as Any-Precision, φ is not needed because each precision has its own centroid table.
4. **GEMV.** Multiply-accumulate the rebuilt mixed-precision weights with x to give y.

The paper's ablation shows why step 3's φ matters: without the midpoint term it reports 0% on GSM8K and WikiText-2 perplexity above 10^8.

### Prefill

For a long prompt, the kernel unpacks all weights at bmax and runs a dense GEMM. The paper reports prefill is about 20% slower than the baseline because of this unpacking.

### Hardware vs software

All of it is GPU software. Thresholds, scales and zero-points are computed offline. The per-token decision, fetch and reconstruction happen inside the Triton kernel. The paper reports no area or power because there is no custom hardware. It also does not describe tile sizes, or whether channels are sorted or grouped by bit-width before the fetch.

## Worked example

*Illustrative numbers, mine, using the paper's formula.* bmax = 8, one layer, thresholds θ_1 = 0.05, θ_2 = 0.2, θ_3 = 0.6, θ_4 = 1.5 for tiers {0, 2, 4, 6, 8}.

Four input channels with activations x = [0.02, 0.3, 1.0, 2.1]:

| Channel | abs x_i | Tier b_i | 2-bit slices read |
|---|---|---|---|
| 0 | 0.02 | 0 | none (skipped) |
| 1 | 0.3 | 4 | slices 7:6 and 5:4 |
| 2 | 1.0 | 6 | slices 7:6, 5:4, 3:2 |
| 3 | 2.1 | 8 | all four |

Average bits = (0+4+6+8)/4 = 4.5 bits per weight for this token.

Now one stored weight in channel 1: q8 = 182 = 1011 0110 in binary. Channel 1 gets b = 4, so we read the top two slices, "10" and "11", giving q4 = 1011 = 11.
- Without correction: 11·2^4 = 176. Error vs 182 = −6.
- With φ = 2^(8−4−1) = 8: 11·16 + 8 = 184. Error = +2.
Then ŵ = s·184 + z. If the same weight were in a b = 2 channel: q2 = 10 = 2, giving 2·64 + 32 = 160.

## Results the paper reports

- Speed (RTX 4090, Qwen3-8B): the paper reports GRINQH is "25% faster" than 4-bit MARLIN while beating 4-bit methods on GSM8K. The text also says "up to 28% faster decoding" and prefill "only 20% slower".
- Throughput table (Table 2, random data, 3000:1 prefill and 1:3000 decode lengths): the paper reports decoding 204.6 tok/s for 2-bit GRINQH-8b (1.28×), 160.4 tok/s for GPTQ 4-bit with MARLIN (1.00×), and 157.6 tok/s for 4-bit GRINQH-8b (0.98×). The fetched table layout was garbled, so treat the exact alignment with care.
- Accuracy, Llama-3.1-8B-Instruct (Table 1; BF16 average 74.35): the paper reports GRINQH-6b-RTN at 3.92 bits averages 73.91, and GRINQH-8b-AnyPrecision at 2.01 bits averages 69.06. At 3 bits the text compares 73.69 for GRINQH with 66.35 for SliM-LLM.
- Accuracy, Qwen3-8B (BF16 average 74.02): the paper reports GRINQH-8b-AnyPrecision at 2.22 bits averages 73.27, against 72.18 for GPTQ 4-bit.
- Against MatGPTQ (Table 6, Llama-3.1-8B-Instruct): the paper reports GRINQH-8b-RTN at 3.96 bits averages 73.79 vs 72.62 for MatGPTQ 4-bit, and GRINQH at 3.00 bits averages 73.68 vs 68.58 for MatGPTQ-EP-Mix'n'Match.
- The abstract-level claim: "up to 20×" lower degradation than competitive 3-bit methods.
- Calibration time (Table 8, RTX 6000 Blackwell, Llama-3.1-8B): the paper reports 42.82 s vs 363.42 s (GPTQ) and 673.14 s (AWQ).

## Limitations and open questions

- **Only an average budget, not an exact one.** The thresholds are calibrated offline so the *average* bit-width over calibration data hits a target. On any one token, the actual number of bytes read can be more or less than the target.
- **Full bmax footprint in DRAM.** All bmax bits are stored, even if most tokens read fewer.
- **Prefill is slower** (about 20%) because weights are unpacked at bmax.
- **Sparsity ceiling.** More than about 30% zero-bit channels hurts accuracy.
- **Some 2-bit settings collapse.** The paper reports Llama-3.2-1B-Instruct at 2.12 bits gets 3.11% on GSM8K.
- **Calibration is a random sweep** over distributions, not an optimizer.
- **GPU only.** No hardware design, no area or power, and no study of DRAM burst efficiency or of how scattered per-channel reads map onto real DRAM transactions.
- Open: what is the best granularity of the precision ladder (2-bit steps vs larger)? How much does memory-transaction granularity on real hardware erode the gain from per-channel decisions?

## What it means for BitSieve

- **This is BitSieve's closest prior art and must be cited prominently.** Both pick precision per input column, per token, from activation magnitude. Both store weights in bit-planes so that lower precision means fewer bytes. Both target batch-1 decoding.
- **Differences BitSieve can claim:**
  1. *Exact byte budget per token.* GRINQH uses fixed thresholds, so bytes per token vary. BitSieve chooses tiers so the bytes fit an exact budget every token.
  2. *Three tiers {skip, 4-bit, 8-bit}* with planes P0/P1 and residual planes R0/R1, versus GRINQH's 2-bit ladder {0, 2, 4, 6, 8}. A coarser ladder is cheaper to schedule in hardware.
  3. *Burst-list generation.* BitSieve turns the per-column decision into DRAM burst lists for 4 AXI HP ports. GRINQH leaves memory access to the GPU's load units and does not study burst granularity.
  4. *FPGA hardware.* Multiplier-free lanes on a Kria KV260 vs a Triton kernel on RTX GPUs. GRINQH reports no area or power, so BitSieve's resource and energy numbers fill a gap.
- **Ideas to borrow or check:**
  - The **midpoint correction φ**. If BitSieve's 4-bit tier is a truncation of the 8-bit code, the paper shows that missing φ is catastrophic. If BitSieve's 4-bit is a separately fitted base with a residual (like BitNest, A3), state that clearly and explain why it avoids the bias.
  - The **p_0 ≈ 30% cap on skipped channels** is a useful sanity limit for BitSieve's skip tier.
  - The **percentile-threshold calibration** (128 samples, averaged per layer) is a cheap baseline policy to compare against BitSieve's exact-budget allocator.
  - Compare at matched average bits, e.g. GRINQH-8b at 4 bits vs BitSieve at the same bytes per token.

## Diagram

```mermaid
flowchart LR
  subgraph OFF["Offline software"]
    Q["Quantize W to bmax bits<br/>RTN / GPTQ / AnyPrec"]
    S["Split into 2-bit slices<br/>MSB first, channel-major"]
    C["Calibrate thresholds<br/>128 Pile samples, percentiles"]
  end
  subgraph DRAM["Off-chip DRAM"]
    P["Bit-planar weights<br/>bmax/2 precision zones"]
  end
  subgraph GPU["GPU Triton kernel, per token"]
    X["Activation x"]
    D["Compare abs x_i with thresholds<br/>b_i in 0,2,4,6,8"]
    F["Fetch top b_i/2 slices<br/>skip b_i = 0"]
    R["Rebuild w = s times q_b shifted + phi, + z"]
    G["GEMV y = W x"]
  end
  Q --> S --> P
  C -->|"thresholds per layer"| D
  X --> D
  D -->|"bits per channel"| F
  P -->|"MSB slices only"| F
  F --> R --> G
  X --> G
```
