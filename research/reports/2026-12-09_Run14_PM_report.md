# BitSieve Run 14 · 2026-12-09 · PM — The Gumbel noise unit and the block-refine AGU made bit-exact (vectors, testbenches, CI)

## Summary

- **The Gumbel noise unit of A3 §6.6 is now fully specified and checked.** It has a counter-mode **Speck32/64** PRNG (the published test vector passes), a noise ROM, one DSP for the scale (GSCALE, GSH) and a saturating 36-bit add before the Run-12 top-K tracker. The VU's pick rule is fixed in fp32. Golden functions, 7 vector cases and 2 new SystemVerilog testbenches all pass bit-exact in Icarus, and all 9 planted faults are caught [sim].
- **Correction to Run 13: a flat 16-bit Gumbel ROM is not exact enough.** Its top levels are coarse (g = 11.8, 10.7, 10.2 …). When 151 936 rows compete, the exact total-variation distance (TV) of the sampler to softmax(z/T) is **0.017 mean / 0.053 worst at T = 1** (u12: 0.059 / 0.25) on real Qwen3-0.6B logits [meas, exact computation]. That is comparable to the whole INT8 head's error (0.028). Run 13's 4 096 / 4 096 check compared the hardware with the INT8 head using the *same* quantised noise, so it could not see this.
- **Fix: a segmented ("log-domain") Gumbel ROM.** The index is the number of leading ones of the 32-bit Speck output plus the next 6 bits, giving 2 048 entries × 17 b. Exact TV is **5.3·10⁻⁵ mean / 1.6·10⁻⁴ worst** (b = 8: 1.0·10⁻⁵) [meas]. The cost is 2 BRAM36 for 4 units [est], 32× smaller than the u16 ROM. The screen and tracker never change the token: 0 of 12 288 coupled draws differ [meas].
- **Block refine (A7-Lite head):** the read list and the list format are fixed (per 64-row block, 8 s8 reads + 4 096 16-B plane reads = 66 KB). On a real token (top-32 rows): 23 blocks, 94 392 reads, 1.52 MB. Every address and 256 rows of y on real weights are bit-exact [meas / sim].
- **CI:** `scripts/ci_sv.sh` + a GitHub-Actions workflow run a short Run-8/12/14 testbench profile (13 positive, 10 negative checks, ≈ 20 s) on every push. A3 is updated (§6.6, §7.1, §10, §11, §12), and solid S9 (toolflow) is redrawn in F4.

## What I did

Main item: the top open items named at the end of Run 13 — **golden functions and vectors for the Gumbel noise unit and the block-refine AGU** (BACKLOG "two-pass head follow-ups (e)") and the **CI job** (BACKLOG "testbench left-overs"). All four pre-RTL items and the Run-10…13 follow-ups before them are done. Code is in `sim/2026-12-09_run14_gumbel_blkagu/`:

- `model/golden/bitsieve_a3.py` (Run 14 section):
  - Speck32/64 (`speck_round_keys`, `speck32`), the counter block {TOK, row}, `gn_v32`;
  - flat (`gn_lut`) and segmented (`gn_lut_seg`, `gn_seg_index`) Gumbel ROMs;
  - `gn_scale_csr` (firmware), `gn_noise`, `gn_key`, `gumbel_unit_seg`, `vu_gumbel_pick`;
  - block refine: `blk_list`, `blk_descriptor`, `blk_agu`, `blk_refine`.
- `prep_logits.py`: for 256 real positions (FP layers; Run-13 text), the N3.0 screen y_int (uniform-S planes) and the refined INT8 logits z8 of all 151 936 rows.
- E2 (how wide must the noise ROM be?):
  - `gnu_quality.py`: coupled Monte-Carlo, 6 144 draws per T. This is only an upper bound on TV.
  - `tv_exact.py`: exact TV over the top-64 rows.
  - **`tv_full.py`: exact TV over the full vocabulary.** The logits are put on the 2^-11 grid of the ROM values, so Σ_j log F(t − z_j) is one FFT convolution and every row's win probability follows exactly. I checked it against the direct top-64 computation: 7.4·10⁻⁴ vs 7.8·10⁻⁴ (tie handling differs).
- E3 `prng_check.py`: Speck u16 statistics over 2^22 counters vs numpy PCG64, plus a 2 048-draw end-to-end sampling test at 4 real positions.
- `gen_vectors.py` → `vectors/` (format in `vectors/FORMAT_RUN14.md`). `sv/tb_gumbel.sv`, `sv/tb_blkagu.sv` and `sv/run_sv.sh`, which also runs the Run-12 `tb_topk` on the Gumbel keys of a whole real screen.
- CI: `scripts/ci_sv.sh`, `.github/workflows/sv-regression.yml`.
- Figures: `tools/runs/r14_fig1.py` (F6), `tools/runs/r14_fig2.py` (F2), `tools/solid_v2/s9_toolflow_f4.py` (F4), `charts.py`.

Decisions I took (unattended):

- **Speck32/64 as the PRNG.** It is a published lightweight ARX cipher with a test vector, multiplier-free and stateless (counter mode), so the VU can regenerate any row's noise. Philox/Threefry (Random123) would need multipliers or 64-bit words.
- **Segmented ROM with b = 6** rather than 8. Its TV (≤ 3·10⁻⁴) is already ≈ 100× below the INT8 head's own error, and it fits the A7-Lite's BRAM. b is a parameter of the golden model and the testbench.
- **Icarus, not Verilator, for CI.** The existing testbenches are Icarus-clean SV-2012. Verilator stays possible later.

## Results

### 1. How exact must the noise be? [meas, real Qwen3-0.6B logits, 16 positions, exact computation]
| noise ROM | entries | TV T = 1.0 mean / worst | TV T = 0.7 mean / worst |
|---|---|---|---|
| flat u12 | 4 096 | 0.059 / 0.246 | 0.011 / 0.076 |
| **flat u16 (A3 after Run 13)** | 65 536 | **0.017 / 0.053** | 0.0027 / 0.018 |
| **segmented b = 6 (Run 14)** | 2 048 | **5.3·10⁻⁵ / 1.6·10⁻⁴** | 1.0·10⁻⁴ / 3.0·10⁻⁴ |
| segmented b = 8 | 8 192 | 1.0·10⁻⁵ / 3.0·10⁻⁵ | 1.6·10⁻⁵ / 3.1·10⁻⁵ |
| segmented b = 10 | 32 768 | 4.6·10⁻⁶ / 1.1·10⁻⁵ | 4.4·10⁻⁶ / 7.8·10⁻⁶ |
| *reference: INT8 head vs FP head (Run 13)* | | *0.028* | |

- The error of the flat ROMs grows with the entropy of the position (R14.5): high-entropy positions have thousands of plausible tokens, and the coarse top levels of the ROM change which of them wins. On the top-64 rows alone, u16 looks fine (2·10⁻⁵, `tv_exact.py`). **The tail rows are the problem, so only a full-vocabulary computation shows it.**
- Coupled Monte-Carlo (upper bound on TV, 6 144 draws per T), T = 1: u16 0.017, u12 0.061, seg6 0.0018, seg8 0.0005. **The hardware path (screen → tracker → VU) never changes the token relative to the same noise on the full INT8 head: 0 differences** for every design and for K = 32 and 128.
- PRNG [meas]: χ² over 65 536 bins z = 0.83 (PCG64 0.94); bit means 0.4995–0.5004; lag-1 correlation along rows −7·10⁻⁵ and along tokens 1.3·10⁻⁴. End-to-end (2 048 draws, 4 positions, seg6): χ² 8.7 / 37.4 / 25.8 / 17.9 against 9 / 37 / 25 / 24 degrees of freedom. These are the same as exact numpy draws (9.9 / 45.5 / 19.8 / 37.2), so there is no detectable bias at this N.
- Scale CSRs on real data: GSCALE 1.3–2.6·10⁵, GSH 9–12; |n| ≤ 3.4·10⁶ y LSBs at T = 1, so the 36-b key never saturates on real data. The edge vectors test saturation (99 of 4 096 rows).

![](../../sim/2026-12-09_run14_gumbel_blkagu/R14_3_tv_designs.png)

### 2. Verification [sim, Icarus Verilog 12; independent SV references]
| testbench / case | what is checked | result |
|---|---|---|
| tb_gumbel · gnu_speck | 1 024 Speck32/64 encryptions incl. the published vector | PASS |
| tb_gumbel · gnu_real | 16 384 real rows: v, ROM index, g, n, key | PASS |
| tb_gumbel · gnu_edge | 4 096 rows, random TOK/row/GSCALE/GSH, 99 saturated keys | PASS |
| tb_topk · topk_gumbel_real | whole real screen (151 936 keys), K = 32, 72 inserts | PASS |
| tb_blkagu · blk_syn (+DDR) | 4 104 read addresses + 256 rows of y | PASS |
| tb_blkagu · blk_real | 94 392 read addresses + 256 rows of y on real weights | PASS |
| planted faults | ROR 8, no rounding, no saturation, swapped words; wrong beat, P0/P1 swap, flipped s8 bit, R0 sign; tie rule | **9 / 9 FAIL** |

- CI profile (`scripts/ci_sv.sh`): 13 positive and 10 negative checks across Run 8 (lane, front-end, engine), Run 12 (engine under AXI back-pressure, STREAM, tracker) and Run 14, in ≈ 20 s; exit code 0. **On GitHub Actions the first run (commit d327360) passed.**
- VU token on the real screen = the full-INT8-head Gumbel sample with the same noise (`expected.json`).

### 3. Block refine [meas / est]
- Per block of the head (d_in = 1024): 8 s8 reads (4 beats) + 4 096 plane reads (16 B) = 4 104 reads, 66 048 B.
- Real token (position 384, Gumbel mode, K = 32): 23 distinct blocks → 94 392 reads, 1.52 MB. Run 13's estimate for the A7-Lite is ≈ 1.4 ms per token at K = 32 [est]. All hits lie in the low token ids (R14.2 block map).
- Maximum |acc| 2 882 and |y| 4.5·10⁶ on real data (the Run-8 widths hold).

### Caveats
- Exact TV is over 16 positions (FP layers) with logits on the 2^-11 grid (≤ 2.4·10⁻⁴ logit error, the same for the hardware and the reference). The PRNG test is a sanity check, not a cryptographic or TestU01 battery. Resource numbers are estimates.
- The blk_real case checks y for 4 of its 23 blocks (the vector size limit); the addresses are checked for all 23.

## Design changes (A3 edited: version line, §6.6, §7.1, §10, §11, §12; project and repo `docs/`)
- **§6.6 Gumbel noise unit (bit-exact):**
  - Speck32/64 counter mode: block {TOK[13:0], row[17:0]}, key GSEED, v = {x, y};
  - **segmented Gumbel ROM** (s = leading ones of v, m = next 6 bits; 2 048 × 17 b, Q5.11);
  - n = (g·GSCALE + 2^(GSH−1)) ≫ GSH (1 DSP); key = sat36(y_int + n);
  - VU pick: fp32(z·1/T) + g·2^−11, argmax, ties → lower row.
- **§6.6 block refine:** the read order and the list format (word 0 = n_blocks, then block ids) are fixed.
- **§7.1 CSRs:** GSEED, TOK, GSCALE, GSH, INVT.
- **§10 / §11:** Run-14 kit + CI job; item 2 (CI done) and item 4 (noise unit specified).
- **Rejected:** flat Gumbel ROMs (u12, u16) — not exact on high-entropy positions. Verilator for now (Icarus already runs every testbench).

## New in this run (papers and tools)
- **Beaulieu et al., "The SIMON and SPECK Families of Lightweight Block Ciphers"** (IACR ePrint 2013/404). Source of the PRNG and its test vector. It matters because a published ARX cipher gives a stateless, multiplier-free, verifiable noise source that the engine and the VU can both regenerate. https://eprint.iacr.org/2013/404
- **Salmon et al., "Parallel Random Numbers: As Easy as 1, 2, 3"** (SC 2011, Random123). The counter-based RNG method we use: any (key, counter) gives an independent value, so rows can be processed in any order and on two units. https://users.cs.utah.edu/~hari/teaching/bigdata/random123sc11.pdf
- **Squares: A Fast Counter-Based RNG** (Widynski 2020). A cheaper multiply-based counter RNG; an alternative if Speck's 22 stages are too big on the A7-Lite. https://arxiv.org/abs/2004.06278
- **ThundeRiNG** (2021). Many independent random streams on FPGAs from one shared generator. Relevant if the noise unit is ever widened beyond 4 lanes. https://arxiv.org/abs/2105.09578
- **Gumbo: Gumbel Optimized High-Temperature Speculative Sampling** (NeurIPS 2026). It ranks and expands speculative draft trees by Gumbel scores, O(|V|) instead of O(|V|^k), with up to +20.5 % over EAGLE-3 at T = 1. It matters because our tracker already holds the Gumbel-perturbed top-K with a regenerable PRNG, which is exactly what a Gumbel-coupled self-speculative draft needs (backlog). https://neurips.cc/virtual/2026/poster/150279
- Checked, not adopted: LUT-LLM (memory-based computation on FPGAs, Qwen3-1.7B on a V80; a different design point, VQ lookups instead of bit-plane streaming), https://arxiv.org/abs/2511.06174.

## Figures
<!-- FIGURES -->

## What I need from Khalid
- **Confirm the Gumbel noise unit before RTL starts** (A3 §6.6, §7.1): Speck32/64 counter mode, the segmented ROM (b = 6), the GSCALE/GSH scale and the VU pick rule. If the thesis demo only uses greedy or Qwen3's default sampling (top-k 20), the whole Gumbel mode can stay out of RTL v1. Today's finding only matters if it is built.
- **GitHub Actions:** nothing needed. The new workflow `sv-regression` already ran on commit d327360 and passed (https://github.com/khalod55tat-dev/my-fyp/actions/runs/48316378696). From now on a red cross on a commit means a testbench broke.
- Still open from earlier runs: which simulator you will use (xsim / VCS / Questa); the exact Vivado version; the full WikiText-2 test split.

## Next steps
- Run 15 (10 Dec AM): bit-exact VU op formats (RMSNorm, RoPE, softmax blocks, SiLU·mul) and a token-level vector case (one layer through the VU), the last testbench left-over before RTL.
- Then the LM-head follow-up (d): a lower screen budget for the head alone.
- Week-2 digest on Saturday 12 Dec (PM run).

## Sources
- Run data: `sim/2026-12-09_run14_gumbel_blkagu/` (tables.md, tv_full_T1.0.json, tv_full_T0.7.json, tv_exact.json, gnu_quality.json, prng_check.json, vectors_summary.json, sv/sv_results.txt).
- Beaulieu et al. 2013, https://eprint.iacr.org/2013/404 · Salmon et al. SC 2011, https://users.cs.utah.edu/~hari/teaching/bigdata/random123sc11.pdf · Widynski 2020, https://arxiv.org/abs/2004.06278 · ThundeRiNG, https://arxiv.org/abs/2105.09578 · Gumbo (NeurIPS 2026), https://neurips.cc/virtual/2026/poster/150279 · LUT-LLM, https://arxiv.org/abs/2511.06174 · Kool et al. 2019 (Gumbel-top-k), https://arxiv.org/abs/1903.06059.
