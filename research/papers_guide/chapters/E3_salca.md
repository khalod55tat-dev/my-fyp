# Salca: A Sparsity-Aware Hardware Accelerator for Efficient Long-Context Attention Decoding
**Authors / venue / year:** Wang Fan, Wei Cao, Xi Zha, Kedi Ma, Mingqian Sun, Jialin Chen, Fengzhe Zhang, Fan Zhang (Fudan University, Shanghai) · arXiv 2604.24820 (venue not stated in the text I read) · 2026 (arXiv ID dates it to April 2026) · **Link:** https://arxiv.org/pdf/2604.24820 · **Read from:** full text (PDF; the author list and a few numbers in the performance-model section were garbled in extraction and are flagged)

## The problem
When a large language model (LLM) generates text one token at a time ("decoding"), each new token must attend to every earlier token. The keys and values of all earlier tokens are kept in the *KV cache*. For long inputs, the KV cache is huge and lives in off-chip HBM (high-bandwidth memory), so decoding attention is limited by memory bandwidth, not by arithmetic. The paper reports that at 32K input tokens, decoding attention is under 1% of FLOPs but over 65% of attention latency.

*Sparse attention* says: only a few earlier tokens really matter for each query, so fetch only those. But the paper identifies three obstacles when doing this in hardware at long lengths:
1. **Prediction overhead.** To know which tokens matter, you must estimate a relevance score for *every* token, which itself reads a lot of key data.
2. **Top-K cost.** Choosing the K best of n tokens by sorting or a heap costs O(n log k) and is hard to pipeline.
3. **Poor data supply.** The KV cache does not fit in on-chip SRAM, and scattered (sparse) reads waste HBM bandwidth because of bank/channel conflicts.

Salca is an ASIC (application-specific integrated circuit) that attacks all three.

## Background you need
- **Attention for one decode step.** Query q (length d, the head dimension; d = 128 in the paper's models). Score for earlier token i: s_i = q · k_i. Probabilities p = softmax(s). Output o = sum_i p_i v_i.
- **Top-K sparse attention.** Keep only the K tokens with the largest s_i and do exact attention on them. The trick is to find them without computing every s_i exactly.
- **Channel ("feature") sparsity.** The dot product q · k is a sum over d channels. In practice a few channels have much larger key magnitudes ("heavy" or outlier channels) and dominate the sum. Using only those channels gives a cheap, rough score.
- **Low-bit quantisation.** Storing keys in 2 bits instead of 16 cuts memory traffic by 8×. Asymmetric quantisation uses a min and a scale (so the 4 levels can cover a range not centred on zero); symmetric uses only a scale.
- **Histogram top-K.** If scores are small integers (say INT8, 256 possible values), you can count how many scores fall in each value ("bin"), then walk the bins from the top, adding counts, until the total reaches K. The bin where that happens is the threshold. Every score ≥ threshold is selected. This is O(n) with no sorting.
- **HBM pseudo-channels (PCs).** HBM is split into many independent channels. If consecutive requests target the same channel, they queue up (a *conflict*). Spreading requests across channels keeps bandwidth high.

## Key idea in one paragraph
Salca predicts which tokens matter using a very cheap approximate score: only the half of the key channels that are "heavy" (chosen once at prefill), with those key channels stored in 2-bit asymmetric format and the query in 3-bit symmetric format. These approximate scores are rounded to INT8 and smoothed with a small max-pooling window, then a 256-bin histogram finds the top-K threshold in one pass, and a second pass emits the indices of all tokens above it. A five-stage hardware pipeline does this (stages 1–3) and then fetches only the selected full-precision K and V rows for exact attention with online softmax (stages 4–5). A memory layout and a reorder window spread the sparse reads across HBM pseudo-channels to avoid conflicts.

## How it works — architecture and microarchitecture

### 1. Offline / prefill set-up: heavy channels and core features
1. Choose a feature-sparsity s_f; keep r = s_f × d channels. The hardware uses **s_f = 1/2**.
2. During prefill, compute channel importance S_j = sum_i |key[i, j]| over all prefill tokens i.
3. I_heavy = the r channels with the largest S_j. This set is fixed for the input.
4. Store the heavy key channels, quantised to **2-bit asymmetric**, in a separate contiguous region called "core features". Full-precision K and V are stored separately for later exact attention.

Why 2 bits: the paper's ablation (Table 7) reports that 1-bit badly distorts the ranking, 3-bit gives slight gains but costs 1.5× more memory access, and 2-bit asymmetric is close to full precision. The paper says this beats a conventional 4-bit scheme and halves memory and compute overhead; combined with feature sparsity the reduction reaches 8×.

### 2. Per decode step: approximate scores (pipeline stage 1, "relevance")
1. Quantise the heavy channels of q to **3-bit symmetric** (the paper reports 4-bit gave only marginal gains). q stays on-chip, so its width does not affect memory traffic.
2. Stream the 2-bit core features from HBM. For each token i, compute Ã_i = sum_{j in I_heavy} q_j · k_ij using low-precision multipliers and adder trees.
3. Dequantise and write scores into a Score RAM.

### 3. Top-K by histogram (pipeline stage 2, "threshold")
1. **Quantise scores to INT8.**
2. **1-D max-pooling** with stride 1 (optional; a bypass exists). Each token's score becomes the max over a small window of neighbours, so tokens next to an important token are kept too. Pooling is done *after* INT8 quantisation so it can use cheap 8-bit comparators. The max-pooling unit is a hierarchical comparison tree that reuses partial results; for window r = 7, three comparison stages build windows of 3, 5 and 7.
3. **Histogram.** 256 bins, one per INT8 value. Each score increments its bin. Implemented as a pseudo-dual-port SRAM with a read–accumulate–write pipeline. Two delay registers forward results to avoid read-after-write hazards when the same bin is hit twice in a row. Each entry carries (layer_id, head_id) tags, so stale counts from a previous head are ignored rather than clearing all 256 entries (which would cost 256 cycles).
4. **Threshold scan.** Walk from bin 255 downwards, adding counts. Stop when the running count reaches K. That bin gives the threshold T_top.

### 4. Index extraction (pipeline stage 3, "traverse")
1. Second pass over the quantised scores in the Quant RAM: compare each to T_top to make a keep/drop mask.
2. **Compaction.** A modified bitonic sorting network packs the kept indices together.
3. A chunked dense-store scheme writes the variable-length index list across b banks, with a fragment register holding leftovers between chunks.
Ties: every score equal to the threshold bin is kept, so the set can be slightly larger than K. The paper estimates about 0.39% of data per bin on average, so about a 0.19% increase in set size, which it calls negligible against a retention rate of about 5%.

### 5. Exact sparse attention (stages 4–5)
1. Fetch full K rows for the selected indices; stage 4 computes segmented dot products q · k_i and tracks the running max.
2. Stage 5 runs online softmax and multiplies by the fetched V rows to accumulate the output.
Double buffers between stages let different heads occupy different stages at once (head-level pipelining).

### 6. Memory system
- One HBM2 stack with **32 pseudo-channels**; HBM at 1 GHz, compute at 500 MHz.
- Core features are stored contiguously (good streaming). For K/V, the low bits of the token index select the PC, so consecutive tokens fall in different channels.
- The HBM is split into two regions, each with a core-feature part (about 1/8) and a K/V part (about 7/8); the roles swap at capacity boundaries.
- **Reorder window.** Sparse indices can still collide on the same PC. A window of pending requests is reordered to avoid conflicts. The paper reports conflict rate falls from 2.18 (window 8) to 1.17 (window 128) and 1.09 (window 256); it chose 128.
- **Channel allocation.** A performance model balances bandwidth between the two phases; the paper uses 11 PCs for pre-computing (approximate scores) and 16 for attention. It reports a minimum supported retention of 5.8%. Some intermediate values of this model were garbled in my copy, so I do not repeat them.

## Worked example
*Illustrative (mine).* Ten tokens, approximate INT8 scores after pooling (using small numbers for readability): [3, 7, 7, 2, 9, 4, 7, 1, 9, 5]. Want K = 4.

1. **Histogram:** bin 9 → 2, bin 7 → 3, bin 5 → 1, bin 4 → 1, bin 3 → 1, bin 2 → 1, bin 1 → 1.
2. **Scan from the top:** bin 9: running = 2 (< 4). bin 8: 2. bin 7: running = 5 (≥ 4) → stop. T_top = 7.
3. **Second pass:** keep scores ≥ 7: indices {1, 2, 4, 6, 8}. That is 5, not 4, because of the tie at 7 — the same over-selection the paper discusses.
4. **Compaction:** mask 0110101010 → packed list [1, 2, 4, 6, 8].
5. **Fetch** only those 5 K/V rows (out of 10) for exact attention.

Cost: two linear passes and a 256-step scan, no sort.

## Results the paper reports
- **Accuracy (LongBench, top-1024 tokens, about 9.4% retention, average score):** LongChat-v1.5-7B-32k: full 35.46, Std_topk 30.30, Pl_topk 34.80, Salca 35.15. Vicuna-v1.5-7B-16k: full 30.52, Std_topk 25.32, Pl_topk 28.99, Salca 29.73. ChatGLM3-6B-32k: full 50.40, Std_topk 50.35, Loki 50.37, Salca 50.35. (Std_topk and Pl_topk are the paper's baseline labels; Pl_topk appears to be top-k with pooling.) The paper reports ChatGLM3 reaching 6.22% average retention with negligible loss.
- **Throughput:** at 1% accuracy loss, **2.81×** over a dense GPU baseline (GPU_D); at 2% loss, **3.82×**. Against a GPU running sparse attention at the same loss: **7.1×** (1%) and **5.3×** (2%). The sparse method gives 2.58× over a dense ASIC baseline, and conflict elimination adds 1.87×.
- **Energy efficiency:** dense ASIC is 14.55× better than the dense GPU; Salca is **51.11×** (1% loss) and **74.19×** (2% loss) better than the dense GPU.
- **Silicon:** TSMC 28 nm, Synopsys Design Compiler, 500 MHz. **6.4 mm²**, **0.933 W** core power; HBM power 9.85 W. Buffers are 87% of area and 68% of power. Per stage (mm² / W): relevance 0.0734 / 0.0275; threshold 0.1973 / 0.088; traverse 0.04485 / 0.007; QK multiply 0.2077 / 0.0659; softmax + PV 0.319 / 0.1116.
- **Table 6 comparison:** 4350 GOPS, 4662 GOPS/W (core), 680 GOPS/mm², 87% memory and compute savings; claimed at least 3.5× throughput and 1.97× area efficiency over prior accelerators.

## Limitations and open questions
- The heavy-channel set is fixed at prefill. If the important channels change during a long generation, the prediction may degrade; the paper does not study this.
- Ties at the threshold bin enlarge the set slightly; fine for retention, but the hardware must handle a variable-length index list (hence the dense-store scheme).
- Histogram counter widths / overflow for very long sequences are not discussed.
- The design assumes HBM with 32 PCs. On a DDR4 board like the KV260 (few channels), the conflict-avoidance part does not transfer directly.
- Accuracy is shown on LongBench with 6–7B models; behaviour on smaller models or with weight quantisation is not reported.
- The venue was not stated in the text I read.

## What it means for BitSieve
- **Histogram top-K front-end.** BitSieve's front-end picks columns with a 15-bin histogram and a scan. That is Salca's threshold unit in miniature: count per bin, scan from the top until the budget is met, then a second pass emits the kept indices. Salca gives Khalid (a) a published precedent, (b) the tie-handling argument (accept a few extra items rather than break ties), and (c) microarchitecture tips: read–accumulate–write with forwarding registers to handle back-to-back hits on one bin, and tag-based lazy clearing instead of a reset pass. With 15 bins, clearing is cheap anyway, but the hazard-forwarding point still applies.
- **Compaction.** Salca's mask → bitonic-network compaction is one way to turn "keep" bits into a dense index list. BitSieve's planner does a related job (finding runs of selected columns with a parallel prefix); a prefix-sum over the mask is the other standard way to compute each kept item's output slot (see E6, Kogge–Stone).
- **Cheap approximate scoring.** The "few heavy channels at 2 bits" idea is relevant if BitSieve ever adds KV-cache sparsity to the VU's attention. The cost model (approximate pass reads r/d × 2/16 of the key bytes) is a useful template for a "is it worth it on DDR4?" calculation.
- **Online softmax on the selected rows** (stages 4–5) matches BitSieve's VU.

## Diagram
```mermaid
flowchart LR
  Q["query q<br/>heavy channels 3-bit"] --> REL["Stage 1 relevance<br/>low-bit dot products"]
  CF["core features<br/>2-bit heavy key channels in HBM"] --> REL
  REL --> QZ["INT8 quantise<br/>plus max-pool"]
  QZ --> HIST["256-bin histogram<br/>read-accumulate-write"]
  HIST --> SCAN["scan bins high to low<br/>until count reaches K"]
  SCAN -->|"threshold T"| TRV["Stage 3 traverse<br/>mask and compaction"]
  QZ --> TRV
  TRV -->|"index list"| RW["reorder window<br/>avoid PC conflicts"]
  RW --> KV["fetch selected<br/>full K and V rows"]
  KV --> ATT["Stages 4-5<br/>QK, online softmax, PV"]
```
