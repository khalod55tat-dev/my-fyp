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
  - **Still open:** measure t_issue on the board (Week 6), and repeat on SwiGLU dims (Qwen3 shapes; folded into the cycle-level model item).
- [x] 2026-12-05 Run6 · **Qwen3-0.6B validation, part 1** (`sim/2026-12-05_run6_qwen3_validation/`).
  - Result (measured, real weights, RTN, LM head FP; 8 WikiText-2 windows + 4 code windows): nested 3.0 b/w KL 0.216 vs dense INT4 0.437 (PPL 38.4 vs 48.5, FP 32.5); {4,skip} 3.5 b ≈ INT4; {4,skip} 2.0 b breaks (PPL 143). gate;up most sensitive; down skips 25 % for free. HW scan = exact top-k; WINA no gain. Per-type plan under a 5 b/w cap: INT4 quality at 3.0 b/w, −15 % held-out, −18 % on code.
  - Design: A3 §4/§8/§9 corrected (B = 2 not quality-feasible on Qwen3; operating point ≈ 3 b/w nested).
- [x] 2026-12-06 Run7 · **Qwen3-0.6B validation, part 2** (`sim/2026-12-06_run7_qwen3_perlayer/`).
  - Result (measured, new windows, calibration text disjoint from eval): 28 block probes + per-matrix proxy → per-layer 2-D knapsack over 112 matrices × 9 options. Per-layer vs best uniform, held-out / code: 2.5 b −20 % / −30 %; 3.0 b without floor +30 % / −10 % (lost); 3.5 b with the **low-bit floor** −6 % / −6 %; at 3.0 b the floored allocator returns uniform N3.0. Cap 5: per-layer +4 % / −4 % vs per-type (keep per-type). The local output-error proxy is flat; edge blocks and gate;up dominate.
  - GPTQ (2 048 wiki tokens): dense INT4 −38 % wiki held-out but +84 % code (overfit); GPTQ t breaks the residual nibble (r clips 22–31 %), nested N3.0 +59 %. Rule: RTN t for M1.
  - Design: A3 §8 (floor, probe-calibrated model, keep-uniform rule, quantiser rule), §1 StrataFlux, §4, §9, §11, §12.
- [ ] **Qwen3 left-overs (low priority until RTL starts):** rerun Run 7 on the full WikiText-2 test split once uploaded (confirm the 3.5 b/w −6 %); mixed-domain calibration (wiki + code) for the probes and any GPTQ; SmolLM2-135M check (A7-Lite model).
- [x] 2026-12-06 Run8 · **Golden test-vector generator** (`sim/2026-12-06_run8_golden_vectors/`, golden model `model/golden/bitsieve_a3.py`).
  - Result: full-model replay on real Qwen3-0.6B (112 matrices × N3.0/N3.5/S2.5/D4 × 2 tokens, 91 M beats) bit-exact vs int64 GEMV; tier map = `budget_masks_hw()`; 9 vector cases ($readmemh) incl. 3 real; Icarus SV reference 0 mismatches; flipped-bit control FAILs.
  - Design: reduce 32 → 36 b (worst case 35 b); no per-tile slice barrier (90.8 → 97.1 % slice efficiency [sim]); exact budgets in w7; Plan RAM / code bit layouts fixed; M2 dropped from RTL v1.
- [ ] **Testbench upgrades (new, Run 8):** randomised AXI valid/ready back-pressure and a Verilator/Icarus CI job (CGRA4ML style, https://arxiv.org/abs/2408.15561); a token-level vector case (all 4 matrices of one layer chained through the VU ops).
- [x] 2026-12-07 Run9 · **Cycle-level engine model** (`sim/2026-12-07_run9_cycle_model/`, model `model/cycle/bitsieve_cycle.py`).
  - Result [sim, real Qwen3 plans of 8 tokens, nominal DRAM]: layers dense INT4 14.59 ms, N3.0 11.59 ms (1.26×; bytes 1.33×); + INT8 LM head 40.9 → 46.6 tok/s (1.14×; pessimistic 1.03×); + INT4 head 51.1 → 60.4. LM head INT8 = 46 % of an N3.0 token. Need 16 outstanding 256-B reads per HP port (O = 4 → 0.66 at 300 ns). Front-end 2.3 %, tails 2.0 %, scale stalls negligible; 4 slices ≈ DRAM limit (8 slices −0.8 %). Calibrated DRAM penalty reproduces Run 3's S2.0 efficiency (0.950 vs 0.95).
  - Design: A3 §6.3 (256-B reads, O = 16, look-ahead claim), §6.1 pass 2 at 4 col/cycle, §6.6 reduce 4 rows/cycle, §3 HP1/HP2 share a DDRC port, §9 simulated table.
- [ ] **VU / inter-matrix time (new, Run 9).** The cycle model is engine-only. Add the VU ops between matrices (RMSNorm, RoPE, attention at 128 MAC/cycle, SiLU·mul, residual) as serial gaps, and test overlapping the next matrix's descriptor fetch / x broadcast with the VU tail. Output: full tok/s.
- [x] 2026-12-07 Run10 · **LM-head study** (`sim/2026-12-07_run10_lm_head/`).
  - Result [meas quality on real Qwen3-0.6B h, 2 912 positions; sim time with the Run-9 cycle model]: head-only KL (FP layers, wiki) INT8 nested 0.0043 (9.85 ms), INT4 0.047 (4.96 ms), N3.0 0.035 (3.83 ms); per-token 8-b columns beat a static outlier keep-list at equal bytes (0.0158 vs 0.0177). **Two-pass head** (N3.0 screen of all rows, top-128 rows at INT8 from a row-major copy): 0.0087 at 3.84 ms; screen top-32 holds the FP argmax in 100 % of positions. End to end with N3.0 layers: **64.8 tok/s, KL 0.241 / 0.149** vs 46.6 tok/s, 0.236 / 0.147 with the INT8 head; dense INT4 + INT8 head 40.9 tok/s, 0.486 / 0.296.
  - Design: A3 §4/§5/§6.6/§7.1/§7.4/§9/§11/§12 (top-K tracker, row-major INT8 head copy ≈ 157 MB, w0 topk_en/log2K).
- [ ] **Two-pass head follow-ups (new, Run 10):** (a) sampling quality: compare temperature / top-p sampling distributions of the merged logits vs the INT8 head (a few hundred sampled continuations); (b) the top-K tracker in the golden model + test vectors (`model/golden/bitsieve_a3.py`); (c) A7-Lite head: no room for the 157 MB row copy — test refining from the column layout by re-reading only the top-K rows' tiles, or K rows of N1 planes; (d) a lower screen budget for the head alone (S2.5 / S2.0 screen + K = 512 measured +4–6 % end-to-end KL for 67–70 tok/s).
- [ ] **Footprint-limited nested format, column granularity (re-scoped by Run 5).** Store N1 only for the statically "hot" input columns of each matrix (by calibration frequency of being in the top N_hi). Compare with Run 5's matrix-level cap at 5 b/w and 4.5 b/w (B = 3.0, 3.25), on held-out KL. Needs a small change to the scan: columns without N1 are capped at 4 b. Hardware: a per-tile N1 column bitmap (or a sorted hot-column list) in the descriptor. MXSens (Run 7) supports static hot columns.
- [ ] **GRINQH baseline (Run 4; method now fully known from Run 5).** Percentile thresholds per layer from calibration (levels {0,2,4,6,8}, skip ≤ 30 %), MSB-prefix + midpoint φ + zero-point rebuild, b_max = 8 storage. Compare on GPT-2 (and Qwen3) with budget-exact BitSieve at equal *average* bytes: KL, per-token byte variance (max/min per token), and the effective-bits drift on held-out text. https://arxiv.org/abs/2606.23419
- [ ] **Promotion benefit** (re-scoped by Run 3). Gap bytes now cost time 1:1, so the question is: at equal *time*, is {4,skip} at B with Θ = 2 (promoted columns) more accurate than {4,skip} at B + ΔB with Θ = 0? Use the GPT-2 accuracy model.
- [ ] **Activation statistics report.** Per layer type: |x| distribution, outlier channels, how often the boundary bin is used, and the tier mix.
- [ ] **Energy model.** DRAM pJ/bit (DDR3 / DDR4 / LPDDR4 from the literature) × bytes per token, plus engine power estimates. Report energy per token vs dense INT4. (Label as estimates.) Ramulator 2.1 has a power module that could give DRAM energy directly.

## Ideas to evaluate (new research each day; added by the daily runs)
Each run spends part of the day looking for something new that could improve BitSieve: new papers, techniques, tools or better baselines. Promising ideas go here with a one-line reason and a source link. They are evaluated when they rank above the items above.
- [ ] **Vector-index LM head (new, Run 10).** Loretz & Hochreiter (ICML 2026) replace the LM-head GEMV with an HNSW maximum-inner-product search over the output embeddings (Qwen3-0.6B among the models; recall@2 ≈ 99 %, up to 82 % faster decode on CPU). It is the "screen" of our two-pass head done by graph search instead of a cheap full pass; irregular reads make it a poor fit for streaming DRAM hardware, but it is the closest recent baseline for the head. https://arxiv.org/abs/2608.27460
- [ ] **Low-rank / SVD screen for the head (new, Run 10).** SVD-Softmax (NeurIPS 2017) previews logits with the top singular directions and computes the full precision only for top candidates; L2S (ICLR 2019) learns the screen. Test a rank-r screen (r = 64–256 → 6–25 % of the head bytes) against our N3.0 screen at equal bytes. https://proceedings.neurips.cc/paper/2017/hash/4e2a6330465c8ffcaa696a5a16639176-Abstract.html · https://arxiv.org/abs/1810.12406
- [ ] **Vocabulary-subset heads (related work, Run 10):** FR-Spec (frequency-ranked draft vocabulary, −75 % LM-head compute in the drafter, https://arxiv.org/abs/2502.14856), SlimSpec (low-rank draft LM head, https://arxiv.org/abs/2605.10453), TensorRT-Edge-LLM vocabulary reduction (task-specific token subset, https://nvidia.github.io/TensorRT-Edge-LLM/latest/user_guide/features/reduce-vocab.html). Our two-pass head keeps the full vocabulary, so no token is ever unreachable; state this in related work.
- [ ] **HP1/HP2 share a DDRC port; set HP QoS (new, Run 9).** Serrano-Cases et al. measured that with equal QoS, HP1 and HP2 each get ≈ 1/6 of the bandwidth vs 1/3 for HP0/HP3 under saturation, and that the AFIFM QoS / issuing-capability registers change the split. Add per-port caps and DDRC-port round-robin to the cycle model, and measure per-port bandwidth at bring-up (Week 6). https://drops.dagstuhl.de/opus/volltexte/2021/13934/pdf/LIPIcs-ECRTS-2021-3.pdf
- [ ] **Measured HP latency for the cycle model (new, Run 9).** Restuccia et al. (IEEE TC 2023) measured ≈ 50 cycles at 100 MHz (≈ 500 ns) PS/DRAM read delay plus ≈ 12 + 11 cycles of SmartConnect, on a ZCU102; the cycle model sweeps 100–800 ns. Measure on the KV260 with an AXI traffic generator (ILA) and re-run E2. https://retis.santannapisa.it/~a.biondi/papers/ToC22-intc.pdf
- [ ] **Hummingbird KV260 baseline (new, Run 8).** LLaMA3-8B W4 at 4.8 tok/s with 94 % DDR bandwidth on a KV260 via column-aligned DDR access (less AXI port arbitration loss). Strongest dense baseline; re-check the 16 GB/s assumption of A3 §9 and whether column alignment helps our small sparse reads. https://arxiv.org/abs/2507.03308
- [ ] **HP-port QoS / traffic shaping (new, Run 8).** Set the Zynq UltraScale+ HP-port QoS for 4 engine ports + HPC0/1 in the cycle model and bring-up. https://xilinx-wiki.atlassian.net/wiki/spaces/A/pages/688128001/Traffic+Shaping+of+HP+Ports+on+Zynq+UltraScale
- [ ] **Residual-aware GPTQ (new, Run 7).** GPTQ t breaks the nested residual (r clips 22–31 %). Options: (a) GPTQ on the nested 8-bit grid, then t = the nibble prefix; (b) GPTQ with t constrained to {floor, ceil} of w/s so r stays in range; (c) a 5-bit residual (hardware change: one more plane). Test on Qwen3 with a mixed-domain calibration set. https://arxiv.org/abs/2210.17323
- [ ] **Self-speculative draft from the same planes (new, Run 7).** BS-Spec drafts with only the high bits of the same weights. In BitSieve, a low-B (N0-only, S2.0) pass could draft k tokens and the nested plan verify them in one batched pass, so weight bytes per accepted token fall. Needs acceptance-rate measurement on Qwen3 (draft = S2.0/S2.5 plan, target = N3.0/N3.5). https://arxiv.org/abs/2610.22877
- [ ] **StrataFlux related-work row (new, Run 7).** Selective per-channel residual refinement from a slower tier on GPUs; the closest system-level prior art to C1 + C2. State the difference (budget-exact per token, near-memory hardware, deterministic bytes). https://arxiv.org/abs/2611.08363
- [ ] **Role-based allocation baseline (new, Run 7).** arXiv 2609.34866: a fixed rule (gate/up +1, down −1) beats Hessian-trace allocation; low-bit cliff → 3-bit floor (adopted in Run 7). Test a role rule (e.g. gate;up N3.5, down S3.0/N3.0, o N3.0, edges +1) against the probe allocator on Qwen3 at 3.0–3.5 b/w. https://arxiv.org/abs/2609.34866
- [ ] **Small-model allocation baselines (new, Run 7):** LieQ (layer-level 4/2-bit, Qwen3-4B, https://arxiv.org/abs/2508.03332), MXSens (column-level Hessian-diagonal precision, https://arxiv.org/abs/2607.17733), MoBiQuant (learned per-token precision router, https://neurips.cc/virtual/2026/poster/152455). Related-work table.
- [x] 2026-12-06 Run7 · **GPTQ-rounded planes.** Dense INT4 −38 % wiki held-out but +84 % code (2 048 calibration tokens, overfit); nested N3.0 +59 % because r clips. RTN kept for M1; see "Residual-aware GPTQ". https://arxiv.org/abs/2505.02214 · https://arxiv.org/abs/2210.17323
- [ ] **Proxy-selected down budget (new, Run 6).** Prox selects FFN intermediate channels with an INT4 proxy of gate/up and beats TEAL at 60–70 % sparsity on Qwen3. Run 6 found down skips 25 % for free; test a higher skip fraction for down only (S2.0–S2.5 on down, nested elsewhere). Run 7's floor forbids < 3 b at B ≥ 3, so test it as a floor exception for down only. https://arxiv.org/abs/2607.27591
- [ ] **Small downstream check (new, Run 6).** Perplexity understates what quantisation removes (PPL +6–16 % while closed-book QA drops 10–23 %). Before the thesis claims, add a small task check (e.g. a few hundred multiple-choice items scored by log-likelihood) for FP, INT4 and the chosen BitSieve point. https://arxiv.org/abs/2609.23125
- [ ] **KV260 Qwen2.5-0.5B baseline row (new, Run 6).** AWQ INT4 on a KV260 at 5.1 tok/s (co-sim), compute-array design with non-linear ops on the ARM. Add to the related-work and baseline table. https://arxiv.org/abs/2504.17376
- [x] 2026-11-30 · **WINA column-norm-weighted selection** (|x|·‖W_j‖): no gain on GPT-2 (B = 3) and worse at B = 2. **Retested on SwiGLU in Run 6: no gain** (KL 1.63 vs 1.57 at 2 b/w). https://arxiv.org/abs/2505.19427
- [x] 2026-12-05 Run5 · **GRINQH novelty check.** Full paper read (NeurIPS 2026 poster confirmed).
  - Static per-layer percentile thresholds, so bytes per token vary (2.01–2.22 b for a 2 b target).
  - b_max storage for every matrix; φ midpoint rebuild is mandatory.
  - The precision mix is "not optimized" (left as future work); GPU only, 1.28× vs MARLIN-4b.
  - The contrast with BitSieve is drawn in Figure R5.1 and written in the Run-5 report. https://arxiv.org/abs/2606.23419
- [ ] **Compress N1 planes with weight bit-slice sparsity (new, Run 5).** MCBP shows that high-order bit-slices are sparse. Residual N1 planes are small-magnitude, so they may compress well. This would attack the footprint limit found in Run 5. First step: measure N1 plane zero fractions per matrix on GPT-2. https://arxiv.org/abs/2509.10372
- [ ] **DeltaLoss sensitivity proxy (new, Run 5).** SignRoundV2 allocates bits by DP on a first-order gradient × error score from 16 samples. Run 7 showed a local output-error proxy is nearly flat on Qwen3, so a gradient-weighted proxy is the natural next candidate to replace the block probes. https://arxiv.org/abs/2512.04746
- [ ] **Cross-dataset allocation stability (new, Run 5).** GAMMA reports 0.991 cosine similarity between allocations from RedPajama and WikiText. Runs 6–7 did fit-wiki / test-code checks; repeat with the full WikiText-2. https://arxiv.org/abs/2605.18475
- [ ] **Runtime budget signal (new, Run 5).** AutoEMatic changes per-layer precision per token from logit entropy and layer update activity. Test whether scaling each matrix's per-token budget by such a signal (at a fixed average) beats a static per-matrix budget. https://arxiv.org/abs/2611.10165
- [ ] **BPDQ variable-grid bit-planes (new, Run 5).** Per-group plane coefficients could improve the N0/N1 rebuild at the same plane structure (future work; needs a GPTQ-style solver). https://arxiv.org/abs/2602.04163
- [ ] **Interaction-aware cost model (Run 4).** The additive KL model under-predicts at ≤ 2.5 b, and Run 7 found ×1.12–1.22 under-prediction for plans with heavy skipping on Qwen3 (the floor works around it). Try a greedy "accept only if the joint KL drops" refinement (ScaleBITS style) or pairwise terms (IMPQ). https://arxiv.org/abs/2602.17698 · https://arxiv.org/abs/2509.15455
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
  - Include the Run-7 allocator rules (block probes, low-bit floor, keep-uniform rule) and the disjoint calibration windows.
- [ ] Baseline definitions and fairness rules (same board, clock, bytes; B0–B4).
  - Run 3 adds: the dense baseline uses the best address map for dense streaming.
  - Run 4 adds: uniform baselines use the best uniform format at the same B, and GRINQH is compared at equal average bytes.
  - Run 5 adds: compare at an equal *storage* footprint too (the board limit), and report held-out numbers.
  - Run 6 adds: the dense INT4 baseline and BitSieve's planes must use the same quantiser (RTN or GPTQ), stated in every table.
  - Run 7 adds: also report dense INT4 with GPTQ (the strongest 4-bit baseline), with the calibration set named, and its out-of-domain score.
- [ ] Hardware cost estimate per block (LUT/FF/BRAM/DSP on XC7A35T and XCK26; area at 32 nm from literature scaling), labelled as estimates. Include the extra N1 accumulator bank, the operand-table entries and the per-matrix descriptor fields.

## Repo housekeeping
- [x] 2026-12-06 chat · Run 6 and Run 7 pushes had been refused. Their original commits (9b147b4, 9c6788c, from Khalid's bundles) are now merged into main, including the PDFs, R6.1/R7.1, S1 v2/S3 v2, all charts and the Day 2 – Run 5 backfill (`model/runs/`, `tools/runs/`, `diagrams/daily/`). Scheduled runs push directly from 6 Dec.

## Diagrams (reference formats F1–F6; no gate level)
- [x] 2026-11-29 · Z1 research overview + flowchart, Z2 fetch-plan dataflow, Z3 microarchitecture.
- [x] 2026-11-30 · D2.1 tier-set composite (a)(b), D2.2 nested-tier decision + system composite.
- [x] 2026-12-04 Run3 · R3.1 DRAM hierarchy zoom (this was Z4): chip → bank → row → chunk → coalesced runs, with N1 sep vs intl. R3.2/R3.3 result charts.
- [x] 2026-12-05 Run4 · R4.1 per-layer sensitivity in the layer-stack + plot type; R4.2 allocator loop / agent flow → descriptors; R4.3–R4.6 charts.
- [x] 2026-12-05 Run5 · R5.1 data-movement storyboard GRINQH-on-GPU vs BitSieve-near-memory (with a worked example); R5.2 matrix-grid of footprint-capped plans + DDR3 memory map; R5.3–R5.6 charts.
- [x] 2026-12-05 Run6 · R6.1 Qwen3-0.6B layer stack + measured plots (F3); charts R6.3–R6.6.
- [x] 2026-12-06 Run7 · R7.1 Qwen3 layer stack with measured block probes and the 3.5 b/w plan (F3); charts R7.3–R7.6.
- [x] 2026-12-06 Run8 · R8.1 golden-vector verification loop (F4) with a real tier map before/after grid; charts R8.2–R8.4.
- [x] 2026-12-07 Run10 · R10.1 two-pass LM head (F5) with the embedded measured recall / KL chart; charts R10.2–R10.5 (head Pareto, two-pass, end to end, head-input statistics).
- [x] 2026-12-07 Run9 · R9.1 KV260 cycle-level model (F6) with embedded O × L heat map and result table; charts R9.2–R9.5 (tok/s, O × L, ablations, slice timeline).
- **Solid-set redraw in the reference formats** (one per run, into `diagrams/solid_v2/`; order S1 → S3 → S7 → S5 → S2 → S4 → S6 → S8):
  - [x] 2026-12-05 Run6 · S1 SoC → F6 (KV260: PS + 4 HP ports + 4 slices), `diagrams/solid_v2/S1v2_SoC_KV260_F6.drawio`.
  - [x] 2026-12-06 Run7 · S3 engine → F6 (KV260: shared front-end + 4 replay slices + reduce), `diagrams/solid_v2/S3v2_Engine_KV260_F6.drawio`.
  - [x] 2026-12-06 Run8 · S7 lane → F6 + worked example (golden-model numbers), `diagrams/solid_v2/S7v2_Lane_Scale_F6.drawio`.
  - [x] 2026-12-07 Run9 · S5 layout → F2 (KV260: DDRC → DDR4 ×64 → BitSieve region → tile → column → chunk → beat → lane, golden-model addresses), `diagrams/solid_v2/S5v2_DRAM_Layout_KV260_F2.drawio`.
  - [x] 2026-12-07 Run10 · S2 storyboard → F1 (KV260: dense vs BitSieve N3.0 + two-pass head, with the Run-9/10 bytes and time chart), `diagrams/solid_v2/S2v2_Storyboard_KV260_F1.drawio`.
  - [ ] S4 tiering → F5 + F3-style histogram (next run).
  - [ ] S6 replay → F4.
  - [ ] S8 programming model → F6.
- [ ] Solid S9 (toolflow): add "+ storage cap", the low-bit floor and the pluggable quantiser (RTN for M1) to the allocator box at the next rebuild (Runs 5–7).
- [ ] Z6 evaluation set-up figure (golden model → RTL → FPGA → ASIC, with the metrics at each step).
- [ ] Burst timeline (Gantt) of one tile on DDR3 vs DDR4: AXI issue vs data beats, to explain the t_issue model.
