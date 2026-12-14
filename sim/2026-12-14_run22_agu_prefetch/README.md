# Run 22 (2026-12-14 AM): AGU next-entry prefetch (measured, not adopted) + RTL block 7 (control FSM, descriptor fetch, monitor counters) + the first descriptor → x → y top (`rtl/bs_core.sv`)

**Goal.** (1) Test the Run-20 backlog item "AGU next-entry prefetch": does reading the next Plan RAM entry ahead of time
recover the 1–2 points of port utilisation the RTL lost against the Run-12 forced assignment? Measure where every
port cycle goes. (2) Write RTL block 7 (A3 §6.7 / §7.1–7.3) and the first top that runs a whole matrix from a descriptor
in the scratchpad: front-end → planner → engine → y_int in the scratchpad, with only the scratchpad and the HP ports
modelled.

## Commands (from the repo root)
```bash
apt-get install -y iverilog yosys                                   # Icarus Verilog 12, Yosys 0.33
bash scripts/get_qwen3.sh                                           # only for the real set (weights are git-ignored)
python3 sim/2026-12-12_run20_rtl_replay/gen_vectors.py real         # real vectors -> work/run20/real (48) + real_shift (3), ~1 min
cd sim/2026-12-14_run22_agu_prefetch/sv
bash run_sv.sh perf; bash run_sv.sh base; NJ=1 bash run_sv.sh real # tb_engine: PF A/B/C + attribution -> ../sv_results.txt, ../cycles.csv, ../attrib.csv
bash run_core.sh base; bash run_core.sh faults; bash run_core.sh real   # tb_core -> ../core_results.txt, ../core_cycles.csv
cd ../synth && bash synth.sh                                        # Yosys estimate: bs_agu PF 0/1/2, bs_ctrl, bs_frontend
cd ../../.. && python3 sim/2026-12-14_run22_agu_prefetch/analyse.py # -> analysis.json, tables.md
python3 sim/2026-12-14_run22_agu_prefetch/charts.py                 # -> R22_2, R22_3 PNGs
python3 tools/runs/r22_fig1.py && node tools/drawio/render_dv.js diagrams/daily diagrams/daily/R22_1_Ctrl_Core_Top_F6.drawio
```
Total ≈ 90 min of Icarus on 2 CPUs. No new vectors: the Run-8 / Run-20 / Run-12 sets are reused.

## Files
| File | What |
|---|---|
| `../../rtl/bs_agu.sv` | parameter **PF**: 0 = Run-20 entry pipeline (default, adopted), 1 = next-entry prefetch register, 2 = prefetch + preloaded address |
| `../../rtl/bs_ctrl.sv` | **block 7**: FSM IDLE → DESC → START → RUN → FLUSH → (next descriptor | DONE), descriptor registers, 64-b monitor counters 0–8 + 11 JOBS, `FAULT` 3 |
| `../../rtl/bs_core.sv` | **top**: bs_ctrl + bs_frontend + bs_planner + bs_engine; scratchpad port A (descriptor / x) and B (y, 4 rows per cycle); `FAULT_CTL` 1–3 |
| `../../rtl/bs_frontend.sv` | tier FIFO now also carries the word's x bytes (`t_x`) |
| `../../rtl/bs_lanes.sv`, `bs_engine.sv`, `bs_replay.sv` | x / tier RAM in 4 banks + 4-column write port (`x_we4`); `s_idle` per slice exported for SLICE_IDLE; PF passed down |
| `sv/tb_engine.sv`, `sv/build.sh`, `sv/run_sv.sh` | Run-21 testbench + `PFP` parameter + per-slice, per-cycle attribution (`+ATT=`): beat, lane stall, data in flight, entry pipeline, ping-pong window, plan not written, claim latency, finished (split in analyse.py into imbalance and the fixed tail) |
| `sv/tb_core.sv`, `sv/build_core.sh`, `sv/run_core.sh` | testbench for `bs_core`: descriptor chain (+CHAIN: the matrix twice, y at 0x0000 and 0x8000), every tier word, plan entry and y row checked, counters vs plan, irq, STREAM VU words |
| `synth/synth.sh`, `synth/*_stat.txt`, `*_depth.txt`, `synth.log` | Yosys estimate |
| `analyse.py` → `analysis.json`, `tables.md`; `charts.py` → `R22_2_attribution_prefetch.png`, `R22_3_core_real.png` | summary and charts |
| `sv_results.txt`, `cycles.csv`, `attrib.csv`, `core_results.txt`, `core_cycles.csv`, `run_*.log` | regression output |

## Labels
- PASS / FAIL, cycles, utilisation, attribution, counters: **simulated** (Icarus Verilog 12; RTL DUT, behavioural Run-12
  AXI read-slave BFM that is not the KV260 PS; tb_engine models the planner write stream and preloads x, tb_core models
  only the scratchpad and the HP ports). Inputs **synthetic** (Run-8, relocated) and **real** (Qwen3-0.6B weights × real
  activations: 3 Run-8 real cases, 48 + 3 Run-20 real matrix runs).
- LUT / FF / levels: **estimated** with Yosys 0.33 (`synth_xilinx -family xcup`; levels from abc -lut 6 with adders as LUT
  ripple). Not Vivado.
- Note: the tb_engine perf and real sets ran PF 0 / 1 / 2 binaries built from the final RTL; tb_core ran with PF 0 (adopted).
