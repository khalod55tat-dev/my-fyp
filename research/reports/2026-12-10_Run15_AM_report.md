# BitSieve Run 15 · 2026-12-10 · AM — VU number formats made bit-exact + a token-level vector case

## Summary
- **The VU now has a bit-exact spec (A3 §7.5)** and a golden model (`model/golden/vu_a3.py`). It uses fp32 lanes with round-to-nearest-even and flush-to-zero, no FMA, sums in a fixed lane order, three SFU ROMs of 256 words, INT8 quantisers, and online softmax in blocks with INT8 QK and UINT8 P·s_v. The SFUs are accurate to ≤ 8·10⁻⁶ relative error [meas].
- **Design problem found:** an INT8 K cache with one scale per (position, head), as assumed since Run 11, raises end-to-end KL on Qwen3-0.6B by **26 % (wiki) / 45 % (code)** over the FP-KV VU of Runs 6–14 [meas]. Outlier key channels cause all of it: with FP weights the VU alone gives KL 0.083, and with q/K/V unquantised it gives < 10⁻⁴.
- **Fix adopted: per-channel K smoothing** folded into q (k·(1/c), q·c, with c calibrated offline; 8 KB of tables per layer, no change to the MAC array). VU-only KL drops 0.083 → **0.0015** (55×). End to end with N3.0 it is 0.216 / 0.194, against 0.203 / 0.194 for the ideal VU [meas].
- **Token-level vector case:** real layers 0, 13 and 27 at decode position 299 (2 softmax blocks). The golden decode step (beat-level engine on 4 slices + golden VU) matches the teacher-forced pass **bit for bit**. An independent SystemVerilog fp32 reference matches **59 490 values per case (3 PASS)** and catches all 6 planted faults [sim]. The case is also in CI.
- Solid redraw: **S10 → chart** (bytes and time per token on the KV260). All of S1–S10 now exist in the reference formats.

## What I did (code in the repo)
- `model/golden/vu_a3.py` (new): golden VU. Every op is one function in a fixed rounding order. Vectorised, so the same code gives both the study numbers and the vectors.
- `sim/2026-12-10_run15_vu_formats/`:
  - `hwlin.py`: Qwen3 forward with the A3 engine (N3.0, the Run-8 hardware weight format, hardware tier map) and the VU ops.
  - `sfu_check.py` (E1): SFU accuracy.
  - `study.py` (E2): KL of 14 VU variants. Windows: WikiText-2 tokens 3072–4607 (3 × 512) and 512 code tokens.
  - `kcal.py` (E2b): K-channel calibration on WikiText-2 tokens 1024–3071, which are disjoint from the evaluation windows.
  - `token_case.py` (E3): decode step vs teacher forcing, the VU error budget, and the vectors.
  - `sv/tb_vu.sv` + `sv/run_sv.sh`: the Icarus reference.
  - `charts.py`.
- `scripts/ci_sv.sh`: now also runs `tb_vu` (1 positive and 2 negative checks). Totals: 14 positive, 12 negative, 38 s.
- Decisions taken unattended:
  1. Elements in fp32, not bf16 or fp16 (measured below).
  2. RoPE from a DDR cos/sin row per position (512 B per token) rather than an on-chip angle generator: it is exact and cheap.
  3. K smoothing with α = 1 (better than α = 0.5 with FP weights).
  4. s_x in fp32 (A3 had FP16; the engine never uses it).

## Results

### E1 — SFUs [meas, software, vs float64]
| Unit | Inputs | max rel. error | mean rel. error |
|---|---|---|---|
| rcp (ROM 256 + 1 Newton) | every mantissa × 4 exponents | 3.9·10⁻⁶ | 6.4·10⁻⁷ |
| rsqrt (ROM 2 × 128 + 1 Newton) | every mantissa × 4 exponents | 5.8·10⁻⁶ | 9.6·10⁻⁷ |
| exp2, t ≤ 0 (ROM 256 + linear term) | 2^24 | 3.8·10⁻⁶ | 1.2·10⁻⁶ |
| SiLU (exp2 + rcp) | 2^22 | 8.1·10⁻⁶ | 3.2·10⁻⁶ |
| exp2, ROM 1024, no linear term | 2^24 | 6.8·10⁻⁴ | 3.4·10⁻⁴ |
| exp2, ROM 64, no linear term (rejected) | 2^24 | 1.1·10⁻² | 5.4·10⁻³ |

For scale: one INT8 step at full range is 3.9·10⁻³, so the SFUs are 3 orders of magnitude below the quantisers.

### E2 — quality of the VU formats on real Qwen3-0.6B [meas; KL(FP ‖ variant), positions 16–510 of each 512-token window; FP model wiki PPL 36.3]
| Variant | KL wiki | KL code | top-1 | PPL wiki |
|---|---|---|---|---|
| N3.0 + ideal VU (FP K/V, numpy fp32; the setting of Runs 6–14) | 0.203 | 0.194 | 0.762 | 42.1 |
| N3.0 + draft spec (INT8 K/V, one scale per position and head) | 0.256 | 0.283 | 0.753 | 43.3 |
| **N3.0 + §7.5 spec with K smoothing (α = 1), adopted** | **0.216** | **0.194** | **0.766** | 42.9 |
| N3.0 + K smoothing α = 0.5 | 0.216 | 0.203 | 0.764 | 42.6 |
| draft + exp2 ROM 64 without the linear term | 0.263 | 0.237 | 0.743 | 43.3 |
| draft + online-softmax blocks of 32 | 0.264 | 0.256 | 0.748 | 44.5 |
| draft + P·V in fp32 (no UINT8) | 0.255 | 0.266 | 0.748 | 43.5 |
| draft + bf16 elements | 0.276 | 0.268 | 0.748 | 44.6 |
| draft + fp16 elements | NaN (overflow on 2 of 2 windows) | — | — | — |
| FP weights + draft spec (VU only) | 0.083 | 0.055 | 0.887 | 38.3 |
| FP weights + draft, q in fp32 | 0.080 | 0.054 | 0.897 | 38.0 |
| FP weights + q, K, V unquantised | 0.0000 | 0.0000 | 1.000 | 36.3 |
| **FP weights + §7.5 spec (K smoothing α = 1)** | **0.0015** | **0.0013** | 0.976 | 36.2 |
| FP weights + K smoothing α = 0.5 | 0.0020 | 0.0020 | 0.973 | 36.3 |

![R15.2](../../sim/2026-12-10_run15_vu_formats/R15_2_vu_variants.png)

Caveats:
- Teacher forcing over 4 windows of 512 tokens. With the N3.0 engine, the per-window KL moves by about ±8 % between variants that differ only in tiny roundings (the exp2, block and P·V rows): the network amplifies small perturbations. **Those three ablations are within noise; only the FP-weight rows isolate the VU cleanly.**
- The ablation rows were run on top of the draft (unsmoothed) KV.
- The K calibration uses wiki text only. The code window, which calibration did not see, still improves (0.055 → 0.0013).
- The engine in E2 is an fp32-emulated integer GEMV (relative error about 10⁻⁷). The token case uses the exact integer engine.
- Earlier KL numbers (Runs 6–14) assumed an FP KV cache. With the INT8 K cache they would have been 26–45 % worse; with smoothing the difference is small.

### E2b — why K needs smoothing [meas]
max |k_d| per channel, after RoPE, over 2 048 calibration tokens: per head, the largest channel is a median **9.6×** the median channel (p90 28×, max 100×). Layer 0 reaches |k| = 508. A per-(position, head) INT8 scale therefore spends most of its range on a few channels. SmoothQuant and KIVI make the same observation (keys need per-channel treatment). Our version folds c into q, so the integer MAC array and the KV layout do not change.

### E3 — token-level vector case [meas / sim]
| Layer | decode = teacher-forced (qkv, attention, h_mid, gate;up, h_out, new K row) | engine beats (4 matrices) | Icarus tb_vu |
|---|---|---|---|
| 0 | all bit-exact | 376 320 | PASS, 59 490 values |
| 13 | all bit-exact | 376 320 | PASS, 59 490 values |
| 27 | all bit-exact | 376 320 | PASS, 59 490 values |

- Planted faults on layer 13, each of which must FAIL, and all did:

| Fault | Mismatches |
|---|---|
| fmul truncation | 32 104 |
| vsum without lane order | 3 554 |
| RoPE sign | 1 536 |
| exp2 without the linear term | 13 291 |
| P·s_v truncated instead of RNE | 2 048 |
| K smoothing missing in the reference | 3 072 |

- The engine beat-level replay equals the int64 GEMV, and the golden front-end tier map equals the run7lib scan, for all 12 matrices.
- **Error budget of the golden VU** against float64 on its own inputs (relative L2, layers 0 / 13 / 27):

| Op | Error |
|---|---|
| RMSNorm, final scale, RoPE, SiLU·mul, residual add | ≤ 3·10⁻⁶ |
| attention with the same INT8 inputs | 0.34 / 0.49 / 0.97 % (UINT8 P) |
| attention vs fp q | 0.6 / 1.5 / 2.6 % |
| q8 of x | 1.8–3.1 % |
| q8 of the SiLU output | 2.8–5.1 % |

  The quantisers dominate, as intended.

![R15.4](../../sim/2026-12-10_run15_vu_formats/R15_4_op_budget.png)

## Design changes (A3 edited in the project and in repo `docs/`)
- **New §7.5: VU number formats, bit-exact.** The full rounding order of every op, the three SFUs and the attention block algorithm.
- **K smoothing** (§5 KV note, §7.4 step 3, §7.5, §8 step 7):
  - k' = k·(1/c), q' = q·c, with c_d = max|k_d| from a calibration pass, normalised per head;
  - tables 2 × 8 × 128 fp32 per layer (224 KB in total), read with each layer's command list;
  - cost: 2 fp32 multiplies per q/k element (3 072 per layer).
- §2: s_x is fp32. §3.1, §10 (Run-15 kit and CI), §11 items 2 and 5, §12 dated line.
- Rejected:
  - fp16 elements (overflow);
  - bf16 elements (+8 % KL);
  - a 64-entry exp2 ROM without the linear term;
  - fp32 P·V (no gain, and it would need 128 fp MACs);
  - the unsmoothed INT8 K cache.

## New in this run (papers)
- **Milakov & Gimelshein, "Online normalizer calculation for softmax" (2018)**, https://arxiv.org/abs/1805.02867. The block recurrence (m, l, α) our §7.5 attention implements; cite it as its origin.
- **Softermax (Stevens et al., DAC 2021)**, https://arxiv.org/abs/2103.09301. A base-2 online softmax in hardware. Our scores come out in log2 units (log2e folded into cq) for the same reason; a related-work row.
- **KIVI (Liu et al., ICML 2024)**, https://arxiv.org/abs/2402.02750. Keys have outlier channels and should be quantised per channel (values per token). This independently supports today's finding. Our variant keeps the per-token INT8 layout and folds a static per-channel factor into q.
- **SmoothQuant (Xiao et al., ICML 2023)**, https://arxiv.org/abs/2211.10438. The per-channel smoothing / folding trick we reuse for K.
- **Kang & Wang, "Hardware-Oriented Approximations of Softmax and RMSNorm" (Micromachines 17(1):84, Jan 2026)**, https://www.mdpi.com/2072-666X/17/1/84. Fixed-point bipartite exp tables and LOD-split rsqrt on an Alveo FPGA. It is a cheaper alternative to our fp32 SFUs if the VU must shrink (A7-Lite).
- **MIVE (Alexandridis & Dimitrakopoulos, arXiv 2606.17781, Jun 2026)**, https://arxiv.org/abs/2606.17781. One programmable integer vector engine shared by Softmax, LayerNorm and RMSNorm. It supports our single-VU choice; a related-work row.
- **HCCS, "Taming the Exponential" (Danopoulos et al., 2026)**, https://arxiv.org/abs/2604.02292. Replaces exp with a clipped-linear surrogate on int8 MACs, but needs retraining. Counter-evidence for LUT-free softmax without retraining; we keep the exp2 ROM.
- Added to BACKLOG: KIVI-style INT4 K per channel (to pair with Run-11 INT4 KV time), a fixed-point A7-Lite VU (Kang & Wang), and an online/rolling recalibration of c.

## Figures
<!-- FIGURES -->

## What I need from Khalid
- **Confirm the VU number formats (A3 §7.5) and K smoothing before RTL starts.** The VU RTL will use the Xilinx Floating-Point operators in RNE + flush-to-zero mode, non-fused. Please check that your Vivado version's FP IP offers that mode. The K-smoothing tables come from the toolflow (`kcal.py`).
- Still open from earlier runs: which simulator you will use (xsim / VCS / Questa), the Vivado version, and the full WikiText-2 split.

## Next steps
- RTL starts about 12 Dec. Per the task order, the next research item is the LM-head follow-up (d), a lower screen budget for the head, or the top BACKLOG item. Before RTL I suggest a **whole-token vector case** (28 layers + head with the exact integer engine, ~10 min of compute) so the first RTL top-level test has a target.
- Week-2 digest on Saturday 12 Dec (PM run).

## Sources
- [Online normalizer calculation for softmax](https://arxiv.org/abs/1805.02867) · [Softermax](https://arxiv.org/abs/2103.09301) · [KIVI](https://arxiv.org/abs/2402.02750) · [SmoothQuant](https://arxiv.org/abs/2211.10438)
- [Kang & Wang 2026, Micromachines](https://www.mdpi.com/2072-666X/17/1/84) · [MIVE](https://arxiv.org/abs/2606.17781) · [HCCS / Taming the Exponential](https://arxiv.org/abs/2604.02292)
- Text data: WikiText-2 public copy (sha256 c102257d…), see `sim/2026-12-10_run15_vu_formats/README.md`.
