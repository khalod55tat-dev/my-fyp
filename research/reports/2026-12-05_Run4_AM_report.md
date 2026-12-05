# BitSieve Run 4 · 2026-12-05 · AM · Per-matrix byte budgets on GPT-2

## Summary
- **Per-matrix budgets help most when bytes are tight.** At B = 2.0 b/weight, giving each matrix its own budget cuts KL by 27 % against the best uniform format (1.276 → 0.936; top-1 42.3 → 48.0 %). At 2.5 b the cut is 26 %, at 3.0 b 15 %, at 3.5 b 7 %, and at 4.0 b nothing: the allocator picks the uniform nested format. (Measured, real GPT-2 124M weights, simulated datapath.)
- **Dense-INT4 quality now costs 3.0 b, not 4.0 b.** The per-layer allocation at 3.0 b gives KL 0.112, the same as dense INT4 at 4.0 b (KL 0.115): 25 % fewer weight bytes at equal quality (measured; replaces Day 2's interpolated ≈ 3.1 b). Run 5 later showed this needs ≈ 6.9 b/w of storage.
- **The matrix types want different things.** `o` is cheap to squeeze. `down` is the most sensitive below 3 b and prefers *coverage* ({4,skip}) over *precision* (nested). The attention matrices prefer precision: at 3.0 b, nested is 2× better than {4,skip} for qkv and o. The first and last blocks are the most sensitive.
- **Major prior art found: GRINQH** (NeurIPS 2026) already picks a per-input-channel, per-token precision from |x| over nested bit-planes, on a GPU. C1 is reworded: an exact byte budget, residual nesting, per-matrix budgets and a near-memory engine stay ours.
- **Hardware cost of this change is small:** the tier-set mode and two fractions per matrix go in the descriptor. The datapath is unchanged.

## What I did
1. Rebuilt the GPT-2 environment (dense INT4 0.1149, uniform {4,skip} B = 2 1.2757, nested B = 4 0.0367 and nested B = 3 r = 0.05 0.1316 all reproduce Day 2).
2. **Phase A, type menu (48 runs):** for each matrix type (qkv, o, fc, down), 12 options with all other matrices in FP.
3. **Phase B, per-layer probe (48 runs):** one matrix at a time at {4,skip} B = 2.
4. **Phase C, allocation:** an exact multiple-choice knapsack (DP) on an additive KL model under one total byte budget: (i) per type; (ii) per layer × type with a proxy KL_t(o) × s(l,t)/Σ_l s(l,t). Every plan measured in a joint run at B ∈ {2.0, 2.5, 3.0, 3.5, 4.0}; 26 joint runs; ≈ 105 minutes.

## Results
All numbers: **measured** KL(P_FP ‖ P_cfg), real GPT-2 124M weights, simulated BitSieve datapath. Scales not counted.

### Table R4.1: isolated sensitivity per type (one type quantised, the rest FP)
| option | bits | qkv | o | fc | down |
|---|---|---|---|---|---|
| {4,skip} | 1.5 | 0.2231 | 0.0410 | 0.7058 | 1.0668 |
| {4,skip} | 2.0 | 0.0905 | 0.0211 | 0.2047 | 0.4367 |
| {4,skip} | 2.5 | 0.0577 | 0.0130 | 0.0873 | 0.1511 |
| {4,skip} | 3.0 | 0.0426 | 0.0096 | 0.0498 | **0.0523** |
| nested r = .05 | 3.0 | **0.0205** | **0.0049** | **0.0354** | 0.0552 |
| {4,skip} | 3.5 | 0.0368 | 0.0087 | 0.0397 | 0.0263 |
| nested r = .1 | 3.5 | 0.0127 | 0.0028 | 0.0203 | 0.0227 |
| INT4 | 4.0 | 0.0365 | 0.0085 | 0.0381 | 0.0232 |
| nested r = .15 | 4.0 | 0.0088 | 0.0018 | 0.0132 | 0.0113 |
| nested r = .3 | 5.0 | 0.0047 | 0.0007 | 0.0061 | 0.0058 |
| nested r = .5 | 6.0 | 0.0031 | 0.0003 | 0.0027 | 0.0030 |
| INT8 | 8.0 | 0.0024 | 0.0002 | 0.0013 | 0.0017 |

### Table R4.2: joint runs at equal bytes
| B (b/w) | best uniform | KL | per type | KL | per layer × type | KL | gain |
|---|---|---|---|---|---|---|---|
| 2.0 | {4,skip} | 1.2757 | qkv 1.5 · o 1.5 · fc 2.0 · down 2.5 | 1.0259 | 48-entry plan | **0.9362** | −27 % |
| 2.5 | {4,skip} | 0.4177 | qkv 2.0 · o 2.0 · fc 2.5 · down 3.0 | 0.3085 | 48-entry plan | **0.3071** | −26 % |
| 3.0 | nested r = .05 | 0.1316 | qkv N3 · o N3 · fc N3 · down S3 | 0.1255 | 48-entry plan | **0.1115** | −15 % |
| 3.5 | nested r = .1 | 0.0624 | qkv N3 · o N3 · fc N3.5 · down N4 | 0.0608 | 48-entry plan | **0.0578** | −7 % |
| 4.0 | nested r = .15 | 0.0367 | = uniform | 0.0367 | 48-entry plan | 0.0369 | 0 % |

Top-1 at B = 2.0: 42.3 % (uniform) → 45.9 % (per type) → 48.0 % (per layer × type). Dense INT4 at 4.0 b: KL 0.1149, top-1 78.4 %.

### Additivity of the cost model
The sum of isolated KLs under-predicts the joint KL at low B (0.60 predicted vs 0.94 measured at 2.0 b). At B ≥ 3 the error is 5–15 %. The cheap additive model is good enough to *rank*, not to *predict*.

### Storage footprint
Nested matrices store N1 (8 b/w); {4,skip} matrices do not (4 b/w). Per-layer plan at 3.0 b: 74 % of weights nested, 6.9 b/w footprint; at 2.5 b: 4.3 b/w; at 2.0 b: 4.0 b/w.

### Caveats
GPT-2 (GELU, LayerNorm) on FP-sampled text; in-sample (Run 5 did the held-out check); LM head FP; scales not counted; per-layer proxy probed at a single option; sibling matrices sharing an input must share one budget.

## Design changes
1. **Per-matrix budget descriptor:** {tier-set mode (2 b), N_hi/d, N_any/d (8 b each)}, written offline by the allocator and loaded by `bs.cfg`. Granularity = input group. Datapath unchanged.
2. **The tier-set mode is per matrix, not global.** N1 regions exist only for nested matrices.
3. **Allocator flow** (offline, part of the model converter): probe → exact DP → joint validation.
4. **C1 novelty wording (after GRINQH):** (a) budget-exact per-token tier choice in near-memory hardware; (b) residual-nested {8,4,skip} without midpoint bias; (c) per-matrix byte budgets compiled into descriptors; (d) byte-proportional DRAM speed-up on a bit-plane layout. GRINQH is a required measured baseline.

## New in this run
- **GRINQH** (Oberländer, Finkbeiner, Schoefmann, Neftci; NeurIPS 2026): https://arxiv.org/abs/2606.23419 · plugin https://github.com/otcathatsya/vllm-grinqh-plugin. Closest prior art: per-channel per-token precision from |x|, MSB-first 2-bit planes, selective fetch on a GPU; threshold-based (variable bytes), 1.28× over 4-bit MARLIN at ≈ 2 b.
- **TopK-Guided** (Agarwalla, Lin; NeurIPS 2026): https://neurips.cc/virtual/2026/156971. Per-block sparsity budgets plus a bounded per-token budget.
- **WiSparse** (arXiv 2602.14452): https://arxiv.org/abs/2602.14452. Per-block sparsity search under a global budget.
- **ScaleBITS** (arXiv 2602.17698): https://arxiv.org/abs/2602.17698. Hardware-aligned bit allocation, accept-if-loss-drops check.
- **IMPQ** (arXiv 2509.15455): https://arxiv.org/abs/2509.15455. Inter-layer interaction below 4 bits; explains our additivity error.
- **TeLLMe v2** (arXiv 2510.15926): https://arxiv.org/abs/2510.15926. KV260 ternary decode baseline (25 tok/s).
