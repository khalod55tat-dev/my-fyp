# StrataFlux: Memory-Hierarchy-Native Low-Bit LLM Inference

**Authors / venue / year:** Jake Hyun, Ziyu Zhao, Jae-sun Seo, Mohamed S. Abdelfattah (Cornell University, Carnegie Mellon University) · arXiv preprint 2611.08363 (2026; the paper says the name "StrataFlux" is provisional; no venue named) · **Link:** https://arxiv.org/pdf/2611.08363 · **Read from:** full text, but the fetched copy stopped partway through the appendix (about the first 100,000 of 180,000 characters), so the Mac evaluation and some tuner settings were not seen

## The problem

Quantizing weights and the KV cache (the stored keys and values of past tokens) to very few bits, such as 2 bits, makes an LLM fit in a small GPU and run fast, because fewer bytes move per token. But 2-bit models lose a lot of accuracy, especially on hard reasoning tasks. The obvious fix, keeping higher precision somewhere else (host RAM or SSD) and fetching it when needed, is slow: the link to those memories is much slower than GPU memory, so the GPU stalls.

The paper's question is: can we keep a low-bit copy resident in GPU memory and pull in *only the few extra bits that matter most for this token* from the slower tiers, early enough that the fetch is hidden behind computation?

## Background you need

- **Memory hierarchy.** GPU memory (fast, small) → host RAM over PCIe (slower, bigger) → SSD (slowest, biggest). On *unified-memory* platforms (e.g. DGX Spark, Apple Mac), CPU and GPU share one RAM, and the SSD is the slow tier.
- **Residual / refinement bits.** Extra bits that, added to a low-bit value, give a more precise value. Like the R planes in a bit-plane scheme.
- **Input channel selection.** In y = W·x, channel i is x_i and its weight column. Large |x_i| means the column matters more for this token.
- **CUDA streams and events.** GPU mechanisms that let a copy and a computation run at the same time, with events to say "wait until this copy is done".
- **LRU cache.** "Least recently used": when full, evict whatever was used longest ago.
- **KL divergence.** A measure of how different two probability distributions are; used here to measure how far the model's output drifts from BF16.
- **YAQA, KVarN, DecDEC.** Prior quantizers and kernels that StrataFlux builds on (YAQA for 2-bit weights, KVarN for the KV format, DecDEC's correction kernel).

## Key idea in one paragraph

Keep a low-bit "resident base" of the weights and a compact KV cache in GPU memory. Store **4-bit refinement values** for weights (and refinement bits for KV) in host RAM, or on SSD with a RAM cache. For each layer and token, pick the few input channels (for weights) or token groups (for KV) that matter most, fetch only their refinements, and add them in. To hide the slow fetch, choose the channels using activations from a few blocks *earlier* (lead), and apply some refinements a few blocks *later* (lag), overlapping copies with compute.

## How it works — architecture and microarchitecture

StrataFlux is software in **llama.cpp**, with CUDA and Metal backends. It adapts DecDEC's correction kernel and replaces its approximate "bucket" selection with an exact **radix-sort** selection.

### Memory tiers and what lives where

1. **GPU memory:** low-bit quantized weights (e.g. 2-bit YAQA) and a compact KV cache for *all* tokens.
2. **Pinned host RAM (dedicated GPUs):** the weight and KV refinement data.
3. **SSD + RAM cache (unified memory):** refinement bits on SSD, cached in RAM that the GPU reads directly. Default caches are 128 MiB each for weights and for KV.

### Weight refinement, per linear layer

1. **Chunking.** Split the input channels into chunks of 1,024.
2. **Selection.** In each chunk, select the k channels with the largest |x_i|. There are separate budgets for four projection sets: k_qkv, k_o, k_gu (gate/up) and k_d (down). Why per chunk: it spreads the selected channels across the matrix and keeps selection parallel.
3. **Fetch.** Copy the 4-bit refinement values (with their own scales) for the selected channels.
4. **Apply.** The correction kernel adds x_i × refinement column for each selected channel to the base output.
5. **Refinement fitting (offline).** Refinement values are not just "the next bits". They are fitted on a RedPajama calibration set to also compensate for the *unselected* channels (paper's Eqs. 3–4, with a regularizer λ set to the mean diagonal of a matrix M_k).

### MLP alternative: neuron bundles

Instead of input channels, select k_n neurons per chunk and refine the gate and up *rows* and the down *column* for that neuron together, as a "neuron bundle". The paper says neither channel-wise nor neuron-wise wins every time.

### Hiding latency: lead and lag

1. **Lead.** For QKV and gate/up projections, select channels using the residual-stream activations from s blocks *earlier*. This lets the fetch start s blocks before the data is needed. Why it works: the residual stream changes slowly across layers, so earlier activations are a good guess.
2. **Lag.** For the attention-output and down projections, add the refinement s blocks *late*. The computation proceeds without it and the correction is added into the residual stream later.
3. Copies and compute overlap using **CUDA streams and events**.

### KV refinement (StrataFlux-KV)

1. Built on the **KVarN** format. Each quantized code's interval is subdivided, and the sub-interval index is stored as refinement bits.
2. Token importance is scored from attention weights (max over the query heads that share a KV head).
3. Tokens are grouped (two per group on dedicated GPUs, four on unified memory).
4. Main setting: select 1/128 of groups and add 4 bits per key and per value ("+4/+4").
5. The first 128 tokens and a 128-token current block stay in FP16.
6. The paper notes that KV refinement adds a region that cannot overlap the surrounding attention, so its cost is only partly hidden.

### Cache policy and misses

Weight refinements use their own LRU cache. KV groups share one cache across heads and blocks. On a cache miss, the step can either **skip** the refinement (default on unified memory) or **wait** for it.

### Tuner

An offline tuner searches the channel budgets, shift distance s, MLP scheme and GPU thread-block counts. It minimizes KL divergence from BF16 subject to a slowdown limit of 2.5%, 5%, 10% or 20%.

## Worked example

*Illustrative numbers, mine.* One down-projection with 4,096 input channels, base weights 2-bit, k_d = 8 per 1,024-channel chunk.

1. 4 chunks × 8 = 32 channels selected out of 4,096 (0.8%).
2. Each refinement column is 4 bits × (say) 4,096 outputs = 2 KB, so 32 × 2 KB = 64 KB fetched from host RAM.
3. The base 2-bit matrix (about 4 MB) is already in GPU memory and is read in full.
4. Output y = W_base·x + Σ over the 32 channels of x_i·R_i.
5. Because this is a down projection, StrataFlux may add the 32 corrections s blocks later, so the 64 KB copy has time to finish.

## Results the paper reports

- Llama-3.1-8B-Instruct, 2-bit YAQA weights, RTX 5090: the paper reports WikiText-2 perplexity 9.46 → 8.40 with StrataFlux-W, keeping 95.4% of base throughput.
- Qwen3-8B, 2-bit weights and 2/2-bit KV: the paper reports AIME 2024/2025 accuracy 11.0% → 47.1% at unchanged GPU memory.
- Qwen3-8B, 2-bit YAQA weights, RTX 5090 (Table 2): the paper reports AIME 19.2% → 46.7%.
- Llama-3.1-8B-Instruct at 128K context, 3-bit weights and 2-bit KV: the paper reports perplexity and speed comparable to vLLM with 4-bit AWQ weights and 8-bit KV, using about half the GPU memory.
- RULER at 128K, 2/2 KV, RTX 5090: the paper reports 68.6% → 78.1%.
- Throughput cost of KV refinement at 128K: the paper reports 11.2% (batch 1) and 18.8% (batch 16) on RTX PRO 6000 Max-Q, vs 7.0% and 25.4% on DGX Spark.
- SSD latency on DGX Spark: the paper reports 200 µs median and 709 µs at p99 for 2 KB random reads, vs 21 µs to compute a YAQA 2-bit output projection.
- Miss policy (Table A11, DGX Spark, YAQA 2-bit): the paper reports skipping misses gives 69.2 tok/s at perplexity 8.94; waiting gives 17.9 tok/s at 8.52.

## Limitations and open questions

- **Refinement can be missing.** With the skip-on-miss policy, the model sometimes runs without its corrections. Waiting costs a lot of speed.
- **KV refinement is only partly hidden.**
- **Per-model tuning.** The tuner needs profiling per model, quantizer and platform.
- **No universal MLP scheme** (channel vs neuron bundle).
- **Lead/lag is approximate.** Selection uses stale activations, so the chosen channels are a prediction, not the true top-k.
- The visible text reports no energy or explicit bandwidth numbers beyond the SSD latencies.

## What it means for BitSieve

- **Same core idea at a different memory level.** BitSieve: base and refinement planes both in DRAM, choose per column which to read. StrataFlux: base in fast memory, refinement in slow memory, choose per channel which refinements to fetch. Both use |x_i| to pick channels. Cite it as the "memory-hierarchy" version of activation-guided refinement.
- **Differences:** StrataFlux always reads the full base (no skip tier); it uses top-k per 1,024-channel chunk, a fixed count rather than a byte budget; and it is GPU software. BitSieve can skip columns and holds an exact byte budget.
- **Ideas to borrow:**
  - *Per-chunk top-k* (k per 1,024 channels) is a hardware-friendly alternative to a global sort. BitSieve's selector could use a similar local rule if a global exact-budget sort is too costly.
  - *Lead selection.* Using an earlier activation to start fetching early is a way to hide DRAM latency in BitSieve's burst pipeline, at some accuracy cost.
  - *Fitted refinements* that compensate for unselected channels, rather than plain residual bits, might improve BitSieve's 8-bit tier at equal bytes.
  - The *skip vs wait on miss* trade-off maps to what BitSieve does if a burst list cannot finish within the token's time budget.

## Diagram

```mermaid
flowchart LR
  subgraph GPUMEM["GPU memory: resident"]
    WB["Low-bit base weights<br/>e.g. 2-bit YAQA"]
    KB["Compact KV for all tokens"]
  end
  subgraph SLOW["Host RAM or SSD + RAM cache"]
    WR["4-bit weight refinements<br/>per channel, own scales"]
    KR["KV refinement bits<br/>per token group"]
  end
  subgraph GPU["GPU kernels, per token"]
    X["Residual-stream activation<br/>s blocks early: lead"]
    SEL["Top-k abs x per 1024-channel chunk<br/>radix-sort select"]
    BASE["Base GEMV"]
    COR["Correction kernel<br/>add x_i times refinement"]
    AT["Attention scores pick<br/>1/128 of KV groups"]
  end
  X --> SEL
  SEL -->|"async copy, CUDA streams"| WR
  WR --> COR
  WB --> BASE --> COR
  AT -->|"fetch +4/+4 bits"| KR
  KB --> AT
```
