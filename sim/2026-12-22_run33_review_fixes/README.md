# Run 33 (2026-12-22 PM): review follow-ups — CI in 4 parts, one-adder lane, scratchpad bounds check

Acts on findings 1, 3 and 6 of the independent review (`research/reports/2026-12-22_Review_Opus56.md`).
Labels: [sim] Icarus Verilog 12 · [est] Yosys 0.33 (not Vivado) · [meas] wall time / API · [model] Python bit-level model.

| Script | What | Output |
|---|---|---|
| `run_bounds.sh pre` | Run-32 RTL (commit 328cb23) with tb_core23 `+BAD=9` (y_dst 0xFE00) / `+BAD=10` (x_src 0xFFF0): must FAIL (the descriptor runs and wraps) | `bounds_results.txt` |
| `run_bounds.sh post` | current RTL: BAD 9 / 10 rejected; BAD 11 (y_dst 0x1E00) with `-Ptb_core23.SPY=8192`; FAULT_CTL 14 (check off) must FAIL; 4-tile qkv at the 8 Ki size and a 2-descriptor chain must PASS | `bounds_results.txt` |
| `lane_equiv.py` | exhaustive equivalence of the Run-32 and Run-33 lane update (plane × code × x × sign × fresh × 4 096 words) + the Figure R33.1 worked example | `lane_equiv.json` |
| `run_lane.sh engine` | Run-21 tb_engine, Run-32 vs Run-33 RTL: 7 Run-8 + 4 relocated + 3 STREAM cases (seed 1, nominal) and the 3 real Run-8 cases at nominal / harsh / ideal; lane faults 7–9 | `lane_results.txt` |
| `run_lane.sh core` | Run-23 tb_core23 on the 3 real Run-8 cases, 2-descriptor chain, scratchpad ready 80 % | `lane_results.txt` |
| `run_lane.sh fuzz` | review `fuzz_core.py` (copy; new seeds from 100; NF=40 planned, stopped after 17 for time in Run 33) on the Run-33 bs_core | `fuzz_results.txt` |
| `synth/synth.sh` | Yosys counts + LUT levels of `bs_lanes` and `bs_ctrl`, Run 32 vs Run 33 | `synth/*_stat.txt`, `*_depth.txt` |
| `analyse.py`, `charts.py` | tables + charts | `analysis.json`, `tables.md`, `R33_2_cost.png`, `R33_3_verif.png` |

CI: `ci_local.txt` = local wall time of each `PART=n bash scripts/ci_sv.sh` (2 CPUs, two parts at a time); `gh_runs_before.tsv` / `gh_runs_after.tsv` = GitHub Actions runs (`gh api repos/.../actions/runs`).
Inputs: the Run-8 / Run-20 vectors in git; no model weights needed.
