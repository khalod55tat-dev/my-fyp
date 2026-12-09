# BitSieve Run 13 · 2026-12-09 · AM — Sampling after the two-pass LM head, and an A7-Lite head without the row copy

## Summary

- **The hardware can only sample from the K refined logits.** With `topk_en` the other 151 936 − K screen logits are never stored. For greedy decoding, Qwen3's own sampling defaults (T 0.6, top-k 20, top-p 0.95) and min-p 0.1, this is exact: the total-variation distance (TV) to the FP-head sampler is 0.031, the same as a full INT8 head [meas, real Qwen3-0.6B, 768 positions].
- **It is not exact for temperature-only or top-p 0.95 sampling at T = 1.** The FP probability mass outside the top-128 is 9.8 % on average (median 4.5 %, p99 53 %), and TV rises from 0.028 (INT8 head) to 0.105 [meas].
- **New: a Gumbel mode for the top-K tracker.** Add per-row Gumbel noise to y_int before the tracker, then the VU takes argmax(z/T + g) over the K refined rows. In hardware integers with the golden tracker it gave the same token as the full INT8 head in **4 096 of 4 096 draws** (K = 32 and 128, T = 1.0 and 0.7). The tracker load does not grow [meas / sim].
- **A7-Lite head without the 157 MB row copy (block refine):** pass 2 re-reads the 64-row beat blocks of the top-K rows from the column planes themselves, with no extra storage. This costs ≈ 5.0 ms per token at K = 128 [est] after a 38.8-ms N3.0 screen [sim]. Qwen3 on the A7-Lite goes from 4.7 to **6.5 tok/s** (INT4 head: 6.2) at INT8-head sampling quality. The KV260 keeps the row copy, because block refine would drop it from 64.8 to 59.2 tok/s.
- A3 is updated (§5, §6.6, §7.1, §7.4, §11, §12). Solid S8 (programming model) is redrawn in F6.

## What I did
Main item: the **two-pass head follow-ups (a) sampling and (c) A7-Lite head**. The four pre-RTL items are done, and this was the next item named in Run 12. Code is in `sim/2026-12-09_run13_head_sampling/`:

- `capture.py`: the LM-head input h on the Run-12 text (WikiText-2 windows 24–31 + numpy code windows 4–7, every second position = 768 positions), with FP layers and with uniform N3.0 layers.
- `sampling.py`: the head exactly as specified. Pass 1 is the N3.0 screen from the golden front-end, using uniform-S planes and the y_int tracker rule. Pass 2 is INT8 from the row-major copy.
  - Variants: FP head; full INT8 head (I8); merged (screen tail + refined top-K, software only); **truncated = what the hardware has (T-K)**; A7 block refine (A7T-K); screen only.
  - Seven samplers in Hugging Face order (temperature → top-k → top-p → min-p).
  - E1: exact TV per position, plus the FP tail mass outside the hardware top-K.
  - E2: Gumbel-max sampling with common random numbers, 24 576 draws per temperature.
- `gumbel_check.py`: Gumbel noise in the y_int domain (16-bit uniform, −ln(−ln u), scaled by T/c and rounded). It runs the golden `topk_tracker` (FIFO 8, 8-cycle inserts, Run-12 tile timing) for 64 positions × 16 draws × 2 temperatures, and compares the sampled token with the full-INT8-head sample.
- `a7_head.py`: distinct 64-row blocks and 1024-row tiles hit by the real top-K rows. Head times on both boards come from the Run-9 cycle model (real head plans); the block-read times are estimated (DDR3-800 ×16, one BL8 per 16-B read: 10 / 13.75 / 40 ns per read for the optimistic / nominal / pessimistic cases).
- `analyse.py`: tables and charts. `tools/runs/r13_fig1.py` draws Figure R13.1, and `tools/solid_v2/s8_progmodel_f6.py` draws S8 v2.

Decisions I took (unattended):

- I measured exact distribution distances rather than "a few hundred sampled continuations". Exact TV per position has no sampling noise, and the numpy model has no KV cache, so long continuations would be slow.
- Follow-up (d), a lower screen budget for the head, is left for later.

## Results

### 1. What the sampler sees [meas, FP layers, 768 positions; TV to the FP-head sampler]
| sampler | full INT8 head | HW top-32 | **HW top-128** | HW top-512 | merged 128 (SW only) | A7 block refine 128 |
|---|---|---|---|---|---|---|
| greedy | 0.034 | 0.034 | 0.034 | 0.034 | 0.034 | 0.033 |
| Qwen3 think: T0.6 k20 p0.95 | 0.031 | 0.031 | **0.031** | 0.031 | 0.031 | 0.031 |
| Qwen3 no-think: T0.7 k20 p0.8 | 0.033 | 0.033 | **0.033** | 0.033 | 0.033 | 0.032 |
| T0.7 p0.9 | 0.031 | 0.050 | 0.037 | 0.032 | 0.031 | 0.037 |
| T1 p0.95 | 0.028 | 0.163 | **0.104** | 0.065 | 0.034 | 0.104 |
| T1 min-p 0.1 | 0.031 | 0.032 | 0.031 | 0.031 | 0.031 | 0.031 |
| T1 full vocabulary | 0.028 | 0.166 | **0.106** | 0.066 | 0.034 | 0.106 |

- With N3.0 layers the picture is the same (head-only TV: Qwen3 default 0.031 for all; T1 full 0.119 truncated vs 0.027 INT8).
- Against the whole FP model (FP layers + FP head), the N3.0 layers dominate for Qwen3's defaults (TV 0.209 with either head; FP head 0.206). For T1 full sampling, truncation still adds visibly: 0.238 vs 0.193.
- FP mass outside the top-K at T = 1 (mean / median / p99): K = 32 16.2 / 9.1 / 70 %; K = 128 9.8 / 4.5 / 53 %; K = 512 5.3 / 2.2 / 35 %. At T = 0.6 the K = 128 tail is 0.46 % on average.
- The FP top-p 0.95 nucleus (T = 1) fits inside the top-128 at only 49 % of positions (median nucleus size 100 tokens).

![](../../sim/2026-12-09_run13_head_sampling/R13_2_sampler_tv.png)

### 2. Gumbel mode [meas]

- P(sampled token ≠ FP-head sample), common random numbers, T = 1.0: INT8 head 0.0351; truncated K = 128 0.113 (K = 32 0.170); **Gumbel tracker K = 128 0.0351, K = 32 0.0351**; merged (SW) 0.045.
- T = 0.7: INT8 head 0.0368; truncated 0.046; Gumbel 0.0368.
- In hardware integers (`gumbel_check.py`), the token equalled the full-INT8-head Gumbel sample in **4 096 / 4 096 draws**. The tracker output equalled the reference sort in 32 / 32 timed runs.
- Tracker load [sim], max inserts per token / max stall cycles:
  - plain K = 128: 542 / 2 994;
  - Gumbel K = 128: 656 / 3 101;
  - Gumbel K = 32: 180 / 902.
  - All stalls are hidden inside a tile period, as in Run 12.
- The noise is at most 7.6 M (≈ 2^23) in y LSBs, so a saturating add into the 36-b key is enough.

Why it works: the Gumbel-max trick turns sampling into an argmax. The sampled token almost always has a high perturbed *screen* value, so it survives into the top-K, and the INT8 refinement then picks the same winner as a full INT8 head would. This is the FlashSampling idea (Gumbel noise fused into the LM-head matmul) moved in front of BitSieve's screen-and-refine head.

![](../../sim/2026-12-09_run13_head_sampling/R13_3_tail_gumbel.png)

### 3. Head without a row copy (block refine) [meas block counts, sim pass 1, est pass 2]
| | K = 32 | K = 128 |
|---|---|---|
| distinct 64-row blocks per token, mean / max (N3.0 layers) | 24.7 / 32 | 89.6 / 121 |
| distinct 1024-row tiles, mean | 11.8 | 34.1 |
| bytes read | 1.6 MB | 5.9 MB |
| A7-Lite pass 2, ms (opt / nom / pess) [est] | 1.0 / 1.4 / 3.4 | 3.7 / 5.0 / 11.3 |
| KV260 block refine vs row copy, ms [est] | 0.40 vs 0.003 | 1.46 vs 0.013 |

- 89 % of the top-128 rows have token id < 32 768 (Run 12 saw the same clustering), so blocks are shared.
- Head times [sim]:
  - A7-Lite: INT8 102.2 ms, INT4 51.5 ms, N3.0 screen 38.8 ms;
  - KV260: 9.85 / 4.96 / 3.83 ms.
- tok/s for Qwen3-0.6B with N3.0 layers (engine only; Qwen3 on the A7-Lite is for comparison):
  - A7-Lite: INT8 head 4.7; INT4 head 6.2; **two-pass with block refine 6.5 (pessimistic 6.2; K = 32: 6.6)**;
  - KV260: two-pass with the row copy 64.8, with block refine 59.2.
- Caveat: the block-read time is an analytic estimate (no Ramulator run this time). The pessimistic bound treats every 16-B read as a row miss.

![](../../sim/2026-12-09_run13_head_sampling/R13_4_block_refine.png)

## Design changes (A3 edited in the project and in repo `docs/`)

- **§6.6 sampling rule:** the VU samples only the K refined logits. This is fine for greedy, top-k ≤ K and min-p (the Qwen3 defaults); temperature-only sampling uses the Gumbel mode.
- **§6.6 Gumbel mode (new):**
  - per-row noise n_i = round(g_i·T/c) is added to y_int before the tracker;
  - c = s_x·S/16 is set per token by the firmware;
  - 16-bit counter-based PRNG seeded by (seed, token, row), with a −ln(−ln u) LUT;
  - 4 noise units at the reduce rate;
  - the VU regenerates g for the K rows and takes argmax(z/T + g);
  - default K = 32 in this mode.
  - Top-p cannot be combined with Gumbel mode.
- **§6.6 / §5 block refine (A7-Lite):**
  - the VU turns the K row ids into 64-row block ids;
  - a block-refine descriptor reads beat b of every column's P0/P1/R0/R1 chunks;
  - the ordinary lanes compute the 64 rows at INT8;
  - no row-major copy. The KV260 keeps the row copy.
- **§7.1:** w0 gumbel_en[30] and blk_en[31]; in block-refine mode, w6 = the block-list offset. New CSRs hold the noise scale T/c and the seed.
- **§7.4 step 7, §11 item 4, §12** updated.
- Rejected:
  - block refine on the KV260 (−8.6 % tok/s);
  - keeping tail logits or adding a tail-mass estimator (the Gumbel mode makes them unnecessary).

## New in this run (papers)

- **FlashSampling** (Ruiz et al., 2026, arXiv 2603.15854): exact sampling fused into the LM-head matmul on GPUs. Each vocabulary tile adds Gumbel noise and keeps one maximiser, so logits never reach HBM (up to 19 % lower time per output token in vLLM).
  - Why it matters: it is the closest prior art for our Gumbel mode. Our difference is that the noise goes in front of a *cheap screen + exact refinement* (two-pass head), on near-memory FPGA hardware. https://arxiv.org/abs/2603.15854
- **Kool, van Hoof & Welling, "Stochastic Beams and Where to Find Them"** (ICML 2019, arXiv 1903.06059): the Gumbel-top-k trick (perturbed top-k = sampling without replacement).
  - Why it matters: it is the theory for keeping the top-K of perturbed keys in the tracker, and it extends the Gumbel mode to K samples without replacement if a later run needs them (e.g. speculative drafts). https://arxiv.org/abs/1903.06059
- **"The Truncation Blind Spot"** (Garcés Arias et al., LMU Munich, 2026, arXiv 2603.18482): top-k / nucleus truncation excludes 8–18 % of human-chosen tokens, and the excluded share tracks the truncated probability mass.
  - Why it matters: it is independent evidence that tail mass matters for sampling quality. Our measured tail (9.8 % outside the top-128 at T = 1) is the same order, which supports offering the Gumbel mode rather than hard truncation. https://arxiv.org/abs/2603.18482

## Figures
<!-- FIGURES -->

## What I need from Khalid

- **Confirm the Run-13 head changes before RTL starts** (A3 §6.6, §7.1):
  - the sampler works on the K refined logits only;
  - the Gumbel mode (noise added before the tracker; w0 gumbel_en; two CSRs);
  - block refine for the A7-Lite (w0 blk_en).
  - If the thesis demo only uses greedy or Qwen3's default sampling, the Gumbel mode can be left out of RTL v1 (it is optional hardware: 4 PRNG + LUT units).
- **Still open from earlier runs:**
  - which simulator (xsim / VCS / Questa);
  - the Run-11/12 confirmations (KV stream mode; uniform-S head rule);
  - the context length for the headline tok/s (suggestion: 512).

## Next steps

- Run 14 (PM): Verilator / GitHub-Actions CI job running the Run-8/12 testbenches on a short profile; start the bit-exact VU op formats for a token-level vector case.
- Golden-model functions and vectors for the Gumbel noise unit and the block-refine AGU (with the tracker vectors).
- Week-2 digest on Saturday 12 Dec (PM run).

## Sources

- FlashSampling: https://arxiv.org/abs/2603.15854
- Kool et al., Gumbel-top-k: https://arxiv.org/abs/1903.06059
- The Truncation Blind Spot: https://arxiv.org/abs/2603.18482
- Qwen3-0.6B generation defaults: `models/qwen3-0.6b/generation_config.json` (temperature 0.6, top_k 20, top_p 0.95)
- Earlier BitSieve runs: Run 9 (cycle model), Run 10 (two-pass head), Run 12 (tracker key and timing) in `research/reports/`
