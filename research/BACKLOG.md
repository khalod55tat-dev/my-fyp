# BitSieve daily research backlog

Each daily run takes the **top unchecked item**, works on it, marks it done (`[x]` + date), and may add new items it discovers. Keep items small enough for one day.

**Stop condition:** if the first line of `claude/fyp2/daily/LOG.md` says `STATUS: EXECUTION STARTED`, do nothing and end the run.

## Validation models (highest value first)
- [x] 2026-11-29 · Real-weight accuracy sweep (GPT-2 124M from the ONNX model zoo via GitHub LFS): budget-exact tiering vs dense INT4, TEAL-style binary skip, uniform 2-bit, random; KL / top-1 / PPL on FP-sampled text.
- [x] 2026-11-30 · **Tier-set study on GPT-2** ({4,skip} vs {4,2,skip} vs {8,4,skip}).
  - Result: nested residual INT8 {8,4,skip} wins for B ≥ 3. {4,skip} wins below 2.5. {4,2,skip} never wins. Per-type sensitivity: MLP-down is the most sensitive.
  - **Repeated on SwiGLU in Run 6** (Qwen3-0.6B): same ranking; the nested gain is larger.
- [x] 2026-12-04 Run3 · **DRAM validation with Ramulator 2.1** (real GPT-2 burst plans; DDR3-800/1600 ×16, DDR4-2400 ×64; C ∈ {64, 256, 1024} B; Θ 0–4; two address maps).
  - Result: on DDR3 ×16, time = bytes (96.3 % of peak for every mode and chunk size). On DDR4 ×64 with a bank-interleaving map, efficiency drops 2–10 % with sparsity (B = 2 → 1.90×, B = 1 → 3.57×). Θ > 0 only adds bytes; Θ = 0 is the default. N1 is stored in a separate region.
  - **Still open:** measure t_issue on the board (Week 6), and repeat on SwiGLU dims (Qwen3 shapes).
- [x] 2026-12-05 Run6 · **Qwen3-0.6B validation, part 1** (`sim/2026-12-05_run6_qwen3_validation/`).
  - Result (measured, real weights, RTN, LM head FP; 8 WikiText-2 windows + 4 code windows): nested 3.0 b/w KL 0.216 vs dense INT4 0.437 (PPL 38.4 vs 48.5, FP 32.5); {4,skip} 3.5 b ≈ INT4; {4,skip} 2.0 b breaks (PPL 143). gate;up most sensitive; down skips 25 % for free. HW scan = exact top-k; WINA no gain. Per-type plan under a 5 b/w cap: INT4 quality at 3.0 b/w, −15 % held-out, −18 % on code.
  - Design: A3 §4/§8/§9 corrected (B = 2 not quality-feasible on Qwen3; operating point ≈ 3 b/w nested).
- [ ] **Qwen3-0.6B validation, part 2 (next run).** Per-layer probes (28 × 4 groups), full option menu (S2.0–S3.5, N3.0–N4.0, I4), per-layer plans at 2.5 / 3 / 3.5 b/w uncapped and with the 5 b/w cap, held-out + code. Quick test of GPTQ-style rounding of the INT4 and residual planes. Full WikiText-2 test split once Khalid uploads it (only the first 131 KB is reachable now). Rerun `r3_dram.py` with the Qwen3 shapes. SmolLM2-135M still pending.
- [x] 2026-12-05 Run4 · **Per-matrix-type budgets** (q/k/v, o, gate/up, down): exact DP allocation per type and per layer × type, validated by joint runs.
  - Result (measured, GPT-2, in-sample): KL −27 % at 2.0 b, −26 % at 2.5 b, −15 % at 3.0 b, −7 % at 3.5 b, 0 % at 4.0 b vs the best uniform format. The 3.0 b plan matches dense INT4 KL (0.112 vs 0.115).
- [x] 2026-12-05 Run5 · **Held-out check + footprint-capped allocation.**
  - Result (measured, GPT-2, 2-fold): held-out gains −27/−23/−15/−9 % at 2.0/2.5/3.0/3.5 b, the same as in-sample. Plans are identical across halves at 2.0 and 3.0 b (ρ = 0.994 for the probes).
  - 2-D DP with a storage cap. At 3.0 b: cap 4 → 0.165, cap 5 → 0.129, uncapped (6.9 b/w) → 0.111.
  - INT4 quality is reached at ≈ 3.1 b with a 5 b/w cap (≈ 22 % fewer bytes). Qwen3-0.6B with the INT8 LM head ≈ 494 MB, which fits the A7-Lite only just (estimate). At the INT4 footprint it takes ≈ 3.8–4.0 b.
  - Domain shift: first test done in Run 6 (fit on wiki, test on code). Column-granular N1 still open.
- [ ] **Golden test-vector generator** for every RTL block (front-end, planner/coalescer, AGU addresses, lanes, scale), from `model/golden/bitsieve_model.py` and A3, with files the SystemVerilog testbenches can read.
- [ ] **Cycle-level engine model in Python.** 4 slices on HP ports, group-dispatch load balance, outstanding reads vs HP latency, exposed front-end, scale-stage stalls. Output tok/s for A7-Lite (DDR3 ×16) and KV260 (DDR4 ×64); validate against the analytical model. Use the Run-6 operating point (≈ 3 b/w nested).
- [ ] **LM-head study.** GPT-2's LM head broke under INT4 and INT8 activations because of outliers. Test an 8-bit LM head (nested INT8 is a natural fit), an outlier-channel keep-list, and budget tiering on the LM head (26 % of bytes in Qwen3-0.6B at INT4; 41 % at INT8 per A3 §9). Run 6 makes this more important: the layers cannot go to 2 b/w on Qwen3, so the head is the remaining big lever.
- [ ] **Footprint-limited nested format, column granularity (re-scoped by Run 5).** Store N1 only for the statically "hot" input columns of each matrix (by calibration frequency of being in the top N_hi). Compare with Run 5's matrix-level cap at 5 b/w and 4.5 b/w (B = 3.0, 3.25), on held-out KL. Needs a small change to the scan: columns without N1 are capped at 4 b. Hardware: a per-tile N1 column bitmap (or a sorted hot-column list) in the descriptor.
- [ ] **GRINQH baseline (Run 4; method now fully known from Run 5).** Percentile thresholds per layer from calibration (levels {0,2,4,6,8}, skip ≤ 30 %), MSB-prefix + midpoint φ + zero-point rebuild, b_max = 8 storage. Compare on GPT-2 (and Qwen3) with budget-exact BitSieve at equal *average* bytes: KL, per-token byte variance (max/min per token), and the effective-bits drift on held-out text. https://arxiv.org/abs/2606.23419
- [ ] **Promotion benefit** (re-scoped by Run 3). Gap bytes now cost time 1:1, so the question is: at equal *time*, is {4,skip} at B with Θ = 2 (promoted columns) more accurate than {4,skip} at B + ΔB with Θ = 0? Use the GPT-2 accuracy model.
- [ ] **Activation statistics report.** Per layer type: |x| distribution, outlier channels, how often the boundary bin is used, and the tier mix.
- [ ] **Energy model.** DRAM pJ/bit (DDR3 / DDR4 / LPDDR4 from the literature) × bytes per token, plus engine power estimates. Report energy per token vs dense INT4. (Label as estimates.) Ramulator 2.1 has a power module that could give DRAM energy directly.

## Ideas to evaluate (new research each day; added by the daily runs)
Each run spends part of the day looking for something new that could improve BitSieve: new papers, techniques, tools or better baselines. Promising ideas go here with a one-line reason and a source link. They are evaluated when they rank above the items above.
- [ ] **GPTQ-rounded planes (new, Run 6).** Qwen3 is unusually sensitive to RTN INT4 (Qwen3-0.6B PPL 20.9 → 37.5 per-channel RTN, 25.3 with GPTQ g128, per the Qwen3 quantisation study). GPTQ only changes how t and r are rounded, so the P/R planes and the hardware stay the same. Test on Qwen3: dense INT4 and nested N3.0 with GPTQ-rounded t (and r). https://arxiv.org/abs/2505.02214 · GPTQ: https://arxiv.org/abs/2210.17323
- [ ] **Proxy-selected down budget (new, Run 6).** Prox selects FFN intermediate channels with an INT4 proxy of gate/up and beats TEAL at 60–70 % sparsity on Qwen3. Run 6 found down skips 25 % for free; test a higher skip fraction for down only (S2.0–S2.5 on down, nested elsewhere). https://arxiv.org/abs/2607.27591
- [ ] **Small downstream check (new, Run 6).** Perplexity understates what quantisation removes (PPL +6–16 % while closed-book QA drops 10–23 %). Before the thesis claims, add a small task check (e.g. a few hundred multiple-choice items scored by log-likelihood) for FP, INT4 and the chosen BitSieve point. https://arxiv.org/abs/2609.23125
- [ ] **KV260 Qwen2.5-0.5B baseline row (new, Run 6).** AWQ INT4 on a KV260 at 5.1 tok/s (co-sim), compute-array design with non-linear ops on the ARM. Add to the related-work and baseline table. https://arxiv.org/abs/2504.17376
- [x] 2026-11-30 · **WINA column-norm-weighted selection** (|x|·‖W_j‖): no gain on GPT-2 (B = 3) and worse at B = 2. **Retested on SwiGLU in Run 6: no gain** (KL 1.63 vs 1.57 at 2 b/w). https://arxiv.org/abs/2505.19427
- [x] 2026-12-05 Run5 · **GRINQH novelty check.** Full paper read (NeurIPS 2026 poster confirmed).
  - Static per-layer percentile thresholds, so bytes per token vary (2.01–2.22 b for a 2 b target).
  - b_max storage for every matrix; φ midpoint rebuild is mandatory.
  - The precision mix is "not optimized" (left as future work); GPU only, 1.28× vs MARLIN-4b.
  - The contrast with BitSieve is drawn in Figure R5.1 and written in the Run-5 report. https://arxiv.org/abs/2606.23419
- [ ] **Compress N1 planes with weight bit-slice sparsity (new, Run 5).** MCBP shows that high-order bit-slices are sparse. Residual N1 planes are small-magnitude, so they may compress well. This would attack the footprint limit found in Run 5. First step: measure N1 plane zero fractions per matrix on GPT-2. https://arxiv.org/abs/2509.10372
- [ ] **DeltaLoss sensitivity proxy (new, Run 5).** SignRoundV2 allocates bits by DP on a first-order gradient × error score from 16 samples. It could replace our probe runs (≈ 10 min on GPT-2, much longer on Qwen3) with one backward pass, and might fix the per-layer proxy noise at 2.5 b. https://arxiv.org/abs/2512.04746
- [ ] **Cross-dataset allocation stability (new, Run 5).** GAMMA reports 0.991 cosine similarity between allocations from RedPajama and WikiText. Run 6 did a first fit-wiki / test-code check (same ranking); repeat with the full WikiText-2. https://arxiv.org/abs/2605.18475
- [ ] **Runtime budget signal (new, Run 5).** AutoEMatic changes per-layer precision per token from logit entropy and layer update activity. Test whether scaling each matrix's per-token budget by such a signal (at a fixed average) beats a static per-matrix budget. https://arxiv.org/abs/2611.10165
- [ ] **BPDQ variable-grid bit-planes (new, Run 5).** Per-group plane coefficients could improve the N0/N1 rebuild at the same plane structure (future work; needs a GPTQ-style solver). https://arxiv.org/abs/2602.04163
- [ ] **Interaction-aware cost model (Run 4).** The additive KL model under-predicts at ≤ 2.5 b (Run 5 also saw a non-monotonic step from cap 5.5 to 6.0; on Qwen3 per-type it was within 9 % in Run 6). Try a greedy "accept only if the joint KL drops" refinement (ScaleBITS style) or pairwise terms (IMPQ). https://arxiv.org/abs/2602.17698 · https://arxiv.org/abs/2509.15455
- [ ] **Bounded per-token budget (Run 4).** TopK-Guided lets the per-token budget float within bounds. Test N ∈ [0.9N, 1.1N] chosen by the histogram shape, still with a fixed per-tile maximum for latency. https://neurips.cc/virtual/2026/156971
- [ ] **SpAx baseline (Run 3).** Three tiers per column (original / 2-bit approximation / skip) by |x| for offloaded weights. Add to the related-work table, and test its "separate 2-bit approximate copy" tier against our nested planes at equal bytes on GPT-2. https://arxiv.org/abs/2610.02598
- [ ] **Cite BitNest for the nested residual INT8 format (Run 3).** It uses the same (16·q4 + r)·s4/16 format with separate planes, so the format is not our novelty. Update the C1 wording. https://arxiv.org/abs/2610.02800
- [ ] **CXL-NDP related-work row (Run 3).** Precision-scalable bit-plane regions in a memory controller, with precision chosen by the host per expert, head or page. https://arxiv.org/abs/2509.03377
- [ ] **Ramulator 2.1 DRAM power (Run 3).** Use the built-in power model on the Run-3 traces for the energy item. https://github.com/CMU-SAFARI/ramulator2
- [ ] **Low-rank compensation for skipped columns** (R-Sparse idea): a rank-r term from the skipped columns' SVD may recover the accuracy lost to skipping at a small fixed byte cost. https://arxiv.org/abs/2504.19449
- [ ] **MatQuant-style co-trained nested ints:** co-training could make an MSB-sliced 2-bit tier usable. Needs training, so possibly future work; cite as related work. https://arxiv.org/abs/2502.06786
- [ ] **Novelty check vs the Compression-Aware Memory Controller** (bit-level accessibility + dynamic quantization in the MC). Read the full text and state the difference. https://arxiv.org/abs/2503.18869
- [ ] **Novelty check vs Any-Precision LLM** (bit-plane layout, per-model precision). State the per-column-per-token difference in related work. https://arxiv.org/abs/2402.10517
- [ ] **Baselines for the related-work table:** FlexQuant (per-token layer-wise precision, https://arxiv.org/abs/2506.12024), SkipOPU (FPGA LLM overlay with dynamic skip, https://arxiv.org/abs/2603.14785), the KV260 dense W4 decoder of Li et al. (84.5 % bandwidth, https://arxiv.org/abs/2502.10659), TeLLMe v2 (KV260 ternary, 25 tok/s, https://arxiv.org/abs/2510.15926), WiSparse (per-block sparsity search, https://arxiv.org/abs/2602.14452), and MCBP (MICRO 2025, bit-slice sparsity ASIC, https://arxiv.org/abs/2509.10372).

## Weekly digest
- [x] 2026-12-05 Run6 · **Week-1 digest PDF** (`reports/BitSieve_Week1_Digest.pdf`, source `research/reports/BitSieve_Week1_Digest.md`): all week's diagrams, findings, decisions, five open questions for Dr Arnidza, grouped paper list.
- [ ] Week-2 digest: Saturday 12 Dec, PM run.

## Research / writing
- [ ] Weekly literature scan (arXiv, IEEE, ACM) for new work on activation sparsity, bit-plane/precision-proportional fetch, NMP for LLM decode, and FPGA LLM accelerators. Update the related-work table and flag any overlap with BitSieve.
- [ ] Thesis Chapter 1 draft in Zafri's structure: aim, 2 objectives, scope (a)–(f) per objective with tools, models, metrics.
- [ ] Methodology chapter skeleton + Fig 3.1-style overview (done as Z1) + experimental-setup tables.
  - Include the Run-3 Ramulator setup (request-generator frontend, channel width, refresh-aware ceiling, address map) as the DRAM simulation methodology.
  - Include the Run-4/5 allocator: probe → 2-D DP (fetch + storage cap) → joint validation, with the 2-fold held-out protocol.
  - Include the Run-6 Qwen3 set-up (numpy model, WikiText-2 windows, code domain-shift set, KL / top-1 / PPL).
- [ ] Baseline definitions and fairness rules (same board, clock, bytes; B0–B4).
  - Run 3 adds: the dense baseline uses the best address map for dense streaming.
  - Run 4 adds: uniform baselines use the best uniform format at the same B, and GRINQH is compared at equal average bytes.
  - Run 5 adds: compare at an equal *storage* footprint too (the board limit), and report held-out numbers.
  - Run 6 adds: the dense INT4 baseline and BitSieve's planes must use the same quantiser (RTN or GPTQ), stated in every table.
- [ ] Hardware cost estimate per block (LUT/FF/BRAM/DSP on XC7A35T and XCK26; area at 32 nm from literature scaling), labelled as estimates. Include the extra N1 accumulator bank, the operand-table entries and the per-matrix descriptor fields.

## Diagrams (reference formats F1–F6; no gate level)
- [x] 2026-11-29 · Z1 research overview + flowchart, Z2 fetch-plan dataflow, Z3 microarchitecture.
- [x] 2026-11-30 · D2.1 tier-set composite (a)(b), D2.2 nested-tier decision + system composite.
- [x] 2026-12-04 Run3 · R3.1 DRAM hierarchy zoom (this was Z4): chip → bank → row → chunk → coalesced runs, with N1 sep vs intl. R3.2/R3.3 result charts.
- [x] 2026-12-05 Run4 · R4.1 per-layer sensitivity in the layer-stack + plot type; R4.2 allocator loop / agent flow → descriptors; R4.3–R4.6 charts.
- [x] 2026-12-05 Run5 · R5.1 data-movement storyboard GRINQH-on-GPU vs BitSieve-near-memory (with a worked example); R5.2 matrix-grid of footprint-capped plans + DDR3 memory map; R5.3–R5.6 charts.
- [x] 2026-12-05 Run6 · R6.1 Qwen3-0.6B layer stack + measured plots (F3); charts R6.3–R6.6.
- **Solid-set redraw in the reference formats** (one per run, into `diagrams/solid_v2/`; order S1 → S3 → S7 → S5 → S2 → S4 → S6 → S8):
  - [x] 2026-12-05 Run6 · S1 SoC → F6 (KV260: PS + 4 HP ports + 4 slices), `diagrams/solid_v2/S1v2_SoC_KV260_F6.drawio`.
  - [ ] S3 engine → F6 (next run).
  - [ ] S7 lane → F6 + worked example.
  - [ ] S5 layout → F2.
  - [ ] S2 storyboard → F1.
  - [ ] S4 tiering → F5 + F3-style histogram.
  - [ ] S6 replay → F4.
  - [ ] S8 programming model → F6.
- [ ] Solid S9 (toolflow): add "+ storage cap" and the pluggable quantiser to the allocator box at the next rebuild (Runs 5–6).
- [ ] Z6 evaluation set-up figure (golden model → RTL → FPGA → ASIC, with the metrics at each step).
- [ ] Burst timeline (Gantt) of one tile on DDR3 vs DDR4: AXI issue vs data beats, to explain the t_issue model.
