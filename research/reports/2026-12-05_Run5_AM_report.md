# BitSieve Run 5 · 2026-12-05 · AM (second AM slot) · Held-out check and footprint-capped allocation

## Summary
- **The Run-4 allocator holds up out of sample.** Plans fitted on 12 sequences and tested on the other 12 (both ways round) still beat the best uniform format at equal fetched bytes: −27 % KL at 2.0 b/w, −23 % at 2.5, −15 % at 3.0 and −9 % at 3.5 (in-sample: −27/−24/−15/−9 %). The two halves pick the same option for 100 % of the 48 matrices at 2.0 and 3.0 b. (Measured KL, real GPT-2 124M weights, simulated datapath.)
- **Caveat:** both halves are GPT-2-sampled text, so this rules out overfitting to particular sequences, not a change of domain. WikiText-2 is still needed.
- **Footprint is the real limit on the A7-Lite.** The 3.0 b plan that matches dense INT4 stores 6.9 b/w → ≈ 600 MB for Qwen3-0.6B (with the INT8 LM head and KV cache of A3 §5): does not fit 512 MB (estimate).
  - With a storage cap in the allocator, a **5 b/w cap** (≈ 494 MB, fits but tight; estimate) gives KL 0.129 at 3.0 b and 0.103 at 3.25 b. Dense-INT4 quality (0.115) at ≈ 3.1 b, **≈ 22 % fewer bytes** (interpolated).
- **At the plain INT4 footprint (4 b/w), BitSieve barely beats dense INT4 on GPT-2** (≈ 3.8–4.0 b/w for INT4 quality). The gain comes from storing N1 for a few matrices; under a cap, N1 goes to **qkv first**.
- **GRINQH read in full** (NeurIPS 2026 poster). Static per-layer thresholds → bytes per token vary; every matrix stored at b_max; precision mix "not optimized". All three are where BitSieve differs.

## What I did
1. Rebuilt the environment; GPT-2 set-up reproduces Run 4 (dense INT4 0.1149, {4,skip} 2.0 b 1.2757, qkv {4,skip} 1.5 b 0.2231).
2. **Two-fold split:** H0 = sequences 0–11, H1 = 12–23 of the 24 × 128 FP-sampled evaluation set.
3. **Phase A (52 runs):** type × option menu (Run-4 menu + nested 3.0 b). **Phase B (48 runs):** per-matrix probes. **Phase J (≈ 50 joint runs):** per-type and per-layer plans fitted on H0, H1 and all, at B ∈ {2.0, 2.5, 3.0, 3.5}, tested on the other half; eight uniform baselines; footprint-capped plans (B = 3.0 with caps 4.0–6.0 b/w; B = 3.25/3.5/3.75 with caps 4.0/5.0).
4. **Allocator extension:** 2-D exact knapsack (fetched bits ≤ B·N **and** stored bits ≤ cap·N). Nested stores 8 b/w; {4,skip} and INT4 store 4 b/w.

## Results (measured KL, GPT-2 124M real weights, simulated datapath)

### Table R5.1: held-out vs in-sample at equal fetched bytes
| B (b/w) | best uniform (KL / top-1) | per-type, held-out | per-layer × type, held-out (in-sample) | gain held-out (in-sample) | stored b/w |
|---|---|---|---|---|---|
| 2.0 | 1.276 / 42.3 % | 1.026 (−19.6 %) | **0.936** (0.936) / 48.0 % | **−26.6 %** (−26.6 %) | 4.0 |
| 2.5 | 0.418 / 62.8 % | 0.308 (−26.1 %) | **0.321** (0.318) / 67.2 % | **−23.3 %** (−23.9 %) | 4.3 |
| 3.0 | 0.132 / 77.6 % | 0.125 (−4.7 %) | **0.111** (0.111) / 77.9 % | **−15.4 %** (−15.4 %) | 6.9 |
| 3.5 | 0.062 / 83.4 % | 0.061 (−2.4 %) | **0.057** (0.057) / 85.0 % | **−9.2 %** (−9.3 %) | 8.0 |

Rankings are stable across halves: Spearman ρ = 0.994 (48 probes) and 0.998 (52 menu entries).

### Table R5.2: footprint cap at B = 3.0 b/w fetched (per-layer plans, held-out)
| stored cap (b/w) | 4.0 | 4.5 | 5.0 | 5.5 | 6.0 | none (6.9) |
|---|---|---|---|---|---|---|
| held-out KL | 0.165 | 0.141 | 0.129 | 0.120 | 0.121 | 0.111 |
| top-1 | 75.1 % | 76.4 % | 77.4 % | 77.8 % | 78.0 % | 77.9 % |
| nested matrices (of 48) | 0 | 6 | 14 | 17.5 | 23.5 | 35 |

References: uniform {4,skip} 3.0 b = 0.186; uniform nested 3.0 b = 0.132 (stores 8 b/w); dense INT4 at 4.0 b = 0.115.

### Table R5.3: reaching dense-INT4 quality (KL 0.115) under a storage cap
| stored cap | KL at fetched B (held-out) | B for INT4 quality | bytes saved vs INT4 |
|---|---|---|---|
| 4.0 b/w (= INT4) | 3.0: 0.165 · 3.25: 0.136 · 3.5: 0.123 · 3.75: 0.118 | ≈ 3.8–4.0 b | **≤ 5 %** |
| 5.0 b/w | 3.0: 0.129 · 3.25: 0.103 · 3.5: 0.088 | ≈ 3.13 b (log-interpolated) | **≈ 22 %** |
| none (≤ 8) | 3.0: 0.111 · 3.5: 0.057 | ≤ 3.0 b | **≥ 25 %** |

### Qwen3-0.6B memory estimate (A7-Lite, 512 MB)
Base = M0 layers + INT8 tied LM head + 1k-token INT8 KV ≈ 439 MB (A3 §5); each extra stored b/w on the 440 M layer weights adds ≈ 55 MB: 4.5 b/w → ≈ 467 MB; 5 b/w → ≈ 494 MB (tight); uncapped 6.9 b/w → ≈ 600 MB (does not fit). With an INT4 LM head (base ≈ 373 MB), 5 b/w → ≈ 428 MB. (Estimate; assumes Qwen3 gets GPT-2's nested fraction.)

## Design changes (A3 spec edited)
1. **Allocator gets a storage constraint** (2-D exact knapsack). Board default: cap = 5 b/w on the A7-Lite if the image still fits with firmware buffers, else 4.5 b/w. No cap on the KV260. No hardware change.
2. **Revised A7-Lite claim:** ≈ 22 % byte saving at dense-INT4 quality (5 b/w cap), ≤ 5 % at a pure INT4 footprint. Skip-only is not enough; the residual-nested mode is essential.
3. **Under a cap, N1 goes to qkv first**, then o and early/middle fc; down stays {4,skip}.
4. **Calibration set:** ≥ 12 sequences plus a held-out check in the converter.

## New in this run
- **GRINQH, full read:** https://arxiv.org/abs/2606.23419 · https://neurips.cc/virtual/2026/poster/154466. Levels {0,2,4,6,8} b, static percentile thresholds, skip ≤ 30 %, MSB-first planes, b_max storage, φ midpoint + zero-point rebuild; 1.28× over MARLIN-4b on an RTX 4090; effective bits drift 2.01–2.22 b for a 2 b target; precision mix "not optimized".
- **GAMMA** (global bit allocation): https://arxiv.org/abs/2605.18475. Allocations stable across calibration sets (cosine 0.991).
- **SignRoundV2** (Intel): https://arxiv.org/abs/2512.04746. DeltaLoss sensitivity + DP bit allocation; precedent for our allocator.
- **AutoEMatic**: https://arxiv.org/abs/2611.10165. Runtime per-layer precision from token entropy; refinement offsets stored separately.
- **MCBP** (MICRO 2025): https://arxiv.org/abs/2509.10372. Weight bit-slice sparsity; could compress N1 planes.
- **BPDQ**: https://arxiv.org/abs/2602.04163. Bit-plane decomposition with variable grid; possible better N0/N1 format.

## Figures in this run
R5.1 data-movement storyboard GRINQH vs BitSieve; R5.2 matrix-grid of footprint-capped plans + DDR3 memory map; R5.3–R5.6 charts (held-out bars, Pareto under caps, stability scatter, KL vs cap).
