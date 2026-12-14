# Softermax: Hardware/Software Co-Design of an Efficient Softmax for Transformers
**Authors / venue / year:** Jacob R. Stevens, Rangharajan Venkatesan, Steve Dai, Brucek Khailany, Anand Raghunathan · 58th Design Automation Conference (DAC 2021), per the arXiv comment (arXiv 2103.09301) · 2021 · **Link:** https://ar5iv.labs.arxiv.org/html/2103.09301 · **Read from:** full text

## The problem
In convolutional networks softmax runs once at the end and costs almost nothing, so accelerator designers ignored it. Transformers are different. Every attention layer computes a softmax over each row of the score matrix, so the cost grows with the square of sequence length. The paper shows (Fig. 1, BERT-Large on a Volta GPU) that softmax becomes a significant share of run time at longer sequence lengths.

Softmax is awkward in hardware for two reasons:
1. **The exponential** needs either a large look-up table (LUT) or a polynomial (Taylor) series, both costly in area and energy.
2. **The numerically safe form** needs an extra pass over the data to find the maximum first, plus storage for the row while you wait.

Also, the arithmetic is normally done in floating point, while the matrix units of an inference accelerator are 8-bit integer. Softermax tries to make softmax cheap enough to sit next to 8-bit MAC (multiply-accumulate) arrays.

## Background you need
- **Base change.** e^x = 2^{x·log2 e}, with log2 e ≈ 1.4427. So any exponential can be done as a power of two after one multiply. Even better: if the network is fine-tuned to use 2^x directly, the multiply disappears (the "temperature" is learned into the weights).
- **Why 2^x is cheap.** Split x into an integer part n and a fraction f in [0, 1): 2^x = 2^n · 2^f. The 2^n part is a *bit shift*. Only 2^f, a smooth curve between 1 and 2, needs approximating.
- **Fixed-point Q(I, F) format.** A number with I integer bits and F fractional bits. For example Q(6,2) is an 8-bit value with steps of 0.25.
- **Linear piecewise (LPW) approximation.** Split the input range into a few segments and use y ≈ m_s·x + c_s in segment s, with slope m_s and offset c_s stored in a tiny table.
- **Online softmax** (Milakov & Gimelshein, file E1): keep a running max and a running sum; rescale the sum when the max grows. One pass instead of two.
- **Straight-through estimator (STE).** A training trick: in the backward pass, treat a non-differentiable rounding step as if it were the identity, so gradients can flow through quantised operations.

## Key idea in one paragraph
Softermax changes the maths of softmax slightly so that the hardware becomes trivial, and then fine-tunes the network so accuracy does not suffer. Three changes: (1) use base 2 instead of base e, so exponentials become shifts plus a tiny 4-segment table; (2) use an *integer* running maximum (take the ceiling of each score before the max), so that when the max changes, the rescale factor 2^{(old max − new max)} is 2 to an integer power, which is just a shift; (3) do everything in low-precision fixed point with carefully chosen bit-widths, so the unit has 8-bit inputs and outputs and sits beside 8-bit integer MAC hardware. The work is split into an "unnormed softmax" unit inside each processing element (one pass, computes numerators and the running sum) and a "normalization" unit on the path to memory (does the final divide).

## How it works — architecture and microarchitecture

### 1. The modified algorithm
For one row of attention scores x_1 … x_N:
1. **Integer max.** For each incoming slice of scores, compute ceil(x_i) and take the max over the slice. The running max m is therefore always an integer.
2. **Unnormalised numerator.** For each score, compute 2^{x_i − m} using the power-of-two unit.
3. **Running sum with shift-based rescale.** d_new = d_old · 2^{(m_old − m_new)} + sum over the slice of 2^{x_i − m_new}. Because m_old − m_new is an integer ≤ 0, the multiply by 2^{(m_old − m_new)} is a *right shift*.
4. **Normalise later.** Store the unnormalised numerators. When the row is finished, multiply each by 1/d (from a reciprocal unit). If the stored numerators were computed against an older, smaller max, they are rescaled by a shift at this point too.

The paper's small example: vector [2, 1, 3] gives running sums d = 1, then 1.5, then 1.75. (Check: after 2, d = 2^0 = 1; after 1, d = 1 + 2^{−1} = 1.5; after 3, the max rises by 1, so d = 1.5·2^{−1} + 2^0 = 1.75.)

### 2. Bit-widths (the paper's Table I, Q(integer, fraction))
| Signal | Format |
|---|---|
| Input scores | Q(6,2) |
| Local max | Q(6,2) |
| Unnormed values 2^{x−m} | Q(1,15) |
| Running sum (PowSum) | Q(10,6) |
| Reciprocal 1/d | Q(1,7) |
| Output probabilities | Q(1,7) |

Inputs and outputs are 8 bits wide, matching an 8-bit integer datapath.

### 3. Unnormed Softmax unit (one per processing element)
It has three sub-units:
1. **IntMax unit.** Applies ceil() to every score in the slice in parallel, then a max tree. Output: the slice max, merged with the running max.
2. **Power-of-Two unit.** For input x − m (always ≤ 0):
   - split into integer part and fraction;
   - approximate 2^{fraction} with an LPW function over [0, 1) using **four segments**. The fraction is shifted left by 2 (x << 2) so its top 2 bits pick the segment;
   - because the input format has only 2 fractional bits (Q(6,2)), the slope table is not needed: the LPW collapses to a direct table read, lpw = c_lut[int(x_scaled)]. In other words a 4-entry ROM;
   - shift the result right by the integer part.
   The paper contrasts its 4 segments with the 64–128 entries it says general-purpose hardware typically uses.
3. **Reduction unit.** An adder tree sums the slice's 2^{x−m} values. A shifter rescales the old running sum when the max changes. If a row is longer than one slice, partial results are kept in buffers and read back.

### 4. Normalization unit (shared, off the critical path)
1. Reads the final running sum d and computes 1/d using an LPW **reciprocal** unit.
2. For each stored numerator: shift to correct for any max change since it was computed, then multiply by 1/d with an integer multiplier.
3. Writes the 8-bit probabilities out.
It sits between the processing tile and global memory, so it does not slow the MAC pipeline.

### 5. Placement in an accelerator
The baseline is MAGNet, an NVIDIA research DNN accelerator generator. The Unnormed Softmax unit is placed in the post-processing unit (PPU) of each processing element (PE) and is sized to keep up with the MAC array's output rate. So scores flow straight from the matrix-multiply array into softmax without a trip to memory.

### 6. Software side
1. Pre-train normally with standard softmax.
2. Fine-tune on the downstream task with Softermax in the forward pass (base 2, integer max, fixed-point steps). The paper argues this adds no training cost because fine-tuning is needed anyway.
3. Quantise weights and activations to 8 bits using a 99.999% percentile calibrator, with quantisation-aware fine-tuning.
4. Backward pass uses the STE through the rounding steps.

## Worked example
*Illustrative (mine), following the paper's scheme with 2 fractional bits.* Scores arrive in two slices: [1.25, 0.5] then [2.75, 1.0].

**Slice 1.** ceil → [2, 1], slice max = 2, so m = 2.
- 2^{1.25 − 2} = 2^{−0.75}. Write −0.75 = −1 + 0.25: integer part −1, fraction 0.25 → table entry for 2^{0.25} ≈ 1.189, shift right 1 → 0.595.
- 2^{0.5 − 2} = 2^{−1.5} = 2^{−2}·2^{0.5} ≈ 1.414/4 = 0.354.
- d = 0.595 + 0.354 = 0.949.

**Slice 2.** ceil → [3, 1], slice max = 3, new m = 3. Rescale old d by 2^{2−3}: shift right 1 → 0.474.
- 2^{2.75 − 3} = 2^{−0.25} = 2^{−1}·2^{0.75} ≈ 1.682/2 = 0.841.
- 2^{1.0 − 3} = 2^{−2} = 0.25.
- d = 0.474 + 0.841 + 0.25 = 1.565.

**Normalise.** 1/d ≈ 0.639. The two numerators from slice 1 were computed against m = 2, so shift them right by 1 first (0.297, 0.177), then multiply by 0.639: outputs ≈ [0.190, 0.113, 0.537, 0.160]. They sum to 1.0. Note that every rescale was a shift; the only "real" multiplies are in the final normalisation.

## Results the paper reports
**Accuracy** (Table III, 8-bit quantised baseline vs. Softermax):
| Task | BERT-Base | BERT-Large |
|---|---|---|
| SQuAD | 86.28 / 85.86 | 89.40 / 89.46 |
| RTE | 62.45 / 64.26 | 65.70 / 69.68 |
| CoLA | 53.65 / 56.76 | 59.58 / 60.10 |
| MRPC | 84.31 / 84.07 | 86.03 / 86.27 |
| QNLI | 90.77 / 90.41 | 92.09 / 91.76 |
| QQP | 90.71 / 90.83 | 91.24 / 90.90 |
| SST-2 | 92.09 / 92.20 | 92.89 / 92.66 |
| STS-B | 87.86 / 87.78 | 89.39 / 89.55 |
| MNLI | 83.27 / 83.80 | 85.87 / 85.74 |

The paper reports the worst drop is under 0.5%, and an average change of +0.9% (BERT-Base) and +0.7% (BERT-Large).

**Hardware** (Table IV, relative to a 16-bit floating-point DesignWare baseline, SQuAD sequence length 384, TSMC 7 nm at 0.67 V, Catapult HLS + Design Compiler + PT-PX):
- Unnormed Softmax unit: 0.25× area, 0.10× energy — the paper reports **4× smaller and 9.53× more energy efficient**.
- Normalization unit: 0.65× area, 0.39× energy — **1.54× smaller, 2.53× more energy efficient**.
- Full 32-wide MAGNet PE: 0.90× area, 0.43× energy — **1.11× more area efficient, 2.35× more energy efficient**.
- Energy vs. sequence length (16- and 32-wide PEs) is shown only in a figure; the text says Softermax "scales much better" without numbers.

## Limitations and open questions
- The baseline is 16-bit float DesignWare, which the paper itself calls optimistic for the baseline (GPUs use 32-bit). Gains against other low-cost softmax designs are not measured.
- Accuracy is shown only for BERT-Base and BERT-Large encoder tasks. Decoder LLMs, long contexts and generation quality are not tested.
- Softermax needs fine-tuning. A pre-trained model used "as is" (as in most LLM inference, including BitSieve) does not get that recovery step.
- No throughput or latency numbers are given; the paper focuses on area and energy.
- Very coarse 2-bit fractional input means the score resolution is 0.25. Whether that is enough for long-context LLM attention is open.

## What it means for BitSieve
- **exp2 ROM special-function unit.** BitSieve's VU already uses exp2 / rcp / rsqrt ROM-based units. Softermax is the direct precedent: split x into integer and fraction, look up 2^{frac} in a small ROM, shift by the integer. The paper's 4-entry table shows how small the ROM can be when the input has few fractional bits; BitSieve can justify its ROM depth by the fraction bits it keeps.
- **No fine-tuning in BitSieve.** Because BitSieve runs unmodified pre-trained models, it should *not* change the base of the softmax. Instead, pre-multiply scores by log2 e (one constant multiply, or fold it into the 1/sqrt(d) attention scale) so that exp2 gives the exact softmax.
- **Integer-max trick for block rescale.** In BitSieve's 256-position online softmax, the rescale factor 2^{(m_old − m_new)} could be made a pure shift by rounding the block max up to an integer (in the log2 domain). This removes one exp2 lookup and one multiply per block, at the cost of slightly smaller exponents (still safe, since ceil(m) ≥ m).
- **rcp unit.** Softermax's LPW reciprocal plus integer multiply mirrors BitSieve's rcp ROM used once per row for 1/d. Since it runs once per row, it is off the critical path, exactly as in Softermax's Normalization unit.
- **Placement.** Softermax puts the unnormed unit right after the MAC array so scores never go to memory. That supports keeping BitSieve's score blocks on-chip between QK and softmax.

## Diagram
```mermaid
flowchart LR
  S["8-bit scores<br/>Q 6.2 slice"] --> IM["IntMax unit<br/>ceil then max"]
  IM -->|"integer running max m"| P2["Power-of-Two unit<br/>split int and frac"]
  S --> P2
  P2 --> LUT["4-entry LPW table<br/>2^frac"]
  LUT --> SH["shift by<br/>integer part"]
  SH --> RD["Reduction unit<br/>adder tree"]
  IM -->|"max changed: shift old sum"| RD
  SH --> BUF["unnormed numerators<br/>Q 1.15 buffer"]
  RD -->|"PowSum d"| RCP["LPW reciprocal<br/>1/d"]
  BUF --> NU["Normalization unit<br/>shift and multiply"]
  RCP --> NU
  NU --> OUT["8-bit probabilities<br/>Q 1.7"]
```
