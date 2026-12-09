# Run 14 (2026-12-09 PM): Gumbel noise unit + block-refine AGU made bit-exact, with vectors, testbenches and CI

Questions (BACKLOG "two-pass head follow-ups (e)" and "testbench left-overs"):
1. What exactly is the Gumbel noise unit of A3 §6.6 (Run 13 left the PRNG, the LUT width and the VU pick open)? How wide
   must its noise ROM be on real Qwen3-0.6B logits?
2. What exactly does the block-refine AGU read (A7-Lite LM head, Run 13)?
3. Can the SV testbenches run automatically on every push (CI)?

Labels: quality numbers are **measured** in software on **real Qwen3-0.6B weights** (tied head, real final hidden states,
FP layers); testbench results are **simulated** (Icarus Verilog 12, SV reference in the DUT slot); resource figures are **estimates**.

## Commands (repo root; ≈ 40 min on 2 CPUs, peak ≈ 3 GB RAM per process — do not run two tv_full.py at once on 6 GB)
```
bash scripts/get_qwen3.sh
curl -L -o work/data/wikitext2_test_head.txt https://raw.githubusercontent.com/Nathanw1014/strix-halo-llamacpp/master/tools/prompts/prose-32k-wikitext.txt
python3 sim/2026-12-09_run13_head_sampling/capture.py FP           # h at 768 positions (1 min)
python3 sim/2026-12-09_run14_gumbel_blkagu/prep_logits.py          # screen y_int + refined z8 for 256 positions (1 min)
NDRAW=24 python3 sim/2026-12-09_run14_gumbel_blkagu/gnu_quality.py # E2a coupled Monte-Carlo (4 min)
python3 sim/2026-12-09_run14_gumbel_blkagu/tv_exact.py             # E2b exact TV, top-64 sub-vocabulary (3 min)
TS=1.0 python3 sim/2026-12-09_run14_gumbel_blkagu/tv_full.py       # E2c exact TV, full vocabulary (15 min)
TS=0.7 python3 sim/2026-12-09_run14_gumbel_blkagu/tv_full.py       # (15 min)
python3 sim/2026-12-09_run14_gumbel_blkagu/prng_check.py           # E3 PRNG statistics + sampling test (2 min)
python3 sim/2026-12-09_run14_gumbel_blkagu/gen_vectors.py          # vectors/ (1 min)
bash sim/2026-12-09_run14_gumbel_blkagu/sv/run_sv.sh               # Icarus regression (10 s)
bash scripts/ci_sv.sh                                              # the CI profile (20 s)
python3 sim/2026-12-09_run14_gumbel_blkagu/charts.py               # R14_3 .. R14_5
python3 tools/runs/r14_fig1.py; python3 tools/runs/r14_fig2.py; python3 tools/solid_v2/s9_toolflow_f4.py
```

## Inputs
- Text and positions: the Run-13 capture (WikiText-2 windows 24–31 + code windows 4–7, every 2nd position = 768), every 3rd
  of those → 256 positions (FP layers, isolates the head).
- Head exactly as A3 §6.6 after Run 13: N3.0 screen with uniform-super-scale planes → y_int; refined INT8 logits z8 (row copy,
  per-row S_i) for the K tracker rows.

## Experiments
- **E2a** `gnu_quality.py`: coupled draws (one float64 uniform per row): exact Gumbel-max sample of the INT8 head vs the
  hardware path (ROM → GSCALE/GSH → sat36 → top-K of the screen → VU pick) for flat ROMs u8–u20 and segmented seg6/seg8.
  P(token differs) bounds TV from above.
- **E2b** `tv_exact.py`: exact TV of the discrete-noise sampler over the top-64 rows (sub-vocabulary).
- **E2c** `tv_full.py`: exact TV over all 151 936 rows (logits on the 2^-11 grid, one FFT convolution) for u12, u16, seg6, seg8, seg10.
- **E3** `prng_check.py`: Speck32/64 u16 statistics (χ², bits, lag-1) vs numpy PCG64; 2 048-draw sampling test through the whole
  hardware path at 4 real positions vs exact draws.
- Vectors (`gen_vectors.py`, `vectors/FORMAT_RUN14.md`) and testbenches (`sv/tb_gumbel.sv`, `sv/tb_blkagu.sv`, Run-12 `tb_topk`).

## Results
See `tables.md` (written by the report) and the json files: tv_full_T1.0.json, tv_full_T0.7.json, tv_exact.json,
gnu_quality.json, prng_check.json, vectors_summary.json, sv/sv_results.txt.

## Files
prep_logits.py, gnu_quality.py, tv_exact.py, tv_full.py, prng_check.py, gen_vectors.py, charts.py, FORMAT_RUN14.md, README.md,
*.json, *.log, R14_3..R14_5 PNGs, vectors/ (7 cases), sv/ (tb_gumbel.sv, tb_blkagu.sv, run_sv.sh, sv_results.txt).
