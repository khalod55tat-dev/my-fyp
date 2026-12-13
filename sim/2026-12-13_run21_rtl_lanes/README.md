# Run 21 (2026-12-13 AM): RTL blocks 5–6 — operand bus + 64 lanes, 4-DSP drain, partial y, 4-way reduce

**Goal:** finish the arithmetic end of the KV260 engine in RTL (A3 §6.5 operand table and lanes, §6.6 scale stage and
tile-end reduce), so that everything from the Plan RAM to y_tile is RTL and `tiles_done` (the dispatcher's ping-pong
window) comes from the RTL reduce; check it bit-exact against the A3.1 golden model under the Run-12 randomised AXI
back-pressure, and get a resource / depth estimate for the whole engine.

## Commands (from the repo root)
```bash
apt-get install -y iverilog yosys                                  # Icarus Verilog 12, Yosys 0.33
bash scripts/get_qwen3.sh                                          # only for the real set (weights are git-ignored)
python3 sim/2026-12-12_run20_rtl_replay/gen_vectors.py real        # Run-20 real vectors -> work/run20/real (48) + real_shift (3), ~3 min
cd sim/2026-12-13_run21_rtl_lanes/sv
bash run_sv.sh base; NJ=2 bash run_sv.sh real; bash run_sv.sh perf; bash run_sv.sh faults   # -> ../sv_results.txt, ../cycles.csv (~75 min)
cd ../synth && bash synth.sh                                       # Yosys estimate of bs_lanes and bs_reduce (~10 min)
cd ../../.. && python3 sim/2026-12-13_run21_rtl_lanes/analyse.py   # -> analysis.json, tables.md
python3 sim/2026-12-13_run21_rtl_lanes/charts.py                   # -> R21_2, R21_3 PNGs
python3 tools/runs/r21_fig1.py && node tools/drawio/render_dv.js diagrams/daily diagrams/daily/R21_1_RTL_Lanes_Drain_Reduce_F6.drawio
```
No new vectors: the testbench reuses the Run-20 vector sets (Run-8 cases with golden reads, relocated synthetic cases,
48 + 3 real Qwen3-0.6B matrix runs, Run-12 STREAM cases); `y.hex` (golden y_int per row) is now compared with the
RTL reduce output instead of a behavioural model. CI: `scripts/ci_sv.sh` runs `tb_engine` on 3 relocated cases + 1 STREAM
case and planted faults 7–10.

## Files
| File | What |
|---|---|
| `../../rtl/bs_lanes.sv` | per slice: x / tier RAM (4 096 × 10 b), operand bus {0, x, 2x, 3x}, 64 lanes (decode LUT, 4:1 select, ≪2, ± via carry-in), one 24-b accumulator a = 16·acc0 + acc1 per row in LUTRAM banks {bank, beat} with fresh flags (no clearing pass), sign latch, s8 buffer (4 banks, LUTRAM), drain (256 cycles, 4 rows/cycle, 4 DSP48), partial y 2 parities × 4 banks × 256 × 36 b with a yval flag per parity |
| `../../rtl/bs_reduce.sv` | counts drain-done events per parity, reduces tile τ when all its units are drained: 4 rows/cycle, 4-way adder tree, y_tile stream; rr_clr + tiles_done++ |
| `../../rtl/bs_engine.sv` | top: `bs_replay` (Run 20) + 4 × `bs_lanes` + `bs_reduce`; `tiles_done` from the reduce back to the dispatcher |
| `../../rtl/bs_dispatch.sv`, `bs_replay.sv` | (Run 20) + outputs `n_units`, `plan_done` / `units_ok` for the reduce |
| `sv/tb_engine.sv`, `sv/build.sh`, `sv/run_sv.sh` | testbench (Run-12 BFM, golden planner write stream at +PW %, front-end stand-in writes x / tiers), regression |
| `synth/synth.sh`, `synth/*_stat.txt`, `synth/*_depth.txt` | Yosys estimate of the final RTL; `synth/v1`–`v3` = earlier lane versions with their sources (v1 two 20-b accumulators + separate negate, v2 carry-in, v3 experiment without the accumulate adder) |
| `v1/`, `v2/` | regression output of the earlier lane versions (v1: 52 runs, v2: 20 runs, all PASS) before v4 was adopted |
| `analyse.py` → `analysis.json`, `tables.md`; `charts.py` → `R21_2_util_tail.png`, `R21_3_synth_engine.png` | summary and charts |
| `sv_results.txt`, `cycles.csv`, `run_sv.log` | regression output (final RTL) |

## Labels
- PASS / FAIL, cycles, utilisation, tail, stalls: **simulated** (Icarus Verilog 12, RTL DUT from the Plan RAM to y_tile,
  behavioural AXI BFM; the planner and the front-end tier stage are modelled by the testbench). Inputs: **synthetic**
  (Run-8 synthetic, relocated) and **real** Qwen3-0.6B weights × real activations (3 Run-8 real cases, 48 + 3 Run-20 real runs).
  The BFM is not the KV260 PS (random 160–640 ns latency at the nominal profile).
- LUT / FF / LUTRAM / RAMB / DSP / LUT levels: **estimated** with Yosys 0.33 `synth_xilinx -family xcup` (CARRY4 cells,
  no placement or timing); LUT levels count adders as LUT ripple (Vivado uses CARRY8). Not Vivado numbers.
