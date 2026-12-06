# BitSieve · Week 1 digest (29 Nov – 5 Dec 2026)

Khalid Ahmed Elzubair Ahmed · FYP2, UTM · supervisor Dr Arnidza Ramli · prepared by the research runs (Run 6, Saturday PM)

Labels: **[meas]** measured in software on real weights (simulated datapath) · **[sim]** simulated (Ramulator 2.1) · **[est]** estimate.

## 1. The week in five lines
- The **architecture is frozen as A3.1** with the **KV260 as the main board** (4 AXI HP ports, 4 replay slices, PL at 250 MHz); the A7-Lite stays for bring-up. RTL starts about 12 Dec.
- **DRAM time follows bytes.** On DDR3 ×16 every BitSieve mode streams at 96.3 % of peak; on DDR4 ×64 sparsity costs 2–10 % of bandwidth (2 b/w → 1.90×) [sim, Run 3].
- **Residual-nested {8,4,skip} is the key format.** On GPT-2 it beats dense INT4 3× at equal bytes [meas, Day 2]; on **Qwen3-0.6B it halves the KL of dense INT4 while fetching 25 % fewer bytes** (3.0 b/w) [meas, Run 6].
- **Per-matrix byte budgets** cut KL by 15–27 % at equal bytes on GPT-2, and the plan does not overfit (held-out = in-sample) [meas, Runs 4–5].
- **Prior art narrowed C1.** GRINQH (NeurIPS 2026), SpAx and BitNest cover parts of the idea; our claim is now the *budget-exact, per-column, per-token choice in near-memory hardware* over a bit-plane layout.

## 2. Findings by run
| Run | Topic | Key result |
|---|---|---|
| Day 1 (29 Nov) | GPT-2 accuracy of budget-exact tiering | The original midpoint 2-bit tier is biased (KL 5.08); sign-magnitude INT4 fixes it. {4,skip} beats the 3-tier mix at equal bytes [meas] |
| Day 2 (30 Nov) | Tier sets at equal bytes | Nested {8,4,skip} wins for B ≥ 3 (KL 0.037 at 4 b vs INT4 0.115); {4,skip} wins below 2.5 b; {4,2,skip} never wins [meas] |
| Run 3 (4 Dec) | Ramulator 2.1 with real burst plans | DDR3 ×16: time = bytes (96.3 %). DDR4 ×64: 2 b → 1.90×, 1 b → 3.57×. Θ = 0 default, N1 in a separate region [sim] |
| Run 4 (5 Dec) | Per-matrix budgets (knapsack) | −27 % KL at 2 b, −15 % at 3 b vs best uniform; 3.0 b plan = INT4 quality (25 % fewer bytes) [meas] |
| Run 5 (5 Dec) | Held-out + storage cap | Held-out gains equal in-sample; under a 5 b/w cap INT4 quality at ≈ 3.1 b; skip-only cannot beat INT4 at the INT4 footprint [meas] |
| A3.1 (5 Dec) | KV260 platform estimate | Qwen3-0.6B weight streaming: 42 tok/s dense INT4 (INT8 LM head) → 58 tok/s BitSieve 2 b → 81 tok/s with a 4-b LM head [est] |
| Run 6 (5 Dec) | **First Qwen3-0.6B validation** | see §3 |

## 3. Run 6 headline (Qwen3-0.6B, real weights)
- **Nested {8,4,skip} at 3.0 b/w halves the KL of dense INT4** (0.216 vs 0.437; WikiText-2 PPL 38.4 vs 48.5, FP 32.5) with 25 % fewer fetched bytes [meas, real Qwen3-0.6B weights].
- **{4,skip} alone buys only 12.5 %** on Qwen3 (3.5 b/w ≈ INT4) and **breaks at 2 b/w** (PPL 143). So the A3 §9 rows at B = 2 are a bandwidth ceiling, not a usable operating point; the thesis operating point moves to ≈ 3 b/w nested.
- gate;up is the most sensitive group; **down tolerates 25 % column skipping for free**. The hardware scan equals exact top-k; WINA does not help.
- Under the 5 b/w storage cap (A7-Lite), the per-type plan reaches INT4 quality at 3.0 b/w, −15 % KL held-out and −18 % on code vs uniform.

## 4. Design decisions taken this week
1. INT4 **sign-magnitude** planes P0 = {sign, m2}, P1 = {m1, m0}; a 4-entry operand table replaces the fold unit (Day 1).
2. **Nested residual INT8** mode M1 (N0 = INT4, N1 = residual nibble in a *separate* region); {4,2,skip} kept only for comparison (Day 2, Run 3).
3. **Θ = 0** by default, C = 256 B, bank-group-interleaving address map; the dense baseline uses its best map too (Run 3).
4. **Per-matrix descriptors** {mode, N_hi/d, N_any/d} written by an offline allocator: probe → exact 2-D knapsack (fetch ≤ B, storage ≤ cap) → held-out validation (Runs 4–5).
5. **KV260 main board:** 4 slices with dynamic group dispatch, front-end overlapped with replay, VU 64–128 MAC/cycle, no storage cap (A3.1).
6. Run 6: see the Run-6 report (design changes section).

## 5. Open questions for Dr Arnidza
1. **Novelty wording (C1).** Is "budget-exact, per-column, per-token precision choice made in near-memory hardware, with deterministic bytes per token" a sufficient thesis contribution, given GRINQH (GPU, threshold-based), SpAx (3 tiers by |x|) and BitNest (same nested format)?
2. **Platform framing.** With the KV260, the engine sits in the PL next to the PS DDR controller (AXI HP ports), not inside a memory device. Is "near-memory" acceptable wording, or should the thesis say "memory-side streaming engine"?
3. **Baseline fairness.** Qwen3-0.6B loses a lot under round-to-nearest INT4 (PPL ×1.5 in Run 6, in line with the Qwen3 quantisation study). Should the dense baseline be GPTQ/AWQ INT4 (stronger), and BitSieve's N0 planes use the same quantiser?
4. **Evaluation metric.** KL + top-1 + perplexity so far. Is a small downstream task set (e.g. a few lm-eval tasks) expected for FYP2, given that perplexity can understate damage?
5. **ASIC scope.** Is the Synopsys DC area/power step still required now that the KV260 is the main platform, or can it be reduced to an area estimate?

## 6. Paper list (all cited this week)

**Closest prior art (C1/C2 novelty)**

- **Any-Precision LLM** (Park, Hyun, Cho et al.): https://arxiv.org/abs/2402.10517, code https://github.com/SNU-ARC/any-precision-llm. Bit-plane overlay of 3…n-bit models; prior art for bit-plane storage (per model/request, not per column per token).
- **BitNest** (Yang et al., 2026): https://arxiv.org/abs/2610.02800. Same nested residual INT8 with separate planes; must be cited for the format.
- **CXL-NDP** (Xie et al., 2025): https://arxiv.org/abs/2509.03377. Precision-scalable bit-plane regions in a CXL memory controller.
- **Compression-Aware Memory Controller** (Xie, Haq, Ma et al.): https://arxiv.org/abs/2503.18869. Bit-level weight access in the memory controller; possible overlap.
- **GRINQH, full read:** https://arxiv.org/abs/2606.23419 · https://neurips.cc/virtual/2026/poster/154466. Levels {0,2,4,6,8} b, static percentile thresholds, skip ≤ 30 %, MSB-first planes, b_max storage, φ midpoint + zero-point rebuild; 1.28× over MARLIN-4b on an RTX 4090; effective bits drift 2.01–2.22 b for a 2 b target; precision mix "not optimized".
- **Matryoshka Quantization** (Nair, Datta, Dean et al., ICML 2025): https://arxiv.org/abs/2502.06786. Nested int2 ⊂ int4 ⊂ int8 via co-training; closest prior art to the nested format. Ours is training-free and residual-based, chosen per column per token.
- **SpAx** (Kim, Durvasula, Vijaykumar, 2026): https://arxiv.org/abs/2610.02598. Three tiers per column by |x|; closest prior art to C1 at the time; also a strong baseline.

**Activation sparsity and dynamic precision**

- **AutoEMatic**: https://arxiv.org/abs/2611.10165. Runtime per-layer precision from token entropy; refinement offsets stored separately.
- **FlexQuant** (Liu, Wang, Xia et al.): https://arxiv.org/abs/2506.12024. Per-token, layer-wise dynamic precision; 1.3×.
- **R-Sparse** (Zhang, Liu, Tian et al., ICLR 2025): https://arxiv.org/abs/2504.19449. Channel sparsity plus low-rank components; idea: low-rank compensation for the skipped columns.
- **TEAL** (Liu, Ponnusamy, Cai et al., ICLR 2025): https://arxiv.org/abs/2408.14690. 40–50 % activation sparsity; 1.53× / 1.8× decode speed-up. Main software baseline.
- **TopK-Guided** (Agarwalla, Lin; NeurIPS 2026): https://neurips.cc/virtual/2026/156971. Per-block sparsity budgets plus a bounded per-token budget.
- **WINA** (Chen, Zhao, Ko et al., ICLR 2026): https://arxiv.org/abs/2505.19427. Selects by |x|·‖W col‖; tested today: no gain on GPT-2.
- **WiSparse** (arXiv 2602.14452): https://arxiv.org/abs/2602.14452. Per-block sparsity search under a global budget.
- **Prox** (Liu, Chen et al., 2026): https://arxiv.org/abs/2607.27591. Proxy-selected FFN channel sparsity on Qwen3; supports skipping down's input (Run 6).

**Bit allocation (allocator, C3)**

- **GAMMA** (global bit allocation): https://arxiv.org/abs/2605.18475. Allocations stable across calibration sets (cosine 0.991).
- **IMPQ** (arXiv 2509.15455): https://arxiv.org/abs/2509.15455. Inter-layer interaction below 4 bits; explains our additivity error.
- **ScaleBITS** (arXiv 2602.17698): https://arxiv.org/abs/2602.17698. Hardware-aligned bit allocation, accept-if-loss-drops check.
- **SignRoundV2** (Intel): https://arxiv.org/abs/2512.04746. DeltaLoss sensitivity + DP bit allocation; precedent for our allocator.

**Formats and compression**

- **BPDQ**: https://arxiv.org/abs/2602.04163. Bit-plane decomposition with variable grid; possible better N0/N1 format.
- **MCBP** (MICRO 2025): https://arxiv.org/abs/2509.10372. Weight bit-slice sparsity; could compress N1 planes.

**FPGA / KV260 baselines**

- **KV260 LLM decoding at 84.5 % bandwidth** (Li et al., 2025): https://arxiv.org/abs/2502.10659. Dense INT4 baseline to beat on the KV260.
- **SkipOPU** (He, Zhao, Shen et al.): https://arxiv.org/abs/2603.14785. FPGA LLM overlay that skips compute dynamically.
- **TeLLMe v2** (arXiv 2510.15926): https://arxiv.org/abs/2510.15926. KV260 ternary decode baseline (25 tok/s).
- **On-Device Qwen2.5 on the KV260** (Xiang, Fernando, Wang, 2025): https://arxiv.org/abs/2504.17376. Qwen2.5-0.5B AWQ-INT4 on a KV260, 5.1 tok/s (co-sim); same-board, same-size baseline (Run 6).

**Simulation method**

- **Cleaning up the Mess** (Ramulator 2.0 accuracy, 2025): https://arxiv.org/abs/2510.15744. Supports our simulation method.
- **FPGA DDR4 benchmarking** (Galimberti et al., 2025): https://arxiv.org/abs/2501.15582. Calibration source for t_issue.
- **Ramulator 2.1** (Luo et al., 2026): https://arxiv.org/abs/2606.13844 · repo https://github.com/CMU-SAFARI/ramulator2 · Ramulator 2.0: https://arxiv.org/abs/2308.11030

**Evaluation and model behaviour**

- **An Empirical Study of Qwen3 Quantization** (Zheng et al., 2025): https://arxiv.org/abs/2505.02214. Qwen3 is unusually sensitive at ≤ 4 bits; explains the weak RTN INT4 baseline (Run 6).
- **Perplexity Ranks Activation Quantisers but Understates What They Remove** (Sathyanarayanan, Xu, 2026): https://arxiv.org/abs/2609.23125. Why we report KL/top-1 and should add a downstream check (Run 6).

## 7. All diagrams of the week
Each figure is on its own page below, with its reference format where it has one. The solid set S1–S10 (first style) is included for completeness; it is being redrawn in formats F1–F6 (S1 v2 done in Run 6).

<!-- FIGURES -->
