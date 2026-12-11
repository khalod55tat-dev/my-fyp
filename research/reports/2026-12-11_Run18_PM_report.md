# BitSieve Run 18 · 2026-12-11 · PM · Gumbel mode on the S2.0 screen + a CRC trace log for the board demo

## Summary
- **Gumbel sampling can use the cheap S2.0 screen too, with K = 128.** Over 142 560 real draws (1 980 positions × 24 draws × T 0.7 / 1.0 / 1.5), the full-vocabulary Gumbel winner sits at rank ≤ 46 in the perturbed S2.0 order (N3.0 ≤ 13). K = 32 misses it in 2 of 47 520 draws per T; K ≥ 64 never does [meas]. A3 Gumbel mode moves from N3.0 + K = 32 to **S2.0 + K = 128**.
- Both head modes now read only the P0/P1 planes in pass 1, so **the KV260 image no longer needs the head's R0/R1 planes (−79 MB)**, and a Gumbel-mode token rises from 57.9 to **62.3 tok/s at ctx 512** [sim].
- **New: a 30-word CRC trace log per token** (CRC-32 of every layer output, of the head's K rows and logits, and the token id) for comparing the KV260 run with the golden model. Of four planted faults, the two that change a layer output are named at the right layer at the first decode step while all 16 generated tokens stay the same; the other two are absorbed by the INT8 quantisers (bit-identical outputs). A token-only check would have missed all four [meas, golden model].
- Golden trace logs for both demo prompts are in the repo (`trace_A.hex`, `trace_B.hex`); the generated text equals Run 16's (A: " located in the city of Paris. …"; B: the Fibonacci body).

## What I did
Code: `sim/2026-12-11_run18_gumbel_s2/` (README has the commands). Diagram: `tools/runs/r18_fig1.py`.
- **E1 `gumbel_s2.py`** (BACKLOG "Gumbel mode with the S2.0 screen"). Everything at spec (Run-17 capture: N3.0 layers + §7.5 VU + K smoothing). For each position and draw, golden segmented-ROM noise (`gn_seg_index`, `gn_scale_csr`, `gn_noise`, `gn_key`) on all 151 936 rows. The reference is the Gumbel-max sample of the full INT8 head with the same noise. The hardware token differs from it exactly when the reference winner ranks ≥ K in the perturbed screen order, so one rank per draw gives P(differ) for every K. The literal golden path (Speck32/64, `gumbel_unit_seg`, `topk_reference`, `vu_gumbel_pick`) was asserted against this rule 36 times. Screens N3.0, S2.5, S2.0. The bulk noise uses numpy PCG64 instead of Speck (Run 14 showed equal statistics).
- **E2 `tracker_gumbel.py`**: golden timed tracker on real Gumbel keys (Speck noise), 8 positions, N3.0 vs S2.0 tile period, K = 32 / 128 / 512.
- **E3 `trace_hash.py`** (BACKLOG idea "output hash", Run 16): the A3 decode path at spec after Run 17 (head S2.0 + K = 512), 16 greedy tokens for prompts A and B, a 30-word log per token. A bit-serial model of the 32-b/cycle CRC unit is checked against zlib. Four planted faults on prompt A (F4 added after F2 turned out to be masked); `mask_check.py` explains the masked ones.

## Results
### E1: Gumbel mode exactness [meas, real weights, every block at spec]
Rank of the full-vocabulary winner in the perturbed screen order (47 520 draws per cell); misses = draws where the hardware token would differ:

| Screen | T | mean rank | p99.9 | max | misses K = 32 | K = 64 | K = 128 | K = 512 |
|---|---|---|---|---|---|---|---|---|
| N3.0 | 0.7 | 0.13 | 4 | 13 | 0 | 0 | 0 | 0 |
| N3.0 | 1.0 | 0.13 | 4 | 11 | 0 | 0 | 0 | 0 |
| N3.0 | 1.5 | 0.12 | 4 | 8 | 0 | 0 | 0 | 0 |
| S2.5 | 0.7 | 0.26 | 8 | 22 | 0 | 0 | 0 | 0 |
| S2.5 | 1.0 | 0.26 | 7 | 31 | 0 | 0 | 0 | 0 |
| S2.5 | 1.5 | 0.23 | 6 | 17 | 0 | 0 | 0 | 0 |
| S2.0 | 0.7 | 0.44 | 15 | **46** | **2** | 0 | 0 | 0 |
| S2.0 | 1.0 | 0.44 | 13 | **40** | **2** | 0 | 0 | 0 |
| S2.0 | 1.5 | 0.42 | 10 | **44** | **2** | 0 | 0 | 0 |

- The reference winner equals the INT8-head argmax in 63 % (T 0.7), 47 % (T 1.0) and 23 % (T 1.5) of draws, so most draws test a non-greedy token.
- The 6 S2.0 misses at K = 32 come from 6 different positions (ranks 33–46).
- 95 % upper bound with no miss: 6.3·10⁻⁵ per T, 2.1·10⁻⁵ pooled over the three T. With Run 14's exact TV of the ROM sampler (seg6 5.3·10⁻⁵ mean, 1.6·10⁻⁴ worst position), TV(hardware, softmax(z/T)) ≤ ≈ 7·10⁻⁵ on average at K = 128. The INT8 head itself is 0.028 from the FP head (Run 13).
- Caveat: P(differ) is a coupled Monte-Carlo bound, not an exact TV; 24 draws per position cannot rule out rarer, deeper winners. K = 128 is 2.8× the deepest winner seen.

### E2: tracker load in Gumbel mode [sim, golden tracker, real keys]
| Screen | T | K | inserts max (mean) | stall cycles max (mean) |
|---|---|---|---|---|
| N3.0 | 1.0 | 32 | 157 (124) | 845 (659) |
| N3.0 | 1.0 | 128 | 607 (491) | 3119 (2556) |
| N3.0 | 1.0 | 512 | 1907 (1645) | 10673 (8860) |
| N3.0 | 0.7 | 32 | 149 (122) | 813 (648) |
| N3.0 | 0.7 | 128 | 588 (466) | 3104 (2525) |
| N3.0 | 0.7 | 512 | 1784 (1567) | 10670 (8740) |
| S2.0 | 1.0 | 32 | 165 (130) | 837 (674) |
| S2.0 | 1.0 | 128 | 632 (508) | 3177 (2571) |
| S2.0 | 1.0 | 512 | 1965 (1703) | 11102 (9140) |
| S2.0 | 0.7 | 32 | 158 (126) | 837 (666) |
| S2.0 | 0.7 | 128 | 611 (482) | 3136 (2536) |
| S2.0 | 0.7 | 512 | 1851 (1625) | 11067 (9029) |

At K = 128 the stalls (≤ 3.2 k cycles, 13 µs) fit inside one S2.0 tile period (4 418 cycles), as in Run 12.

### Speed [sim, Run-17 head_time.json, Run-11 full-token model, nominal DRAM]
| Gumbel mode | pass 1 | tok/s ctx 512 | tok/s ctx 2048 |
|---|---|---|---|
| N3.0 + K = 32 (A3 until now) | 59.8 MB, 3.83 ms | 57.9 | 43.8 |
| **S2.0 + K = 128 (new)** | 40.3 MB, 2.63 ms | **62.3** | **46.2** |

### E3: trace log [meas, golden model]
Golden logs: prompt A " located in the city of Paris. The capital of France is located in the city" (first token 7407, as in Run 16); prompt B "\n    if n == 0:\n        return 0\n    elif n" (16 tokens each, head S2.0 + K = 512). The bit-serial model of the CRC unit equals zlib.crc32 on 300 random words.

| Fault (prompt A, applied at every step) | 16 tokens | first differing trace word | steps whose log differs |
|---|---|---|---|
| F1: +1 LSB on one reduce output (row 100) of layer 13 down | same | **L13 at step 0** | 16 / 16 |
| F2: one VU rmsnorm lane (element 7) one ulp low, layer 5 | same | none | 0 |
| F3: row 3 of layer 20 gate;up off by x₀ | same | none | 0 |
| F4: one VU residual-add lane (element 7) one ulp low, layer 5 | same | **L5 at step 0** | 16 / 16 |

- `mask_check.py` explains F2 and F3: the fault changes one fp32 value (x, qn, kn, x2 in layer 5; y_int, gu, m in layer 20), but the next INT8 quantiser (q8) gives the same vector and scale, so h2 and everything after it are bit-identical. Such faults cannot be seen at a layer output, and they do not change the computation.
- F1 and F4 differences sometimes fade after a few layers (an fp32 residual add absorbs a one-ulp change) and come back at later steps through the KV cache (R18.4). The first differing word is always the faulty layer.
- So the trace finds the first wrong layer from 30 words per token, where comparing tokens would have shown nothing.

## Design changes
A3 edited (version line, §4 M1 row, §5 KV260 head image, §6.6 screen-budget and Gumbel-mode bullets, §7.3 monitor registers + trace log, §7.4 step 7, §11 item 4, §12), in the project and in the repo `docs/`.
- **§6.6 Gumbel mode: S2.0 screen, K = 128** (was N3.0, K = 32). Datapath unchanged; the descriptor fields already allow it.
- **§5: the head's R0/R1 planes leave the KV260 image (−79 MB).** The A7-Lite image keeps them for block refine.
- **§7.3: TRACE_CRC and HEAD_CRC registers + a 30-word per-token trace log**, so the board demo can be checked against `trace_A.hex` / `trace_B.hex` without dumping vectors. Cost [est]: one 32-b CRC unit (≈ 100 LUTs) and 120 B of DRAM per token.
- Rejected: Gumbel mode on S2.0 with K = 32 (misses 4.2·10⁻⁵ of draws).

## New in this run
- **Mussmann, Levy & Ermon, "Fast Amortized Inference and Learning in Log-linear Models with Randomly Perturbed Nearest Neighbor Search" (UAI 2017)**: sampling from a huge softmax by adding Gumbel noise and retrieving the top candidates with an approximate maximum-inner-product search, with accuracy guarantees. This is the principle behind our Gumbel mode (noise + cheap screen + exact re-rank), and the paper to cite for it. https://arxiv.org/abs/1707.03372
- **DiFR: Inference Verification Despite Nondeterminism (Karvonen et al., 2025)**: Token-DiFR checks generated tokens against a seeded reference; Activation-DiFR compares random-projection fingerprints of activations (detects 4-bit quantisation with AUC > 0.999 in 2 tokens). Our engine is bit-exact, so an exact CRC is enough for board vs golden; a DiFR-style fingerprint would be the right tool to measure board vs the FP model. https://arxiv.org/abs/2511.20621
- **EigenAI: Deterministic Inference, Verifiable Results (Alves et al., 2026)**: bit-exact GPU inference (fixed reduction order, no FP atomics) with hashed receipts and re-execution; supports our fixed-order VU sums (§7.5) and the trace-log idea. https://arxiv.org/abs/2602.00182
- **Cankaya, "Bit-Exact AI Inference Verification Without Performance Tradeoffs" (ICML 2026 workshop on Technical AI Governance)**: inference engines are deterministic but not batch-invariant; exact recomputation works if the needed state is recorded. Related-work row for the trace log. https://icml.cc/virtual/2026/78626

## Figures
Figure R18.1 (format F5) and charts R18.2–R18.4 follow, one per page.

<!-- FIGURES -->

## What I need from Khalid
- **Confirm before RTL starts:** Gumbel mode on the S2.0 screen with K = 128 (log2K = 7), and dropping the head's R0/R1 planes from the KV260 image (A3 §5, §6.6). If the thesis demo uses greedy only, Gumbel mode can still stay out of RTL v1.
- **Confirm the trace log for the board demo** (A3 §7.3): two 32-b monitor registers (TRACE_CRC, HEAD_CRC) and 30 words per token in DRAM, compared on the PS with `sim/2026-12-11_run18_gumbel_s2/trace_A.hex`.
- Still open from earlier runs: which simulator (xsim / VCS / Questa) and the exact Vivado version.

## Next steps
- RTL starts about 12 Dec: the first blocks should be the front-end and one replay slice against the Run-8/12 vectors (CI already runs them).
- Week-2 digest on Sat 12 Dec PM.
- Research items still open: certified greedy / adaptive K for the screen (CSV-Decode idea), K-smoothing recalibration without sink positions.

## Sources
- https://arxiv.org/abs/1707.03372
- https://arxiv.org/abs/2511.20621
- https://arxiv.org/abs/2602.00182
- https://icml.cc/virtual/2026/78626
- Run 14 exact ROM TV: `sim/2026-12-09_run14_gumbel_blkagu/tv_full_T1.0.json`; Run 17 times: `sim/2026-12-11_run17_head_screen/head_time.json`.
