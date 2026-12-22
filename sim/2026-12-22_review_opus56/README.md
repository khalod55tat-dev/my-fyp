# Review of architecture and RTL (Opus 5.6, 22 Dec 2026)
Report: `research/reports/2026-12-22_Review_Opus56.md`. Nothing in `rtl/` is changed.
- `fair_speed.py` -> `fair_speed.json`: speed split between two-pass head and tiering [sim]
- `quality_baselines.py` -> `quality_baselines.json`: static columns, INT4 G64 / G32, INT3 G32 [meas] (text: `work/data/wt_full.txt`, source in the Run-7 README)
- `bs_lanes_review.sv`: drop-in for `rtl/bs_lanes.sv`, one adder per lane, two extra pipeline stages; `*.stat` = Yosys synth_xilinx -family xcup -flatten [est] (`bs_lanes_1add` = only the adder change)
- `engine_results.txt`: Run-21 `tb_engine`, current (base) vs review lane (rev), faults 7-9
- `fuzz_core.py` -> `fuzz_results.txt`: random `bs_core` tests with Run-23 `tb_core23` (build23.sh, -DA23 -DA23R)
