# BitSieve Run 7 · 2026-12-06 · AM

**Topic:** Qwen3-0.6B validation, part 2 (backlog item 1): per-layer × type allocation with the full option menu, a fix for the allocator, and GPTQ-rounded planes. Also: S3 engine redrawn in format F6.

Labels: **[meas]** measured in software on real Qwen3-0.6B weights with the simulated BitSieve datapath · **[est]** estimate. Every number below is [meas] on real weights unless marked. KL is in nats per token against the FP model; lower is better.

## 1. Summary
- **At 3.0 b/w, uniform nested N3.0 stays the best plan.** A per-layer plan from the first allocator was 30 % *worse* on held-out text (KL 0.332 vs 0.255), because it skipped 50 % of the columns of 23 matrices. Adding a **low-bit floor** (no matrix below 3 b/w when B ≥ 3) makes the allocator return uniform N3.0 by itself.
- **Per-layer plans help where bytes are tight or plentiful:** −20 % KL held-out and −30 % on code at 2.5 b/w (vs uniform {4,skip}), and −6 % held-out and −6 % on code at 3.5 b/w with the floor (vs uniform N3.5). The plan gives the first four layers N4.0–N5.0 and keeps the middle at N3.0.
- **Sensitivity sits at the edges and in gate;up**, not where a local error proxy points: the per-matrix output-error proxy is nearly flat over layers, while measured block probes show L0–3 and L24–27 gate;up 3–5× more sensitive than the middle.
- **GPTQ-rounded planes break the nested format.** GPTQ moves t by more than half a step for 22–31 % of weights, so the residual nibble clips; nested N3.0 with GPTQ is 59 % worse than with RTN. For dense INT4, GPTQ cut held-out wiki KL by 38 % but raised code KL by 84 % (2 048 wiki calibration tokens: overfit). **RTN nested N3.0 still beats GPTQ dense INT4** (−12 % wiki held-out, −64 % code) at 25 % fewer bytes.
- **Under the 5 b/w cap (A7-Lite) the per-layer plan does not beat the per-type plan held-out** (+4 % wiki H1, −4 % code). Keep the Run-6 per-type plan.

## 2. What I did
All code is in the repo under `sim/2026-12-06_run7_qwen3_perlayer/` (README gives the commands); ≈ 55 min of compute on 2 CPUs.
- **Restored Run 6's code** (`model/qwen3np.py`) into the repo: Run 6's push was refused, so its files were only in the bundle sent on 5 Dec.
- **Text** (`prep_data.py`): WikiText-2 raw test (first 131 KB, public GitHub copy). Eval windows 0–7 (H0 = 0–3 fit, H1 = 4–7 held-out); **calibration windows 8–23 (2 048 tokens), disjoint from the eval windows**; 4 code windows (numpy source) for domain shift. Run 6's window recipe was not saved, so these windows are new (FP PPL wiki 42.1, code 12.7) and **every baseline was re-measured**.
- **Proxy + GPTQ** (`calib.py`): one FP pass over the calibration windows; for each of the 112 matrices and 9 options (S2.0–S3.5, N3.0–N5.0, I4) the relative output error; the GPTQ Hessian of each matrix input; then GPTQ for all 112 matrices (numpy, same group scales, damp 0.01).
- **Study** (`study.py`): 7 uniform baselines; **28 measured block probes** (4-layer block × group at {4,skip} 2 b, KL on H0); KL model pred = c[block, group] × proxy; exact 2-D knapsack over 112 matrices at B = 2.5 / 3.0 / 3.5 (no cap) and 3.0 with a 5 b/w cap; the Run-6 per-type plans as comparators; 4 GPTQ runs.
- **Fix tests** (`fix.py`): F1 family-corrected KL model; F2 low-bit floor; F1 + F2.
- Charts `charts.py`, tables `tables.py` → `tables.md`. Figures: `tools/runs/r7_fig1.py` (R7.1, F3) and `tools/solid_v2/s3_engine_f6.py` (S3 v2, F6).

## 3. Results

### 3.1 Main table (RTN quantiser)
| Config | fetched b/w | stored b/w | KL H0 (fit) | KL H1 (held-out) | KL code | top-1 wiki | PPL wiki | PPL code |
|---|---|---|---|---|---|---|---|---|
| FP | 16 | 16 | 0 | 0 | 0 | 100 % | 42.1 | 12.66 |
| dense INT4 | 4.00 | 4.00 | 0.450 | 0.469 | 0.357 | 62.8 % | 57.9 | 17.71 |
| uniform {4,skip} 2.5 | 2.50 | 4.00 | 0.654 | 0.682 | 0.585 | 58.2 % | 72.8 | 21.91 |
| per-type plan 2.5 (Run 6 plan) | 2.47 | 5.87 | 0.620 | 0.645 | 0.566 | 59.7 % | 65.9 | 21.90 |
| **per-layer plan 2.5** | 2.50 | 5.78 | 0.499 | **0.544** | **0.410** | 61.1 % | 61.6 | 18.02 |
| uniform {4,skip} 3.0 | 3.00 | 4.00 | 0.513 | 0.541 | 0.403 | 60.0 % | 61.3 | 18.30 |
| **uniform nested N3.0** | 3.00 | 8.00 | 0.240 | **0.255** | 0.239 | 74.5 % | 46.4 | 15.93 |
| per-layer plan 3.0 (no floor) | 3.00 | 7.28 | 0.275 | 0.332 | 0.215 | 70.4 % | 50.2 | 15.04 |
| per-layer 3.0, family-corrected (F1) | 3.00 | 7.55 | 0.273 | 0.275 | 0.233 | 71.6 % | 48.7 | 15.51 |
| per-layer 3.0 + floor (F2) = N3.0 | 3.00 | 8.00 | 0.240 | 0.255 | 0.239 | 74.5 % | 46.4 | 15.93 |
| per-type plan 3.0, cap 5 (Run 6 plan) | 3.00 | 4.80 | 0.476 | 0.452 | 0.347 | 66.1 % | 54.7 | 17.09 |
| per-layer plan 3.0, cap 5 | 3.00 | 5.00 | 0.393 | 0.472 | 0.334 | 63.0 % | 55.3 | 16.27 |
| uniform {4,skip} 3.5 | 3.50 | 4.00 | 0.451 | 0.469 | 0.376 | 64.8 % | 58.0 | 17.15 |
| uniform nested N3.5 | 3.50 | 8.00 | 0.158 | 0.180 | 0.134 | 77.3 % | 43.3 | 14.28 |
| per-layer plan 3.5 (no floor) | 3.50 | 7.91 | 0.172 | 0.201 | 0.160 | 76.1 % | 46.4 | 14.29 |
| **per-layer 3.5 + floor (F2)** | 3.50 | 8.00 | 0.158 | **0.168** | **0.125** | 77.1 % | 44.3 | 14.36 |
| uniform nested N4.0 | 4.00 | 8.00 | 0.105 | 0.135 | 0.093 | 80.9 % | 43.1 | 13.84 |

![](../../sim/2026-12-06_run7_qwen3_perlayer/R7_3_kl_vs_bits.png)

Key deltas (KL; from `tables.md`):

| Comparison | held-out H1 | code |
|---|---|---|
| per-layer 2.5 vs uniform S2.5 | −20.2 % | −29.9 % |
| per-layer 2.5 vs per-type 2.5 | −15.7 % | −27.6 % |
| per-layer 3.0 (no floor) vs N3.0 | +30.0 % | −10.0 % |
| per-layer 3.5 (no floor) vs N3.5 | +11.8 % | +19.6 % |
| per-layer 3.5 + floor vs N3.5 | −6.4 % | −6.1 % |
| per-layer cap 5 vs per-type cap 5 | +4.3 % | −4.0 % |

Same ranking as Run 6 on the new windows: nested N3.0 halves dense-INT4 KL (0.255 vs 0.469 held-out) at 25 % fewer fetched bytes.

### 3.2 Where the sensitivity is
![](../../sim/2026-12-06_run7_qwen3_perlayer/R7_4_layer_sensitivity.png)
- Measured block probes (lower plot): the first block (L0–3, qkv 0.115, gate;up 0.120) and the last block's gate;up (0.110) are 3–5× more sensitive than the middle blocks (0.02–0.04). o is the least sensitive everywhere (0.003–0.033).
- The calibration proxy (upper plot) is almost flat: its highest values are o in layers 7–17, which the probes contradict. **The local output error does not predict end-to-end damage; the probes carry the information.** This matches arXiv 2609.34866 (a matrix's role and position matter more than local sensitivity estimates).

### 3.3 Why the first per-layer plans lost at B ≥ 3, and the fix
![](../../sim/2026-12-06_run7_qwen3_perlayer/R7_2_layer_plans.png)
- The 3.0 b/w plan put 23 matrices at S2.0 (17 o, 6 down) (50 % column skip) and spent the bytes on N3.5–N4.0 elsewhere. The additive KL model under-predicts such plans by ×1.12–1.22 (uniform points are within ×0.87–1.08): heavy skipping in many matrices compounds.
- **F1** (scale the S and N families by their measured/predicted ratios) still kept S2.0 matrices: +7.9 % vs N3.0 held-out.
- **F2 (low-bit floor)** fixes it: at 3.0 b/w the knapsack returns uniform N3.0; at 3.5 b/w it gives the −6 % plan (edge layers N4.0–N5.0, middle N3.0). The floor matches the "low-bit cliff" reported in arXiv 2609.34866.
- Caveat: at 3.5 b/w the gain shows on H1 and code but not on the fit half H0 (0.158 both). With 4 windows per half this is small and needs the full WikiText-2 to confirm.

![](../../sim/2026-12-06_run7_qwen3_perlayer/R7_5_pred_vs_meas.png)

### 3.4 GPTQ-rounded planes
| Config | KL H0 | KL H1 | KL code | PPL wiki | PPL code |
|---|---|---|---|---|---|
| dense INT4, RTN | 0.450 | 0.469 | 0.357 | 57.9 | 17.71 |
| dense INT4, GPTQ | 0.230 | 0.291 | 0.656 | 50.0 | 22.92 |
| {4,skip} 3.0, RTN | 0.513 | 0.541 | 0.403 | 61.3 | 18.30 |
| {4,skip} 3.0, GPTQ | 0.296 | 0.361 | 0.704 | 53.3 | 23.98 |
| nested N3.0, RTN | 0.240 | 0.255 | 0.239 | 46.4 | 15.93 |
| nested N3.0, GPTQ t + residual r | 0.360 | 0.405 | 0.433 | 57.5 | 19.88 |
| per-layer 3.0 plan, GPTQ | 0.329 | 0.359 | 0.374 | 53.4 | 17.71 |

| Group | t changed by GPTQ | residual r clipped |
|---|---|---|
| qkv | 24.9 % | 25.0 % |
| o | 27.2 % | 27.4 % |
| gate;up | 22.3 % | 22.5 % |
| down | 30.7 % | 30.9 % |

- GPTQ helps 4-bit planes on in-domain text but overfits the 2 048 calibration tokens (code KL +84 %).
- The nested residual assumes t = round(w/s), so |w/s − t| ≤ ½. Every t that GPTQ moves breaks that, and r clips. **Nested mode needs RTN t (or a residual-aware GPTQ).**
- Fairness note for the thesis: even against GPTQ dense INT4, RTN nested N3.0 is better (H1 0.255 vs 0.291; code 0.239 vs 0.656) at 3 vs 4 b/w.

### 3.5 Caveats
- Small evaluation set: 12 windows × 111 scored positions; the halves differ (FP PPL H0 35.5, H1 49.8).
- Only the first 131 KB of WikiText-2 test; calibration text is wiki only.
- GPTQ uses FP-input Hessians from 2 048 tokens (the usual set-up uses ≈ 260 k tokens); its numbers are a lower bound on what GPTQ can do in-domain.
- LM head FP. Fetched bits count the layers only.

## 4. Design changes (A3 edited: version line, §1, §4, §6 title, §8, §9, §11, §12; project and repo `docs/`)
1. **Allocator (§8):** sensitivity from measured block probes (the proxy is only a within-block shape); **low-bit floor:** at B ≥ 3, no matrix uses M0 below 3 b/w; **keep the uniform or per-type plan unless the per-layer plan wins on held-out data.** Results: 3.0 b/w → uniform N3.0; 3.5 b/w → per-layer (−6 %); ≤ 2.5 b/w → per-layer (−20 %); 5 b/w cap → per-type.
2. **Quantiser (§8, §4):** M1 matrices use RTN t. GPTQ only for M0/M3 matrices, and only with a calibration set covering the deployment domains. Residual-aware GPTQ added to the backlog.
3. **Prior art (§1):** StrataFlux (arXiv 2611.08363) does selective per-channel residual refinement fetched from a slower memory tier on GPUs. C1 + C2 must be framed against it: BitSieve's choice is budget-exact per token, made in near-memory hardware, with deterministic bytes.
4. No datapath change. The descriptor already carries per-matrix {mode, N_hi/d, N_any/d}, which covers N3.0–N5.0 per layer.

## 5. New in this run (papers)
- **From Attention Sensitivity to Layer Role: Revisiting Mixed-Precision Quantization of Transformers** (HosseinpourFardi, Alihadi, Babaei, Hosseini, Weller, 2026): https://arxiv.org/abs/2609.34866. On Mistral-7B a fixed role rule (gate/up +1 bit, down −1) beats Hessian-trace allocation, and a 2-bit block causes a "low-bit cliff" that a 3-bit floor removes. Our Qwen3 data shows the same two effects; it is the reference for the floor rule.
- **StrataFlux: Memory-Hierarchy-Native Low-Bit LLM Inference** (Hyun, Zhao, Seo, Abdelfattah, 2026): https://arxiv.org/abs/2611.08363. A low-bit base stays in GPU memory and residual refinement bits per input channel are fetched selectively from host RAM/SSD (2-bit Llama-3.1-8B PPL 9.46 → 8.40 at 95 % throughput). The closest system-level prior art to C1 + C2; it must be in the related-work table.
- **BS-Spec: BFP-Based Bit-Sharing for Self-Speculative LLM Decoding** (Kim et al., KAIST/POSTECH, 2026): https://arxiv.org/abs/2610.22877. The draft model reads only the high bits of the same weights (bit-sharing), with a bit-serial LUT accelerator (28 nm), up to 1.9× over autoregressive decoding. Idea for BitSieve: an N0-only or low-B pass as a draft, verified with the nested plan.
- **MXSens: Sensitivity-Aware Mixed-Precision Quantization** (Harma et al., EPFL / Google DeepMind): https://arxiv.org/abs/2607.17733. Column-level precision from the Hessian diagonal (top 32 columns 8-bit) plus layer-level scaling from final-output error. A static analogue of our hi-column tier; supports column-granular N1 storage.
- **LieQ: Layer-wise Information Effectiveness for PTQ in Small Language Models** (Xiao et al., HKU, 2025): https://arxiv.org/abs/2508.03332. Layer-level 4-bit/2-bit allocation for small models (Qwen3-4B at 2.05 b keeps 95.9 % of FP16 accuracy). Another small-model allocation baseline; it uses removal-based layer scores, close to our block probes.
- **MoBiQuant: Mixture-of-Bits Quantization for Token-Adaptive Any-Precision LLM** (Wang et al., NeurIPS 2026): https://neurips.cc/virtual/2026/poster/152455. A learned router picks the precision per token over recursive residual quantisation. Token-adaptive like BitSieve, but per token rather than per column, and it needs training.

<!-- FIGURES -->

## 6. What I need from Khalid
- **Repository access for the scheduled runs (still blocked).** The push was refused again: the git proxy says `khalod55tat-dev/my-fyp` is not in this scheduled task's authorised repository set, and a run cannot add it. Fix: in a new claude.ai chat, ask Claude to add the repo (and any other repo the runs need) and to replace this scheduled task with a new one created in that chat. This run's commit (which also restores Run 6's `model/qwen3np.py`) is attached as `BitSieve_Run7_commit.bundle`; apply with `git pull BitSieve_Run7_commit.bundle main`. Please also push Run 6's bundle, which holds the Run 6 sim folder and the S1 v2 figure.
- **Full WikiText-2 raw test split** as a release asset. Run 7's 3.5 b/w gain is small, and the halves differ; more text is needed to confirm it.
- **Decision to confirm:** the thesis claims RTN nested planes (not GPTQ) because the residual nibble needs RTN t. Comparing with GPTQ INT4 is still favourable (§3.4).
- Still open: Vivado version; SD card with the KV260 kit.

## 7. Next steps
- **Run 8: golden test-vector generator** (backlog item 2) for every RTL block, from `model/golden/bitsieve_model.py` and A3, with $readmemh-style files.
- Then the cycle-level KV260 model (item 3) and the LM-head study (item 4).
- Qwen3 left-overs (backlog): full WikiText-2 rerun, mixed-domain calibration, residual-aware GPTQ, a small downstream task check.
- Solid-set redraw: **S7 lane → F6 + worked example** next.

## 8. Sources
- Layer role vs sensitivity: https://arxiv.org/abs/2609.34866
- StrataFlux: https://arxiv.org/abs/2611.08363
- BS-Spec: https://arxiv.org/abs/2610.22877
- MXSens: https://arxiv.org/abs/2607.17733
- LieQ: https://arxiv.org/abs/2508.03332
- MoBiQuant: https://neurips.cc/virtual/2026/poster/152455
- GPTQ (Frantar et al., 2022): https://arxiv.org/abs/2210.17323
- Qwen3 quantisation study: https://arxiv.org/abs/2505.02214
- WikiText-2 copy used: https://github.com/Nathanw1014/strix-halo-llamacpp/blob/master/tools/prompts/prose-32k-wikitext.txt (dataset: Merity et al., https://arxiv.org/abs/1609.07843)
- Qwen3-0.6B weights: https://github.com/khalod55tat-dev/my-fyp/releases/tag/Qwen3-0.6B
