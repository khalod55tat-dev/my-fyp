# BitSieve research backlog (snapshot 2026-12-05)

The twice-daily research runs take the top unchecked item, work on it, mark it done, and add new items.

## Validation (highest value first)
- [x] 2026-11-29 · Real-weight accuracy sweep on GPT-2 124M: budget-exact tiering vs dense INT4, binary skip, uniform 2-bit, random.
- [x] 2026-11-30 · Tier-set study on GPT-2: nested residual INT8 {8,4,skip} wins for B ≥ 3; {4,skip} below 2.5; {4,2,skip} never wins. MLP-down is the most sensitive type.
- [x] 2026-12-04 Run 3 · DRAM validation with Ramulator 2.1 (DDR3-800/1600 ×16, DDR4-2400 ×64; C ∈ {64, 256, 1024} B; Θ 0–4; two address maps): time = bytes on DDR3 ×16; 2–10 % efficiency loss on DDR4 ×64; Θ = 0 default; N1 in a separate region. *Open:* measure t_issue on the board (Week 6).
- [ ] **Modern LLM weights (Qwen3-0.6B now available).** Repeat the tier-set, nested-INT8, WINA and per-matrix allocation (with storage cap) studies on Qwen3-0.6B (SwiGLU + RMSNorm; input groups qkv, o, gate+up, down), with WikiText-2 perplexity and a domain-shift test. Rerun the DRAM traces with Qwen3 shapes.
- [x] 2026-12-05 Run 4 · Per-matrix budgets: −27 / −26 / −15 / −7 / 0 % KL at 2.0 / 2.5 / 3.0 / 3.5 / 4.0 b vs the best uniform format; the 3.0 b plan matches dense INT4 KL (0.112 vs 0.115).
- [x] 2026-12-05 Run 5 · Held-out check + footprint-capped allocation: held-out gains equal in-sample; 2-D DP with a storage cap; INT4 quality at ≈ 3.1 b with a 5 b/w cap (≈ 22 % fewer bytes), ≈ 3.8–4.0 b at the INT4 footprint.
- [ ] Footprint-limited nested format at column granularity (N1 only for hot columns; per-tile N1 column bitmap).
- [ ] GRINQH baseline at equal average bytes (KL, per-token byte variance, effective-bits drift). https://arxiv.org/abs/2606.23419
- [ ] LM-head study: 8-bit / nested LM head, outlier keep-list, budget tiering (41 % of bytes per token at INT8 in Qwen3-0.6B).
- [ ] Cycle-level engine model in Python (front-end latency, replay, MIG queueing, scale stalls) → tok/s for A7-Lite and KV260.
- [ ] Promotion benefit at equal time (Θ = 2 promoted columns vs a larger budget at Θ = 0).
- [ ] Activation statistics report per layer type.
- [ ] Energy model (DRAM pJ/bit × bytes per token + engine power), labelled as estimates.

## Ideas to evaluate
- [x] WINA column-norm selection: no gain on GPT-2; retest on SwiGLU. https://arxiv.org/abs/2505.19427
- [x] GRINQH novelty check (full paper read in Run 5). https://arxiv.org/abs/2606.23419
- [ ] Compress N1 planes with weight bit-slice sparsity (MCBP). https://arxiv.org/abs/2509.10372
- [ ] DeltaLoss sensitivity proxy (SignRoundV2) instead of 48 probe runs. https://arxiv.org/abs/2512.04746
- [ ] Cross-dataset allocation stability with WikiText-2 (GAMMA). https://arxiv.org/abs/2605.18475
- [ ] Runtime budget signal per token (AutoEMatic). https://arxiv.org/abs/2611.10165
- [ ] BPDQ variable-grid bit-planes for N0/N1. https://arxiv.org/abs/2602.04163
- [ ] Interaction-aware cost model (ScaleBITS / IMPQ). https://arxiv.org/abs/2602.17698 · https://arxiv.org/abs/2509.15455
- [ ] Bounded per-token budget (TopK-Guided). https://neurips.cc/virtual/2026/156971
- [ ] SpAx baseline (separate 2-bit approximate copy vs nested planes). https://arxiv.org/abs/2610.02598
- [ ] Cite BitNest for the nested residual INT8 format. https://arxiv.org/abs/2610.02800
- [ ] CXL-NDP related-work row. https://arxiv.org/abs/2509.03377
- [ ] Ramulator 2.1 DRAM power model for the energy item. https://github.com/CMU-SAFARI/ramulator2
- [ ] Low-rank compensation for skipped columns (R-Sparse). https://arxiv.org/abs/2504.19449
- [ ] MatQuant co-trained nested ints (related work). https://arxiv.org/abs/2502.06786
- [ ] Novelty checks: Compression-Aware Memory Controller (https://arxiv.org/abs/2503.18869), Any-Precision LLM (https://arxiv.org/abs/2402.10517).
- [ ] Related-work baselines: FlexQuant (https://arxiv.org/abs/2506.12024), SkipOPU (https://arxiv.org/abs/2603.14785), Li et al. KV260 W4 decoder (https://arxiv.org/abs/2502.10659), TeLLMe v2 (https://arxiv.org/abs/2510.15926), WiSparse (https://arxiv.org/abs/2602.14452), MCBP (https://arxiv.org/abs/2509.10372).

## Writing
- [ ] Weekly literature scan; update the related-work table.
- [ ] Thesis Chapter 1 in Zafri's structure (aim, 2 objectives, scope (a)–(f)).
- [ ] Methodology chapter skeleton (Ramulator setup; allocator with 2-D DP and held-out protocol).
- [ ] Baseline definitions and fairness rules (best address map for dense; equal average bytes for GRINQH; equal storage footprint; held-out numbers).
- [ ] Hardware cost estimate per block (XC7A35T; 32 nm area by scaling), labelled as estimates.

## Diagrams
- [x] Z1–Z3 (Day 1), D2.1–D2.2 (Day 2), R3.1 (Run 3), R4.1–R4.2 (Run 4), R5.1–R5.2 (Run 5), solid set S1–S10 (2026-12-05).
- [ ] S9: add "+ storage cap" to the allocator box at the next rebuild.
- [ ] Burst timeline (Gantt) of one tile on DDR3 vs DDR4 to explain the t_issue model.
