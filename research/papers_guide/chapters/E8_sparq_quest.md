# SparQ Attention: Bandwidth-Efficient LLM Inference; Quest: Query-Aware Sparsity for Efficient Long-Context LLM Inference
**Authors / venue / year:**
- (a) SparQ: Luka Ribar, Ivan Chelombiev, Luke Hudlass-Galley, Charlie Blake, Carlo Luschi, Douglas Orr (mostly Graphcore Research) · arXiv 2312.04985 (v6, Sept 2024; the page's keywords list ICML, consistent with ICML 2024) · 2023/2024
- (b) Quest: Jiaming Tang, Yilong Zhao, Kan Zhu, Guangxuan Xiao, Baris Kasikci, Song Han (Shanghai Jiao Tong University, MIT, University of Washington, NVIDIA) · ICML 2024 (PMLR volume 235, per the proceedings listing in my search results), arXiv 2406.10774 · 2024

**Link:** (a) https://arxiv.org/html/2312.04985v6 · (b) https://arxiv.org/html/2406.10774v1
**Read from:** full text for both

## The problem
During decoding, each new token's query must be compared with the keys of *all* previous tokens, and the values of all previous tokens are mixed into the output. Those keys and values (the KV cache) sit in off-chip memory. For every generated token, the whole KV cache must be read once, but only a few arithmetic operations are done per byte. So decoding attention is **memory-bandwidth bound**: its speed is set by bytes read, not by FLOPs.

- SparQ frames this through *arithmetic intensity* and shows (its Eq. 1) that attention data transfers dominate when sequences are long relative to batch size.
- Quest gives a sense of scale: about 16 GB of KV cache for Llama-7B at 32K context, and it says loading the KV cache can take over 50% of decode time.

Both papers ask: can we read *much less* of the KV cache per token, while keeping accuracy, and without retraining or permanently throwing tokens away?

## Background you need
- **Attention for one head, one decode step.** Query q (length d_h, the head dimension, e.g. 128). Keys K and values V are S × d_h matrices for S previous tokens. Scores s = q·K^T / sqrt(d_h); p = softmax(s); output o = p·V.
- **Dense cost per head.** Reading K and V once costs about 2·S·d_h numbers. SparQ writes it as M_dense = 2·S·d_h + 2·d_h (the extra term covers writing the new k and v).
- **Attention sparsity.** After softmax, most of the probability mass sits on a few tokens. If we knew which ones, we could fetch only those K/V rows.
- **Eviction vs. selection.** Methods like H2O, StreamingLLM and TOVA *evict* tokens permanently. If a later query needs an evicted token, it is gone. SparQ and Quest *select* per query and keep the full cache, so nothing is lost — they just read less of it each step.
- **Paged KV cache.** Systems like vLLM / FlashInfer store the KV cache in fixed-size *pages* (blocks of tokens). Reads at page granularity are efficient bursts.
- **Upper bound.** For a product q_i·k_i where k_i lies in [m_i, M_i], the largest possible value is max(q_i·m_i, q_i·M_i) — whichever end q_i's sign favours.

## Key idea in one paragraph
Both methods do **two-stage attention**: a cheap first pass reads a small, compressed view of the keys to *estimate* which tokens matter for this specific query, then a second pass reads full K and V only for the top-k tokens. They differ in the cheap view. **SparQ** compresses along the *channel* axis: it looks at the r largest-magnitude components of q, reads only those r columns of K for all tokens to get approximate scores, picks the top-k tokens, does exact attention on them, and adds a small correction using a running mean of V for the unselected mass. **Quest** compresses along the *token* axis: for each page of tokens it keeps per-channel min and max keys (two vectors per page), computes an upper bound on any score in that page, picks the top-K pages, and does exact attention on those pages. In both, the traffic drops from about 2·S·d_h to roughly (small view of all S tokens) + (full rows for k tokens).

## How it works — architecture and microarchitecture

### A. SparQ Attention (per head, per decode step)
1. **Pick query channels.** i_1 = indices of the r largest |q_j|. (For grouped-query attention, |q| is summed within the group before choosing.)
2. **Approximate scores.** Read only columns i_1 of K for all S tokens: ŝ = softmax( q[i_1] · K[:, i_1]^T / τ ), with a corrected temperature τ = sqrt( d_h · ||q[i_1]||_1 / ||q||_1 ). The correction accounts for using only part of the dot product.
3. **Pick tokens.** i_2 = indices of the k largest ŝ.
4. **Exact attention on survivors.** Read full rows K[i_2, :] and V[i_2, :]; compute exact scores and softmax over those k tokens; output y.
5. **Mean-value correction.** α = sum of ŝ over i_2 (the estimated share of attention captured). Final output = α·y + (1 − α)·v̄, where v̄ is a running mean of all value vectors (kept up to date as tokens are added). The paper drops this step for Llama 3 and Mistral, which did better without it.

**Memory transfer** (the paper's Eq. 11):

    M_SparQ = S·r + 2·k·d_h + 4·d_h

S·r = reading r columns of K; 2·k·d_h = reading k full K and V rows; 4·d_h = writing the new k, v and reading/writing v̄. Because S ≫ d_h, r mostly sets the compression ratio.

**Layout trick.** Step 2 reads K by *column* (channel-major) while step 4 reads it by *row* (token-major). For efficient gathers on either axis, SparQ stores K **twice**, in both layouts, at a cost the paper gives as 50% extra memory. A fused gather-then-matmul kernel avoids writing gathered data back to memory.

**Settings.** The benchmarks use r = 32, k = 128; the recommendation is k = 128 and tune r. End-to-end runs use compression 1/8.

### B. Quest (per head, per decode step)
1. **Page metadata (maintained as tokens are added).** The KV cache is split into pages of S_p tokens (e.g. 16). For each page store two d_h-vectors: m (element-wise min of its keys) and M (element-wise max).
2. **Page bound.** For each page and channel i: U_i = max(q_i·m_i, q_i·M_i). The page score is sum_i U_i — an upper bound on q·k for any key in the page.
3. **Top-K pages.** Select the K pages with the highest bound (K is a budget hyperparameter).
4. **Exact attention** on all tokens in the selected pages (FlashInfer paged-attention kernel, fed a sparse page-index list).
5. Quest skips the first two layers, which the paper says are not sparse.

**Memory transfer.** Metadata is 2 key-sized vectors per page of S_p tokens, so reading it costs about the same as 1/S_p of the full K and V. The paper states the total load as roughly 1/S_p + K·S_p/L of the full KV cache (L = context length): the first term is metadata, the second is the selected pages. It reports an 8× reduction in its 64K-context, 16-token-page example.

**Kernels.** CUDA kernels built on FlashInfer; batched top-K from RAFT, which the paper reports costs 5–10 µs for sequence lengths under 128K.

### C. Comparing the two mechanisms
| | SparQ | Quest |
|---|---|---|
| Cheap view | r of d_h channels, every token | min/max per page, every page |
| Cost of view | S·r | about 2·d_h·S / S_p |
| Selection unit | individual tokens | pages (bursts) |
| Extra storage | second copy of K (+50%) | 2 vectors per page |
| Burst-friendly reads | column gathers are scattered unless K is stored twice | page reads are contiguous |

## Worked example
**SparQ transfer counts** (my arithmetic with the paper's formula and its benchmark settings r = 32, k = 128, d_h = 128):
- S = 4096: M_dense = 2·4096·128 + 256 = 1,048,832; M_SparQ = 4096·32 + 2·128·128 + 512 = 164,352 → ratio 6.38. The paper quotes a theoretical 6.4× for this case.
- S = 16384: M_dense = 4,194,560; M_SparQ = 557,568 → 7.52. The paper quotes a theoretical 7.53×.

**Quest page bound** (*illustrative, mine*), d_h = 2, q = [2, −1]:
- Page A min m = [0.1, −0.5], max M = [0.4, 0.3]. U_1 = max(0.2, 0.8) = 0.8; U_2 = max(0.5, −0.3) = 0.5. Bound = 1.3.
- Page B m = [−0.2, 0.2], M = [0.1, 0.9]. U_1 = max(−0.4, 0.2) = 0.2; U_2 = max(−0.2, −0.9) = −0.2. Bound = 0.0.
- With a 1-page budget, read only page A. No key in page B can score above 0.0, so if page A has any key above that, page B cannot hold the top key.

## Results the papers report
**SparQ**
- Abstract: "up to 8× savings in attention data transfers without substantial drops in accuracy", across Llama 2 and 3, Mistral, Gemma and Pythia.
- Llama 2 13B (SQuAD / TriviaQA / CNN-DailyMail at compression 1, 1/2, 1/8): 80.8 / 80.7 / 74.9; 78.7 / 78.8 / 78.2; 22.1 / 22.5 / 21.6 (read from the table layout; treat as approximate).
- Maintains performance up to 128k sequence length at 1/4 compression (r = 32, k adjusted).
- IPU microbenchmark (batch 1, S = 16384): dense 40.4 ms/query vs. SparQ 5.28 ms → **7.41×** (theoretical 7.53×).
- GPU microbenchmark (batch 64, S = 4096, theoretical 6.4×): A100 dense 49 µs vs. SparQ Triton 16 µs (**3.02×**); A10G 128 µs vs. 31 µs (**4.17×**).
- End-to-end CPU (llama.cpp, Llama 2 7B, batch 1, 1/8): up to **2.5×** at the longest sequence.

**Quest**
- Self-attention up to **7.03×** faster than FlashInfer (32K context, 2048-token budget, Llama-2-7B, RTX 4090); up to 4.5× vs. baselines at the same accuracy.
- End-to-end decode **1.74×** (FP16 weights) and **2.23×** (4-bit weights) at 32K context, 2048 budget.
- Passkey retrieval (LongChat-7b-v1.5-32k, 10K): 65% at budget 32, 99% at 64–256, 100% at 512; H2O, TOVA, StreamingLLM 0–8%.
- LongBench: a 1K budget is comparable to the full cache; lossless sparsity ratios between 1/5 and 1/10 on the tasks listed.
- vs. TOVA at equal accuracy: 3.82× (GovReport) and 4.54× (TriviaQA) faster.

## Limitations and open questions
- **SparQ:** storing K twice costs 50% more memory; the authors call for alternatives. Column gathers are inefficient without it. They say further work is needed to show gains at small batch sizes (relevant to batch-1 decoding). The GPU end-to-end H100 result is described without figures.
- **Quest:** page granularity can pull in many unneeded tokens if important tokens are scattered; the min/max bound becomes loose for large pages. Metadata reads still scale with context length. The first two layers stay dense.
- Both: gains appear mainly at long contexts. At short contexts the KV cache is small compared with the weights, so total step time barely changes.
- Neither paper reports results on FPGA or with DDR4-class bandwidth.

## What it means for BitSieve
- **Same bandwidth argument as BitSieve, different tensor.** BitSieve already saves DDR traffic on *weights* by selecting columns. SparQ and Quest apply the same "cheap estimate → select → read only what matters" pattern to the *KV cache*. Khalid can cite them as evidence that query-dependent selection keeps accuracy while cutting bytes.
- **Quest suits a DDR4 FPGA better.** Its selection unit is a page — a contiguous burst — so DRAM efficiency stays high. SparQ's column reads are scattered unless K is stored twice. On the KV260's single DDR4 interface, burst-friendly pages matter, just as BitSieve's planner groups selected columns into runs (E6).
- **Hardware cost on BitSieve's VU.** Quest's bound needs, per page, d_h multiplies by q (with sign-select between min and max) and a sum — the same multiply-accumulate datapath as QK. Then a top-K over page bounds — which could reuse BitSieve's histogram-plus-scan selector (as Salca does, E3) instead of a sort.
- **Online softmax still applies.** The selected pages or tokens can be processed in BitSieve's 256-position blocks with the usual online-softmax merge (E1); selection only changes *which* blocks are read.
- **When it matters.** For batch-1 decoding of small models at modest context, weights dominate traffic, so KV sparsity gives little. It becomes worthwhile once KV bytes per step approach weight bytes per step; Khalid can compute that crossover for his model with the formulas above.

## Diagram
```mermaid
flowchart TB
  Q["query q<br/>one head"] --> SQ["SparQ: top-r<br/>query channels"]
  Q --> QB["Quest: per-page bound<br/>sum max q m, q M"]
  KC["K cache<br/>channel-major copy"] -->|"r columns, all tokens"| SQS["approximate scores<br/>softmax with tau"]
  SQ --> SQS
  MD["page metadata<br/>min and max keys"] --> QB
  SQS --> TK["top-k tokens"]
  QB --> TP["top-K pages"]
  TK --> FETCH["fetch full K and V rows<br/>only selected"]
  TP --> FETCH
  FETCH --> ATT["exact attention<br/>online softmax"]
  ATT --> MIX["SparQ only: mix with<br/>mean value v-bar"]
```
