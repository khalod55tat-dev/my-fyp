# Activation Sparsity with Weight Approximation for Faster LLM Decoding on Offloaded Weights (SpAx)

**Authors / venue / year:** JuneHyung Kim (LG Electronics), Sankeerth Durvasula, Nandita Vijaykumar (University of Toronto) · arXiv preprint 2610.02598 (October 2026 listing; the text itself names no venue or year) · **Link:** https://arxiv.org/pdf/2610.02598 · **Read from:** full text

## The problem

Many users want to run an LLM whose weights do not fit in GPU memory. The usual fix is **offloading**: keep the weights in CPU RAM (or even on an SSD) and copy each layer's weights to the GPU when needed. At batch size 1, each token needs every weight once, so every token pays for moving the whole model across PCIe (Peripheral Component Interconnect Express) or out of flash. The paper's own timing table shows this. For Llama-3.1-8B in BF16 with CPU offload, the paper reports a dense step of 1,156 ms, of which 1,118 ms is transfer and only 26 ms is GPU compute.

An existing fix is **training-free activation sparsity** (e.g. TEAL). If an input activation x_i is near zero, skip reading weight column i. This saves transfer, but the paper notes that quality falls sharply once too many columns are skipped. The choice is binary: a column is either read in full or dropped. There is nothing in between.

## Background you need

- **Offloading.** Weights live in a slower, larger memory (pinned CPU RAM over PCIe, or an NVMe solid-state drive). They are streamed to the GPU per layer. The bottleneck is the link bandwidth, not the GPU.
- **Activation sparsity.** In y = W·x, columns of W whose x_i is small contribute little. *Training-free* methods pick these columns at run time by thresholding |x_i|, without retraining the model. TEAL, WINA, LaRoSA and R-Sparse are such methods. WINA and LaRoSA add rotations and R-Sparse adds low-rank factors.
- **Weight approximation.** Store a cheap, low-bit version of each column. Read it instead of the full column when the column matters a bit but not a lot.
- **Lloyd–Max quantizer.** A scalar quantizer whose levels are placed to minimize mean-squared error for the actual value distribution, instead of being evenly spaced.
- **Trellis-coded quantization (TCQ).** Each weight's code depends on its neighbours' codes through a shift register. The encoder picks the best path through a trellis using the **Viterbi algorithm**. This gives better accuracy per bit than scalar coding, at the cost of slower decoding. QTIP is a known trellis quantizer.
- **Q4_K_M.** A 4-bit weight format from llama.cpp, used here as a "deployment format".

## Key idea in one paragraph

Replace keep-or-skip with **three tiers per column**, decided each token by activation magnitude. The most important columns (top tier) are read in their normal deployment format (BF16 or Q4_K_M). The next group (middle tier) is read as a separately stored **2-bit approximation** and rebuilt on the GPU. The rest (bottom tier) are skipped. Because the middle tier costs only a fraction of a full column, you can keep many more columns "partly alive" for the same transfer budget. The paper reports this keeps quality far better than pure skipping at the same bytes.

## How it works — architecture and microarchitecture

SpAx is a software system built on **llama.cpp**. There is no custom hardware. The "architecture" is a data layout, an offline encoder and calibrator, and a per-token read-and-compute flow.

### Components

1. **Column grouping.** In each transformer layer, matrices that share an input are put in one group, and they share one activation ranking and one (k_top, k_mid) choice. The four groups are (W_q, W_k, W_v), (W_o), (W_gate, W_up) and (W_down). Why: these matrices see the same x, so one ranking serves them all, and the extra reads can be merged.
2. **Middle-tier codec (offline).** Every column is also encoded into a 2-bit form, independently, so any single column can be read alone. Two codecs are offered:
   - *Scalar 2-bit Lloyd–Max.* Each column j stores two scales, s_{j,0} = (h_j + l_j)/2 and s_{j,1} = (h_j − l_j)/2, where l_j and h_j are representative lower and upper magnitudes. Each weight's 2-bit code is two signs e1, e2 ∈ {−1, +1}, rebuilt as ŵ = e1·s_{j,0} + e2·s_{j,1}. That gives four levels: ±h_j and ±l_j.
   - *Trellis ("bitshift trellis") coding.* One shared codebook of 2^16 values drawn once from a standard normal. Each weight's 16-bit index is formed from its own 2-bit code and the 7 preceding codes in its column (an 8-code window). Each column has one scale equal to its RMS. Codes are chosen jointly with Viterbi. Decoding is one table lookup and one multiply per weight. The paper reports the codebook is 256 KB for the whole model.
3. **Memory layout.** Within each group, the columns are stored contiguously in activation-index order. The 2-bit codes live in a separate region. When selected column ranges are adjacent, they are merged into one read request. Why: fewer, larger reads use PCIe and flash much better than many tiny reads.
4. **Budget and calibration (offline).** The budget is the fraction of bytes read: budget = (k_top + ρ·k_mid)/n, where n is the number of columns and ρ is the middle tier's compression ratio (paper's Eq. 5). The budget counts weights, codes and any extras such as the codebook, rotations or low-rank factors. Calibration uses the WikiText-2 train split in two steps:
   - Step 1 (greedy): per layer, repeatedly lower one group's budget by 0.05, choosing the group whose cut gives the lowest ℓ2 output error.
   - Step 2 (grid): for each group's budget, start at k_mid = 0, then lower k_top in equal steps while raising k_mid to hold the budget constant. Keep the split with the lowest output error.

### Per-token dataflow (one layer group)

1. **Rank.** Take the activation x. Sort its entries by |x_i|. No trained predictor is used.
2. **Assign tiers.** The top k_top columns are "top tier", the next k_mid are "middle tier", the rest are "bottom tier".
3. **Fetch.** Copy the selected top-tier columns (full format) and the middle-tier 2-bit codes plus their scales from CPU RAM over PCIe 4.0 x8, or from NVMe with direct I/O (bypassing the OS page cache). Merge adjacent ranges.
4. **Rebuild.** On the GPU, decode middle-tier columns into approximate weights Ĉ.
5. **Compute.** y = Σ over top-tier columns of x_i·C_i + Σ over middle-tier columns of x_i·Ĉ_i. The paper writes this as e.g. x2·C2 + x0·Ĉ0 + x3·Ĉ3.

The paper does not describe pipelining or overlap of the transfer with the compute. Prefill stays dense.

### Where time goes

The paper's Table 3 (Llama-3.1-8B, all layers offloaded, +10% perplexity tolerance) breaks one step into GPU, transfer and other time:

| Setting | GPU ms | Transfer ms | Other ms | Total ms |
|---|---|---|---|---|
| BF16 dense, CPU | 26 | 1,118 | 12 | 1,156 |
| BF16 SpAx-trellis, CPU | 64 | 302 | 31 | 397 |
| BF16 SpAx-scalar, CPU | 27 | 388 | 34 | 449 |
| BF16 SpAx-trellis, flash | — | 834 | 134 | 1,032 |
| Q4_K_M SpAx-trellis, CPU | 52 | 142 | 33 | 227 |

This shows the design trade: trellis moves fewer bytes but costs more GPU time to decode.

## Worked example

*Illustrative numbers, mine.* One group with n = 8 columns in BF16 (2 bytes/weight), 4096 rows per column. A full column is 8 KB. A 2-bit code column is 1 KB plus two scales, so ρ ≈ 1/8.

Activations, ranked by magnitude: x3 = 2.0, x0 = 1.1, x6 = 0.5, x1 = 0.3, x5 = 0.1, x2, x4, x7 ≈ 0.

Choose k_top = 2, k_mid = 3:
- Top tier: columns 3 and 0, read at 8 KB each = 16 KB.
- Middle tier: columns 6, 1, 5, read at about 1 KB each = 3 KB.
- Bottom: columns 2, 4, 7, not read.

Bytes = 19 KB out of 64 KB, a budget of (2 + 3/8)/8 ≈ 0.30.

Scalar decode of one middle-tier weight in column 6, with l = 0.01 and h = 0.05: s0 = 0.03, s1 = 0.02. Code (e1, e2) = (+1, −1) gives ŵ = 0.03 − 0.02 = 0.01. Code (−1, −1) gives −0.05.

## Results the paper reports

Setup: RTX 4090, PCIe 4.0 x8, 128 GB RAM, NVMe SSD, llama.cpp, batch 1, all weights offloaded unless noted. Models: Llama-3.1-8B, Gemma-4-31B, Qwen3.6-27B. Baselines: TEAL, WINA, LaRoSA, R-Sparse, dense.

- At ≤10% perplexity increase, CPU offload: the paper reports 3.86× average speedup over dense (up to 5.57×) in BF16, and 2.06× (up to 2.74×) with 4-bit weights. TEAL gets 1.94× and 1.85×.
- Flash offload: the paper reports 3.31× average (up to 4.81×) in BF16, and 1.54× (up to 2.03×) at 4-bit. TEAL gets 1.82× and 1.48×.
- Llama-3.1-8B BF16 at 10% tolerance: the paper reports a SpAx byte budget of 27% vs 57% for TEAL, with perplexity 6.87 (+10.1%) vs 6.89 (+10.4%), dense 6.24.
- Downstream accuracy at 10%: the paper reports SpAx loses up to about 4 points vs dense, and about 6 on GSM8K.
- Against 2-bit QTIP at the same budget: the paper reports a perplexity increase of 44.8% for QTIP vs 13.5% (SpAx-trellis) and 21.5% (SpAx-scalar).
- Trellis GPU reconstruction: the paper reports 52–64 ms vs 22–27 ms for scalar.

## Limitations and open questions

- **Over-fetch on flash.** Flash reads have coarse granularity. The paper reports about 1.52× the needed bytes in Q4_K_M.
- **Trellis decoding is slow** on the GPU, so the scalar codec wins for Q4_K_M with CPU offload.
- **Smaller gains with 4-bit base weights.** A 2-bit code saves less relative to a 4-bit column than to a 16-bit one.
- **Accuracy loss grows** at 20% tolerance (about twice the 10% loss).
- **Extra storage.** The 2-bit copy is stored *in addition* to the full weights. It is not nested inside them.
- **No transfer/compute overlap** is described. Batch 1 only, with dense prefill.
- The paper did not compare with GRINQH, saying it found no public code.

## What it means for BitSieve

- **Very close in spirit: three tiers per column, chosen by activation magnitude, under a byte budget.** SpAx's {full, 2-bit approximation, skip} maps closely to BitSieve's {8-bit nested, 4-bit, skip}. Cite it as concurrent prior art.
- **Key differences:**
  1. SpAx's low tier is a *separate* copy (extra storage). BitSieve's 4-bit tier is *nested* inside the 8-bit weights (P0/P1 are part of the 8-bit word, with R0/R1 as residual planes), so no extra footprint.
  2. SpAx's budget is a calibrated per-group fraction (k_top, k_mid fixed per group offline). BitSieve enforces an *exact* byte budget per token at run time.
  3. SpAx sorts activations fully. A hardware design wants something cheaper than a full sort (thresholds, histograms, or partial selection), which is a point BitSieve can discuss.
  4. SpAx is GPU plus PCIe/NVMe. BitSieve is an FPGA reading LPDDR4 through AXI HP ports. SpAx's 1.52× flash over-fetch result is a direct example of the *granularity problem* BitSieve's burst lists address.
- **Borrow:** the idea of *merging adjacent selected ranges into one read* (BitSieve's burst coalescing); the two-step budget calibration (greedy per-group, then split between tiers) as a way to set per-layer budgets; reporting a GPU/transfer/other time breakdown like Table 3.

## Diagram

```mermaid
flowchart LR
  subgraph OFF["Offline"]
    E["Encode every column<br/>2-bit scalar or trellis"]
    K["Calibrate k_top, k_mid<br/>greedy then grid, WikiText-2"]
  end
  subgraph HOST["Host memory: CPU RAM or NVMe"]
    W["Full columns<br/>BF16 or Q4_K_M"]
    C["2-bit code region<br/>plus per-column scales"]
  end
  subgraph GPU["GPU, per token"]
    X["Activation x"]
    R["Rank abs x_i<br/>shared per input group"]
    T["Assign tiers<br/>top / middle / skip"]
    D["Rebuild middle-tier columns"]
    Y["y = top cols times x + approx cols times x"]
  end
  E --> C
  K -->|"tier sizes"| T
  X --> R --> T
  T -->|"merged reads, PCIe"| W
  T -->|"merged reads, PCIe"| C
  W -->|"top-tier columns"| Y
  C -->|"codes"| D --> Y
```
