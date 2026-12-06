# BitSieve Run 6 · 2026-12-05 · PM

**Topic:** first validation on a modern model, Qwen3-0.6B (part 1 of backlog item 1): tier sets, nested INT8, selectors, per-type allocation with the storage cap, real text (WikiText-2) and a domain-shift set (code).

Labels: **[meas]** measured in software on real weights with the simulated BitSieve datapath · **[est]** estimate. Every number below is [meas] on **real Qwen3-0.6B weights** unless marked.

## 1. Summary
- **Nested {8,4,skip} is even more important on Qwen3 than on GPT-2.** At 3.0 b/w it halves the KL of dense INT4 (0.216 vs 0.437) while fetching 25 % fewer bytes; WikiText-2 perplexity 38.4 vs 48.5 (FP 32.5). At 4.0 b/w the KL is 4.5× lower than INT4.
- **{4,skip} alone only buys 12.5 % on Qwen3** (3.5 b/w ≈ INT4 quality, KL 0.441 vs 0.437). At 2.0 b/w it breaks (KL 1.57, PPL 143). **This contradicts the A3 §9 performance rows at B = 2**: on Qwen3 the usable operating point is about 3 b/w with the nested mode.
- **Per-group sensitivity changes with the model:** on Qwen3, gate;up is the most sensitive group and **down tolerates 25 % column skipping for free** (S3.0 = I4 = 0.11). On GPT-2, down was the most sensitive.
- **The hardware log-bin scan equals exact top-k** (KL 1.57 vs 1.59 at 2 b/w); **WINA gives no gain** on SwiGLU either (1.63). {4,2,skip} loses again.
- **Allocation holds out of sample and across domains:** the per-type plan under a 5 b/w storage cap beats the best uniform format by 15 % on held-out wiki text and 18 % on code, and **reaches INT4 quality at 3.0 b/w** (the A7-Lite case). The additive KL model predicts joint KL within 9 %.

## 2. What I did
- **Qwen3 numpy model** `model/qwen3np.py`: BF16 safetensors → fp32; RMSNorm, per-head q/k-norm, RoPE (θ = 10⁶), GQA (16 q / 8 kv heads × 128), SwiGLU, tied LM head. Input groups are stacked as A3 §5 packs them (qkv 1024→4096, o 2048→1024, gate;up 1024→6144, down 3072→1024). Checks (`sim/2026-12-05_run6_qwen3_validation/sanity.json`): `lm_head.weight` equals the embedding (tied, as the config says); greedy "The capital of France is" → "Paris. The capital of Italy is Rome."; FP PPL 32.5 (wiki, 128-token context) and 7.0 (code).
- **Text** (`prep_data.py`, `data_info.json`): 8 × 128-token windows of the **WikiText-2 raw test split** (only its first ≈ 131 KB: a public GitHub copy, because Hugging Face is blocked and the release upload is pending), split into fit half H0 and held-out half H1; plus 4 windows of **numpy Python source** as a domain-shift set.
- **Study** `qwen3_study.py` (same rules as the GPT-2 runs: INT8 per-token activations, G = 128, INT4 sign-magnitude + residual nibble, hardware Ckt-1 scan, LM head FP):
  - Phase U: 12 uniform configurations on all 112 matrices.
  - Phase A: 20 isolated runs (one group type × 5 formats).
  - Phase J: per-type plans from the exact 2-D knapsack (fetch ≤ B, storage ≤ cap) fitted on H0, scored on H1 and code.
  - 36 forward passes over 12 windows, ≈ 55 min on 2 CPUs.
- Charts `charts.py`, tables `tables.py`. Figures: `tools/runs/r6_fig1.py` (R6.1, F3) and `tools/solid_v2/s1_soc_f6.py` (S1 v2, F6).
- Repo backfill: the Day-2 … Run-5 scripts are now in `model/runs/` and `tools/runs/`, and the week's diagrams in `diagrams/daily/` (.drawio + .png).

## 3. Results

### 3.1 Uniform formats (every input group at one format)
| Config | fetched b/w | stored b/w | KL wiki | KL H0 | KL H1 | KL code | top-1 wiki | PPL wiki | PPL code |
|---|---|---|---|---|---|---|---|---|---|
| FP (BF16 weights, FP activations) | 16 | 16 | 0 | 0 | 0 | 0 | 100 % | 32.54 | 7.03 |
| A8 (FP weights, INT8 activations) | 16 | 16 | 0.028 | 0.029 | 0.026 | 0.022 | 90.2 % | 33.96 | 7.14 |
| Dense INT4 (I4) | 4 | 4 | 0.437 | 0.420 | 0.453 | 0.336 | 64.3 % | 48.53 | 9.77 |
| {4,skip} S2.0 | 2 | 4 | 1.570 | 1.120 | 2.021 | 0.821 | 44.7 % | 143.20 | 16.30 |
| {4,skip} S2.5 | 2.5 | 4 | 0.624 | 0.623 | 0.625 | 0.473 | 58.7 % | 58.40 | 10.64 |
| {4,skip} S3.0 | 3 | 4 | 0.493 | 0.484 | 0.501 | 0.376 | 64.6 % | 51.20 | 9.85 |
| {4,skip} S3.5 | 3.5 | 4 | 0.441 | 0.439 | 0.444 | 0.340 | 65.8 % | 49.66 | 9.77 |
| **nested N3.0** (r = 0.05) | 3 | 8 | **0.216** | 0.221 | 0.210 | 0.170 | 75.9 % | 38.44 | 8.10 |
| nested N3.5 (r = 0.1) | 3.5 | 8 | 0.138 | 0.142 | 0.133 | 0.111 | 78.8 % | 35.78 | 7.85 |
| nested N4.0 (r = 0.15) | 4 | 8 | 0.098 | 0.105 | 0.092 | 0.071 | 82.3 % | 35.49 | 7.54 |
| {4,2,skip} r = 0.5 | 3 | 4 | 0.756 | 0.707 | 0.805 | 0.532 | 57.1 % | 64.54 | 12.60 |
| S2.0, exact top-k by \|x\| | 2 | 4 | 1.589 | 1.053 | 2.124 | 0.731 | 43.8 % | 136.48 | 15.27 |
| S2.0, WINA \|x\|·‖W_j‖ | 2 | 4 | 1.628 | 1.156 | 2.100 | 0.869 | 42.9 % | 149.68 | 16.93 |

![](../../sim/2026-12-05_run6_qwen3_validation/R6_2_uniform_formats.png)

Compared with GPT-2 (Day 2), Qwen3 is about 4× more sensitive to RTN INT4 (KL 0.437 vs 0.115). This agrees with the Qwen3 quantisation study (arXiv 2505.02214: per-channel RTN INT4 takes Qwen3-0.6B from PPL 20.9 to 37.5). The nested mode's gain over INT4 grows accordingly.

### 3.2 Which input group is sensitive (one group type quantised, others FP; KL wiki)
| Group (all 28 layers) | {4,skip} 2.0 b | {4,skip} 3.0 b | nested 3.0 b | INT4 4.0 b | nested 4.0 b |
|---|---|---|---|---|---|
| qkv (27 % of layer bytes) | 0.297 | 0.157 | 0.061 | 0.139 | 0.029 |
| o (13 %) | 0.072 | 0.043 | 0.024 | 0.041 | 0.009 |
| gate;up (40 %) | 0.421 | 0.170 | 0.103 | 0.140 | 0.047 |
| down (20 %) | 0.167 | 0.108 | 0.038 | 0.109 | 0.020 |

- **down** at {4,skip} 3.0 b equals its INT4 KL (0.108 vs 0.109): the SwiGLU product is sparse enough that 25 % of down's input columns can be skipped at no cost. This matches TEAL and Prox, which find the FFN intermediate the most skippable.
- **gate;up** carries the most error per group at every format; **o** is the least sensitive (as on GPT-2).

### 3.3 Per-type allocation, held-out and domain shift
| Budget | Plan (qkv, o, gate;up, down) | fetched | stored | predicted KL (H0) | KL H0 | KL H1 (held-out) | KL code (shift) |
|---|---|---|---|---|---|---|---|
| B ≤ 2.5, no cap | N3.0, S2.0, S2.0, N3.0 | 2.47 | 5.87 | 0.596 | 0.606 | 0.571 | 0.444 |
| B ≤ 3.0, no cap | N3.0 everywhere | 3.00 | 8.00 | 0.240 | 0.221 | 0.210 | 0.170 |
| B ≤ 3.5, no cap | N3.0, N3.0, N4.0, N3.0 | 3.40 | 8.00 | 0.176 | 0.165 | 0.154 | 0.118 |
| B ≤ 3.0, cap 5 b/w | S3.0, S3.0, S3.0, N3.0 | 3.00 | 4.80 | 0.421 | 0.440 | 0.427 | 0.306 |

![](../../sim/2026-12-05_run6_qwen3_validation/R6_4_allocation.png)

- **5 b/w cap (A7-Lite), 3.0 b/w:** −15 % held-out and −18 % on code vs uniform {4,skip} 3.0; KL 0.427 vs dense INT4 0.453 (held-out). **INT4 quality at 25 % fewer bytes within a 4.8 b/w footprint.**
- **2.5 b/w:** −9 % held-out, −6 % on code vs uniform {4,skip} 2.5, but still worse than INT4.
- **3.5 b/w:** the plan is 15 % *worse* than uniform N3.5. This is an artefact of the reduced menu (N3.5 was left out of phase A to fit the run time), so the plan used only 3.40 b. The next run uses the full menu and per-layer probes.
- The allocator does not overfit: the H1 and code results rank the plans the same way as H0.

### 3.4 Caveats
- A small evaluation set: 12 windows, 1 332 scored positions, 128-token context. The two wiki halves differ at 2 b/w (KL 1.12 vs 2.02).
- Only the first 131 KB of WikiText-2 test (a public copy); the full split is still pending.
- RTN quantiser with max scaling; GPTQ-style rounding would lift every 4-bit point (dense INT4 and BitSieve alike) and needs no hardware change.
- LM head kept FP. Per-type, not per-layer, allocation.

## 4. Design changes
1. **A3 §9 is corrected (plain statement): the B = 2 rows are not quality-feasible on Qwen3-0.6B.** {4,skip} at 2 b/w gives PPL 143 vs 48.5 for INT4. The thesis operating points become:
   - KV260: **nested M1 at B ≈ 3 b/w** (KL half of INT4; ≈ 48.7 tok/s vs 42.1 dense INT4 [est, A3 §9 table]), or B = 3.5 for near-A8 quality;
   - A7-Lite: per-type plan under a 5 b/w cap at 3.0 b/w (INT4 quality).
   - The B = 2 rows stay in the table as the bandwidth ceiling, labelled "not quality-feasible on Qwen3 with RTN".
2. **Mode use (A3 §4):** on Qwen3, M1 nested is the default for every group at B ≥ 3. M0 {4,skip} is used only where the allocator picks it (o, gate;up at ≤ 2.5 b; everything under a storage cap). Down tolerates 25 % skipping, so it is the first group for M0 when bytes are short.
3. **Toolflow (A3 §8):** the quantiser becomes a pluggable step (RTN today; GPTQ-style rounding of the INT4 and residual planes to be evaluated). No hardware change.
4. **Fixes tested:** per-type allocation under the cap (−15 %, works); allocation at 2.5 b/w (−9 %, not enough). **Next:** per-layer probes + the full menu (Run 7), GPTQ rounding, and the LM-head study (the tied head is 41 % of the bytes at INT8).
5. No datapath change.

## 5. New in this run (papers)
- **An Empirical Study of Qwen3 Quantization** (Zheng, Li, Chu et al., 2025): https://arxiv.org/abs/2505.02214. Qwen3 degrades more than LLaMA-3 at ≤ 4 bits, and W4A8 is much worse than weight-only. Qwen3-0.6B WikiText-2 PPL: FP16 20.9, RTN-4 per-channel 37.5, GPTQ-4 g128 25.3. It explains why our RTN INT4 baseline is weak and argues for GPTQ-rounded planes.
- **On-Device Qwen2.5 on the KV260** (Xiang, Fernando, Wang, SUTD, 2025): https://arxiv.org/abs/2504.17376. Qwen2.5-0.5B, AWQ INT4 (g64), 8×8 PE array in the PL, non-linear ops on the ARM, **5.1 tok/s (co-simulation)**. The closest same-board, same-size baseline; it shows how far a compute-array design is from the bandwidth limit we target (A3 §9 estimates ≈ 42 tok/s for dense INT4 streaming).
- **Prox: training-free FFN activation sparsity** (Liu, Chen et al., 2026): https://arxiv.org/abs/2607.27591. An INT4 proxy of gate/up picks intermediate channels, then exact compute runs only on them (Qwen3 1.7–14B, 40–70 % FFN sparsity, beats TEAL at 60–70 %). Supports our finding that down's input is the most skippable. Idea: a proxy-selected budget for the down group.
- **Perplexity Ranks Activation Quantisers but Understates What They Remove** (Sathyanarayanan, Xu, 2026): https://arxiv.org/abs/2609.23125. Perplexity gets the ranking right but understates knowledge loss (PPL +6–16 % while closed-book QA drops 10–23 %, on Qwen3 models among others). This is why we report KL and top-1 next to PPL; a small downstream check should be added before the thesis claims.

<!-- FIGURES -->

## 6. What I need from Khalid
- **Repository access for the scheduled runs.** The push of this run's commit was refused: the git proxy says `khalod55tat-dev/my-fyp` is not in this scheduled task's authorised repository set. In a new claude.ai chat, ask Claude to add the repo (and any other repo the runs need) and to replace this scheduled task with one created in that chat. Until then, this run's commit is attached as a git bundle (`git pull BitSieve_Run6_commit.bundle main`).
- **WikiText-2 raw (full test split)** as a release asset, so that every run uses the standard set (only 131 KB was reachable today).
- **Decision to confirm:** the thesis operating point moves from "2 b/w, 1.9× speed-up" to "≈ 3 b/w nested, better-than-INT4 quality at 25 % fewer bytes" on Qwen3. Please check that this framing is acceptable before the supervisor meeting (open question 3 in the Week-1 digest).
- Still open: the exact Vivado version, and whether the KV260 kit has an SD card.

## 7. Next steps
- **Run 7:** Qwen3 part 2. Per-layer probes (112 matrices), full option menu (incl. N3.5, S3.5), per-layer plans at 2.5 / 3 / 3.5 b/w uncapped + cap 5; GPTQ-style rounding of the planes as a quick test.
- Then the golden test-vector generator (item 2), the cycle-level KV260 model (item 3) and the LM-head study (item 4).
- Solid-set redraw: **S3 engine → F6** next.

## 8. Sources
- Qwen3 quantisation study: https://arxiv.org/abs/2505.02214
- On-Device Qwen2.5 (KV260): https://arxiv.org/abs/2504.17376
- Prox: https://arxiv.org/abs/2607.27591
- Perplexity understates: https://arxiv.org/abs/2609.23125
- TEAL: https://arxiv.org/abs/2408.14690 · WINA: https://arxiv.org/abs/2505.19427 · GRINQH: https://arxiv.org/abs/2606.23419
- Li et al., KV260 LLM decoding: https://arxiv.org/abs/2502.10659
- WikiText-2 copy used: https://github.com/Nathanw1014/strix-halo-llamacpp/blob/main/tools/prompts/prose-32k-wikitext.txt (original dataset: Merity et al., https://arxiv.org/abs/1609.07843)
- Qwen3-0.6B weights: https://github.com/khalod55tat-dev/my-fyp/releases/tag/Qwen3-0.6B
