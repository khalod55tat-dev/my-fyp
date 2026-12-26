# Run 41 (2026-12-26 PM): tile height h in the RTL (NM2 row slices)

First RTL change for the near-memory design (BACKLOG "Tile height h in the RTL", A4 §7 item 1). A tile holds
h = 1024 >> hs rows, hs = descriptor w6[27:26] (normal descriptors; 0 for STREAM and LM-head descriptors).

**Labels.** [sim] Icarus Verilog 12, `bs_core` (control + front-end + planner + engine) in `sv/tb_core41.sv` with the Run-12
randomised AXI read BFM (nominal: ARREADY 90 %, RVALID 95 %, latency 40–160 cycles; harsh: 40 % / 50 %, 100–400).
[golden] `model/golden/bitsieve_a3.py` Run-41 section. Synthetic = random weights / activations; real = Qwen3-0.6B
weights × Run-19 real activations (prompt 'en', last position). Yosys numbers are estimates, not Vivado. No board.

## RTL changed (`rtl/`)
`bs_dispatch` (tile strides d_in·h/2, d_in·h/8), `bs_agu` (SC g·h / 64 >> hs beats, N col·h/2 / ncols·(32 >> hs) beats),
`bs_router` (field split by hs), `bs_lanes` (drain h/4 addresses), `bs_reduce` (h/4 reads), `bs_replay`, `bs_engine`
(port pass-through), `bs_ctrl` (hs, y bound, planned beats), `bs_core` (y at y_dst + τ·h + r). New port `hs` defaults to 0,
so every older testbench is unchanged. Planted faults: FAULT 16 (router ignores hs), 17 (drain always 256 addresses),
FAULT_CTL 15 (y tile stride stays 1 024).

## Commands (repo root)
```
bash scripts/get_qwen3.sh                                         # real cases only
python3 sim/2026-12-26_run41_tile_height/gen_vectors.py syn real  # vectors/syn (committed), work/run41/real (git-ignored)
bash sim/2026-12-26_run41_tile_height/sv/run_sv.sh all            # syn, harsh, real, faults, same (h 1024 vs Run-40 RTL)
bash sim/2026-12-26_run41_tile_height/sv/run_pf.sh                # AGU prefetch PF 1 / 2 at small h
bash sim/2026-12-26_run41_tile_height/sv/run_out.sh               # 32 / 64 outstanding reads (BFM flags > 16 by design)
(cd sim/2026-12-26_run41_tile_height/synth && bash synth.sh)       # Yosys, Run-40 vs Run-41 blocks
python3 sim/2026-12-26_run41_tile_height/analyse.py && python3 sim/2026-12-26_run41_tile_height/charts.py
```

## Files
`gen_vectors.py`, `vectors/syn/` (16 cases), `vectors_summary.json`, `gen_real.log`, `sv/` (tb_core41.sv, build.sh,
run_sv.sh, run_pf.sh, run_out.sh), `sv_results.txt`, `pf_results.txt`, `out_results.txt`, `fault_results.txt`,
`same_h1024.txt`, `cycles.csv`, `ci_local.txt`, `synth/` (synth.sh, *_stat.txt, *_depth.txt, synth_summary.txt),
`analyse.py` → `analysis.json`, `tables.md`, `charts.py` → `R41_2_tile_height_rtl.png`.

## Results
See `tables.md` and `research/reports/2026-12-26_Run41_PM_report.md`.
