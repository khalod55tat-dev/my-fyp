# BitSieve research run 10 · 7 Dec 2026 · PM · LM-head study (Qwen3-0.6B)

## Summary
- **A two-pass LM head removes the last big bottleneck.** Pass 1 runs the tied head (151 936 × 1024) on the BitSieve engine at the N3.0 budget, as a "screen". Pass 2 recomputes only the 128 highest-scoring rows at INT8 on the VU, from a new row-major copy. With N3.0 layers this gives **64.8 tok/s against 46.6 with the A3.1 INT8 head (1.39×)**, for +2 % KL (0.241 vs 0.236 wiki, 0.149 vs 0.147 code) [meas quality, sim time].
- **Against dense INT4 (40.9 tok/s with an INT8 head, 51.1 with an INT4 head), BitSieve is now 1.58× / 1.27× faster at half the KL** (0.241 vs 0.486 / 0.517 on wiki) [sim, engine only]. Under the pessimistic DRAM model: 53.5 vs 40.8 tok/s.
- **The screen only has to rank.** For every screen tested, the pass-1 top-32 rows contained the FP model's argmax in all 2 912 scored positions (FP layers), and greedy top-1 equals the INT8 head's [meas].
- **Per-token column choice beats a static outlier keep-list.** The head input h is heavy-tailed (16 channels hold 53 % of Σh²), but at equal bytes the per-token 8-b columns (hardware scan) beat a fixed list of hot columns (KL 0.0158 vs 0.0177 at 4.25 b/w; 0.0125 vs 0.0160 at 4.5 b/w). This supports C1.
- Spec changes in A3 §4, §5, §6.6, §7.1, §7.4, §9, §11, §12: top-K tracker on the reduce output, row-major INT8 head copy (≈ 157 MB, KV260 only), descriptor bits topk_en / log2K. Solid redraw **S2 → F1** done.

## What I did
1. **Text and hidden states** (`sim/2026-12-07_run10_lm_head/prep_data.py`, `capture.py`). Same WikiText-2 copy as Run 7, plus 32 new eval windows (24–55): 40 wiki windows and 12 code windows (numpy source). Every position's head input h (final RMSNorm output) was captured with the 28 layers run as FP, as uniform nested **N3.0** (thesis point) and as dense INT4 **D4**, using the Run-7 datapath (`run7lib.py`).
2. **Head variants** (`headlib.py`, `head.py`; 23 min on 2 CPUs). Each variant applies the BitSieve rules to the tied head: INT8 per-token x, G = 128, RTN INT4 sign-magnitude + residual nibble, hardware scan.
    - FP, A8 (INT8 x, FP weights), I8n (nested INT8 = the A3.1 head), I4 (dense INT4);
    - Hot16/64/128: I4 + a **static** keep-list of 8-b columns, chosen on calibration windows 8–23;
    - Dyn6.25/12.5/25: I4 + the **per-token** top 6.25–25 % columns at 8 b (hardware scan);
    - the layer menu on the head: N3.0–N5.0, S2.0–S3.5;
    - **two-pass** 2P:<screen>+K for screens {I4, S3.0, S2.5, S2.0, N3.0} and K ∈ {8, 32, 128, 512}.
    - Metrics against the FP model: KL, top-1 agreement, PPL, and for two-pass heads the recall of the FP argmax in the screen's top-K. 2 240 wiki + 672 code positions (every second position, 16–126).
3. **Time** (`head_cycle.py`): the Run-9 cycle-level KV260 model (`model/cycle/bitsieve_cycle.py`, nominal and pessimistic DRAM) on real per-token head plans (8 positions, N3.0 layers). Pass 2 is an estimate: HP latency + K × 1 034 B at 84.5 % of 19.2 GB/s + K × 8 VU cycles at 128 MAC/cycle.
4. **Charts and tables:** `charts.py`, `tables.py` → `tables.md`.
5. **Diagrams:** R10.1 two-pass head (format F5, `tools/runs/r10_fig1.py`); S2 v2 storyboard (format F1, `tools/solid_v2/s2_storyboard_f1.py`).

## Results
Labels: quality **[meas]** on real weights and real hidden states (simulated datapath); time **[sim]** (cycle model, engine only, VU time between matrices not modelled); pass 2 **[est]**.

### Head input statistics (calibration windows, FP layers)
- max |h| / rms(h): median 14.6, 99th percentile 22.0; kurtosis median 63.
- The largest channels are 7, 27, 3, 5, 370; channel 7's mean |h| is 32× the median channel's. The top 16 channels carry 53 % of Σh².
- Even so, INT8 per-token x alone costs only KL 0.004 (A8), unlike GPT-2 (Day 1). Qwen3's head is not activation-limited.

![](../../sim/2026-12-07_run10_lm_head/R10_5_hstats.png)

### Head only (FP layers): quality against head time

| Head | MB/token | head ms (nom / pess) | KL wiki | KL code | top-1 wiki |
|---|---|---|---|---|---|
| I8n (A3.1 INT8 head) | 157.5 | 9.85 / 9.85 | 0.0043 | 0.0026 | 0.959 |
| I4 | 79.3 | 4.96 / 4.96 | 0.0474 | 0.0295 | 0.860 |
| Hot64 (static) | 84.2 | 5.27 / 5.46 | 0.0177 | 0.0116 | 0.917 |
| Dyn6.25 (per token) | 84.2 | 5.27 / 5.49 | 0.0158 | 0.0096 | 0.924 |
| Dyn12.5 | 89.1 | 5.58 / 6.00 | 0.0125 | 0.0077 | 0.932 |
| N3.0 | 59.8 | 3.83 / 4.73 | 0.0349 | 0.0222 | 0.876 |
| N5.0 | 98.9 | 6.24 / 7.14 | 0.0080 | 0.0050 | 0.945 |
| S2.5 | 50.0 | 3.23 / 4.10 | 0.0876 | 0.0571 | 0.805 |
| 2P:I4+128 | 79.5 | 4.98 | 0.0114 | 0.0066 | 0.959 |
| **2P:N3.0+128** | 59.9 | **3.84** / 4.75 | **0.0087** | **0.0048** | **0.959** |
| 2P:N3.0+512 | 60.3 | 3.88 | 0.0065 | 0.0036 | 0.959 |
| 2P:S2.0+512 | 40.8 | 2.68 | 0.0161 | 0.0081 | 0.959 |

- Every two-pass head with K ≥ 32 has the INT8 head's top-1 (0.959 wiki / 0.975 code), and its screen top-32 always holds the FP argmax. At K = 8 the S2.5 and S2.0 screens miss the FP argmax in 0.2 % / 0.8 % of wiki positions.
- The remaining KL comes from the tail: rows outside the top-K keep their screen logits. Raising K from 128 to 512 halves the gap to the INT8 head at +0.04 ms.
- A N3.0 screen beats an INT4 screen at fewer bytes (0.0087 vs 0.0114 at K = 128, 3.84 vs 4.98 ms): BitSieve's per-token tiering also pays on the head.

![](../../sim/2026-12-07_run10_lm_head/R10_2_head_pareto.png)

![](../../sim/2026-12-07_run10_lm_head/R10_3_two_pass.png)

### End to end (layers + head, KL to the FP model) and tok/s on the KV260

| Layers + head | KL wiki | KL code | PPL wiki | tok/s nominal [sim] |
|---|---|---|---|---|
| FP model | 0 | 0 | 42.26 | – |
| Dense INT4 + INT8 head | 0.486 | 0.296 | 64.05 | 40.9 |
| Dense INT4 + INT4 head | 0.517 | 0.321 | 67.01 | 51.1 |
| Dense INT4 + two-pass head (I4 + 128) | 0.496 | 0.301 | 64.99 | 51.1 |
| N3.0 + INT8 head (A3.1) | 0.236 | 0.147 | 49.62 | 46.6 |
| N3.0 + INT4 head | 0.272 | 0.174 | 52.26 | 60.4 |
| **N3.0 + two-pass head (N3.0 + 128)** | **0.241** | **0.149** | **49.85** | **64.8** |
| N3.0 + two-pass head (N3.0 + 512) | 0.239 | 0.148 | 49.71 | 64.6 |
| N3.0 + two-pass head (S2.0 + 512) | 0.249 | 0.152 | 50.36 | 70.1 |

- The fair dense baseline also gets the two-pass head (row 4): BitSieve's gain over it is 1.27× at half the KL.
- Pessimistic DRAM: N3.0 + two-pass 53.5 tok/s, dense INT4 + INT8 head 40.8, dense INT4 + INT4 head 50.9.
- Adding the A3 §3.1 attention estimate (1.8 ms) gives 58.0 tok/s for N3.0 + two-pass head.

![](../../sim/2026-12-07_run10_lm_head/R10_4_end_to_end.png)

### Caveats
- **Small text set:** 2 912 scored positions on one wiki copy and one code file. The FP-layer recall of 100 % is an observation on this set, not a guarantee; K is a descriptor field so it can be raised.
- **Greedy vs sampling:** KL covers the full distribution, but sampling with temperature / top-p over merged logits was not tested (backlog).
- **Pass 2 is an estimate** (≈ 13 µs at K = 128), not cycle-modelled; it is < 0.1 % of the token, so the error cannot change the ranking.
- **Head plans** for the time come from 8 positions (wiki windows 0–1, N3.0 layers); the head bytes are deterministic per budget, so the spread is small.
- **Storage:** the row-major copy adds ≈ 157 MB (KV260: fine; A7-Lite: does not fit).

## Design changes (A3 edited: version line, §4, §5, §6.6, §7.1, §7.4, §9, §11, §12; project and repo `docs/`)
1. **LM head = two passes** [spec]. Pass 1: the BitSieve engine runs the head as an M1 matrix at the N3.0 budget (N_hi/N_any from the scan, 149 tiles). Pass 2: the VU recomputes the top-K rows (default K = 128) at INT8 and merges.
2. **§6.6 top-K tracker:** with topk_en set, reduce output goes to a K-entry tracker (threshold pre-filter + BRAM min-heap; ≈ 900 insertions per token) instead of DRAM; it writes K (row id, logit) pairs to the scratchpad.
3. **§5:** row-major INT8 head copy, 1 034 B per row (q = 16t + r, s8 × 8, FP16 super-scale), ≈ 157 MB, read through HPC0.
4. **§7.1:** w0 gets topk_en[25] and log2K[29:26]. **§7.4:** firmware step 7 updated.
5. **§9:** Run-10 table. **§11:** item 4 done.
6. **Rejected:** a static outlier keep-list (loses to the per-token choice at equal bytes); the INT4 head alone (+15 % end-to-end KL with N3.0 layers).

## New in this run
- **Loretz & Hochreiter, "Accelerating LLM Inference via Vector Index Based Output Embeddings", ICML 2026 (arXiv 2608.27460).** Replaces the LM-head GEMV with an HNSW maximum-inner-product search over the output-embedding rows. Models include Qwen3-0.6B; recall@2 99.0–99.5 %; up to 82 % faster end-to-end decode at batch 1 on a CPU; float32 only (quantisation left as future work). Why it matters: it is the closest recent work to our two-pass head and confirms that only the top candidates need exact logits. Graph search means irregular row reads, which a streaming DRAM engine handles badly; our screen is a regular byte-budgeted pass instead. https://arxiv.org/abs/2608.27460
- **Shim, Lee, Choi, Boo, Sung, "SVD-Softmax: Fast Softmax Approximation on Large Vocabulary Neural Networks", NeurIPS 2017.** Previews all logits with a few singular directions, then computes the top candidates in full: ≈ 20 % of the operations for an 800 K vocabulary. Why it matters: the classic "screen then refine" softmax; it is the prior art for our two-pass idea, which differs by using BitSieve's per-token bit-plane budget as the screen. https://proceedings.neurips.cc/paper/2017/hash/4e2a6330465c8ffcaa696a5a16639176-Abstract.html
- **Chen, Si, Kumar, Li, Hsieh, "Learning to Screen for Fast Softmax Inference on Large Vocabulary Neural Networks", ICLR 2019 (L2S).** Learns a context clustering that screens a small candidate set per context before the exact softmax. Why it matters: a learned screen is the alternative to our weight-precision screen; it needs training and can miss tokens, which ours does not by construction (every row gets a screen logit). https://arxiv.org/abs/1810.12406
- **Zhao et al., "FR-Spec: Accelerating Large-Vocabulary Language Models via Frequency-Ranked Speculative Sampling" (arXiv 2502.14856, ACL 2025).** Restricts the draft model's LM head to a frequency-ranked token subset, −75 % LM-head compute, 1.12× over EAGLE-2. Why it matters: shows the LM head is a recognised bottleneck for large vocabularies (Llama-3 128 K; Qwen3 has 152 K). https://arxiv.org/abs/2502.14856
- **Plaksin et al., "SlimSpec: Low-Rank Draft LM-Head for Accelerated Speculative Decoding" (arXiv 2605.10453).** A low-rank drafter head keeps the full vocabulary with a 4–5× faster head. Why it matters: a low-rank screen is a candidate replacement for our N3.0 screen (backlog). https://arxiv.org/abs/2605.10453
- **NVIDIA TensorRT-Edge-LLM, vocabulary reduction** (documentation): a task-specific token subset for the LM head on edge devices, including packed INT4 heads; ≈ 1.04× on Qwen3-8B drafting. Why it matters: an industry baseline that drops tokens; our head never makes a token unreachable. https://nvidia.github.io/TensorRT-Edge-LLM/latest/user_guide/features/reduce-vocab.html

<!-- FIGURES -->

## What I need from Khalid
- **Confirm the two-pass LM head before RTL** (A3 §6.6, §5, §7.1): a top-K tracker on the reduce output, a ≈ 157 MB row-major INT8 head copy in DDR4, and VU pass 2 (K = 128 default). It raises the simulated speed at 3 b/w from 46.6 to 64.8 tok/s at +2 % KL.
- **For Dr Arnidza:** the per-token result at the thesis point is now 64.8 vs 40.9 tok/s (dense INT4 + INT8 head) or 51.1 (dense INT4 + INT4 head), at half the KL [sim + meas].
- **Still open:** the Run-8 and Run-9 spec confirmations, the simulator (xsim / VCS / Questa), the Vivado version, the SD card, and the full WikiText-2 test split.

## Next steps
- The four pre-RTL items are now done (Qwen3 validation, golden vectors, cycle model, LM head). **Next main item: the top BACKLOG item, VU / inter-matrix time** in the cycle model (full tok/s), then the two-pass head follow-ups (top-K tracker in the golden model; sampling check).
- **Solid redraw next:** S4 tiering → F5 + F3-style histogram.

## Sources
- Loretz & Hochreiter, ICML 2026: https://arxiv.org/abs/2608.27460
- Shim et al., SVD-Softmax, NeurIPS 2017: https://proceedings.neurips.cc/paper/2017/hash/4e2a6330465c8ffcaa696a5a16639176-Abstract.html
- Chen et al., L2S, ICLR 2019: https://arxiv.org/abs/1810.12406
- Zhao et al., FR-Spec: https://arxiv.org/abs/2502.14856
- Plaksin et al., SlimSpec: https://arxiv.org/abs/2605.10453
- NVIDIA TensorRT-Edge-LLM vocabulary reduction: https://nvidia.github.io/TensorRT-Edge-LLM/latest/user_guide/features/reduce-vocab.html
- Li et al., KV260 dense W4 decoder (84.5 % bandwidth; nominal DRAM): https://arxiv.org/abs/2502.10659
- In this repo: Run 7 datapath (`sim/2026-12-06_run7_qwen3_perlayer/`), Run 9 cycle model (`sim/2026-12-07_run9_cycle_model/`, `model/cycle/bitsieve_cycle.py`).
