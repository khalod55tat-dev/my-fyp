# Run 42 (2026-12-27 AM): tile-height follow-ups (a), (c), (d)

BACKLOG item "Tile-height follow-ups (new, Run 41)". Done here: (a) dispatcher strides computed once at start, (c) a
cycle budget in the tile-height testbench, (d) the rank-unit engine model checked against the RTL and re-run with an
explicit limit of O outstanding reads and a range of HP read latencies. Left for later: (b) hs in the board layer.

**Labels.** [sim] RTL: Icarus Verilog 12, `bs_core` in `sim/2026-12-26_run41_tile_height/sv/tb_core41.sv` with the
Run-12 randomised AXI BFM (nominal ARREADY 90 % / RVALID 95 % / latency 40–160 cycles; harsh 40 % / 50 % / 100–400).
[sim] model: `nm_cycle42.py` (Run-39 engine model + BFM memory mode + ORD 1 dispatch). Real = Qwen3-0.6B weights ×
Run-19 real activations (the Run-41 vectors, `work/run41/real`, git-ignored); NM2 table: Qwen3-0.6B real plans,
Qwen3-8B shapes with proxy activations. Yosys numbers are estimates, not Vivado. No board.

## RTL changed
`rtl/bs_dispatch.sv`: tile strides nstr = d_in·512 >> hs and sstr = d_in·8 >> hs are registered at start; the offset
update is a plain add (Run 41 had the barrel shift in front of the add). `tb_core41.sv`: optional `+CYCMAX=<n>`
(FAIL if the matrix takes more cycles). CI part 2: 2 positive tile-height runs with a budget + FAULT 17 with a budget.

## Commands (repo root)
```
bash scripts/get_qwen3.sh; pip install --break-system-packages "tokenizers<0.23"
python3 sim/2026-12-26_run41_tile_height/gen_vectors.py real      # work/run41/real
python3 sim/2026-12-07_run9_cycle_model/capture.py                # work/run9/acts.npz (NM2 table)
bash sim/2026-12-27_run42_tile_followups/sv/run_sv.sh all          # 30 runs with the budget + faults 5 / 16 / 17 / CTL 15 (~25 min)
(cd sim/2026-12-27_run42_tile_followups/synth && bash synth.sh)    # Yosys, bs_dispatch Run 41 vs Run 42, ORD 0 / 1
python3 sim/2026-12-27_run42_tile_followups/nm_cycle42.py          # self-test: DDR mode = Run-39 model
python3 sim/2026-12-27_run42_tile_followups/calib_bfm.py           # E2: model vs RTL (fit pipe) -> calib_bfm.json (~3 min)
python3 sim/2026-12-27_run42_tile_followups/lat_sweep.py           # E4: L13 o, O x L x h -> lat_sweep.json
python3 sim/2026-12-27_run42_tile_followups/nm2_o42.py             # E3: NM2 table with O / L -> nm2_o42.json (~1 min)
python3 sim/2026-12-27_run42_tile_followups/analyse.py && python3 sim/2026-12-27_run42_tile_followups/charts.py
python3 tools/runs/r42_fig1.py && node tools/drawio/render_dv.js diagrams/daily diagrams/daily/R42_1_Model_RTL_Calibration_F4.drawio
```

## Files
`cycle_budget.csv` (Run-41 cycles per case / seed / BFM), `sv/run_sv.sh`, `sv_results.txt`, `cycles.csv`,
`fault_detail.txt`, `synth/` (synth.sh, *_stat.txt, *_depth.txt, synth_summary.txt), `nm_cycle42.py`, `calib_bfm.py`
→ `calib_bfm.json`, `lat_sweep.py` → `lat_sweep.json`, `nm2_o42.py` → `nm2_o42.json`, `analyse.py` → `analysis.json`,
`tables.md`, `charts.py` → `R42_2_model_vs_rtl.png`, `R42_3_outstanding_latency.png`, logs.

## Results
See `tables.md` and `research/reports/2026-12-27_Run42_AM_report.md`.

## Caveats
- The model is fitted to the BFM, not to the KV260: its HP latency on the board is still unknown (published 280–500+ ns).
- `pipe` (2 cycles) is the only fitted parameter; the O 32 / 64 runs were not used for the fit.
- In DDR mode one FCFS queue serves all 4 ports; with O 32 dense INT4 gets 2–4 % slower there (a slice runs ahead and
  the matrix tail grows), which the real HP arbitration may not show.
