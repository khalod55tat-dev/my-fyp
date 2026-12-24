# Run 36 (2026-12-24 AM): bs_refine stage B as a pipeline (LM-head pass 2 timing)

RTL under test: `rtl/bs_refine.sv` (block 11). Stage B (fp32 final scale, Gumbel score, pick) was an FSM that ran one
behavioural fp32 function per cycle (Run 31: 41 LUT levels [est]). Run 36 replaces it by a free-running 18-cycle pipeline
of registered operators (`bs_fp_mul` 3 stages, `bs_fp_i2f` 4, `bs_fp_add` 7; module definitions at the end of
`rtl/bs_refine.sv`) plus an 8-entry result FIFO with a credit counter (no stall enable, the Run-35 pattern). s_x · 2^-4 is
now an exact exponent subtraction (`f_q4`). New planted faults: FAULT 10 (credit check off), FAULT 11 (g delay line one
cycle short; not observable, see below). Before = commit 253b1d9 (Run-35 RTL, `git worktree`).

Labels: [sim] Icarus Verilog 12 (Run-12 randomised AXI BFM); real = real Qwen3-0.6B tied head (Run-16 uniform-S planes
for the S2.0 screen, per-row-S INT8 copy for pass 2, FP-model hidden state, prompt 'en' position 37; `work/run32/` from the
Run-32 `gen_vectors.py real`); synthetic = committed Run-31 / Run-32 vectors; [est] Yosys 0.33, not Vivado.

## Commands (repo root)
```
git worktree add /home/claude/old35 253b1d9                                   # Run-35 RTL
bash sim/2026-12-24_run36_refine_pipe/sv/run_cmp.sh .                 new     # 129 runs on the Run-36 RTL
bash sim/2026-12-24_run36_refine_pipe/sv/run_cmp.sh /home/claude/old35 old    # the same 129 runs on the Run-35 RTL
python3 sim/2026-12-22_run32_refine_core/gen_vectors.py real                   # work/run32 (needs models/qwen3-0.6b)
bash sim/2026-12-22_run32_refine_core/sv/build.sh work/run36/tbh2_big -Ptb_head2.MAXW=16777216
bash sim/2026-12-24_run36_refine_pipe/sv/run_real.sh real_en_p37_S2_K512        # ~40 CPU-min each
bash sim/2026-12-24_run36_refine_pipe/sv/run_real.sh real_en_p37_S2G_K128_T0.7
bash sim/2026-12-24_run36_refine_pipe/sv/run_faults.sh                         # FAULT 10 / 11 + controls
bash sim/2026-12-24_run36_refine_pipe/sv/build_equiv.sh /tmp/eq.vvp && vvp /tmp/eq.vvp +N=300000 +SEED=1   # operators vs Run-31 functions
bash sim/2026-12-24_run36_refine_pipe/synth/synth.sh rtl run36; bash .../synth/synth.sh rtl run36 ops
cd sim/2026-12-24_run36_refine_pipe && python3 analyse.py && python3 charts.py
PART=4 bash scripts/ci_sv.sh
```

## Files
- `sv/run_cmp.sh` (tb_refine: syn 33, stress 22, perf 16, rerr 2, faults F1–F9 × 4 cases; tb_head2: 4 heads × 5 BFM settings),
  `sv/run_real.sh`, `sv/run_faults.sh`, `sv/tb_fp_equiv.sv` + `sv/build_equiv.sh` (random operand classes: ties, carries,
  FTZ, cancellation, large shifts; `sv/fp_ref_funcs.svh` = the Run-35 functions verbatim), `sv/fp_pipe_modules.svh`
  (development copy of the operator modules; the RTL copy is authoritative)
- `cmp_results.txt` (one line per run, prefixed new / old), `real_results.txt`, `fault_results.txt`, `equiv_results.txt`, `ci_local.txt`
- `synth/` (`synth.sh`; `run36/` operator and bs_refine stats, `hier_stat.txt` per module; `run35/hier_stat.txt`;
  `run35_summary.txt` = the Run-31 synthesis of the identical file)
- `analyse.py` → `analysis.json`, `tables.md`; `charts.py` → `R36_2_refine_pipe_results.png`, `R36_3_refine_pipe_synth.png`

## Notes
- FAULT 11 (the Gumbel g reaches the adder one cycle early) cannot be seen: stage A holds a row's operands (y2, S_i, g)
  for ≥ 9 cycles, so any delay-line skew below 9 cycles reads the same row. Rows can never enter stage B back to back.
- The fp32 operators are free-running and have no reset; only the valid shift register and the FIFO pointers are reset.
