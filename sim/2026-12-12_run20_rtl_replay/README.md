# Run 20 (2026-12-12 PM): RTL blocks 3–4 — dispatcher, replay AGU + 4 KB splitter, stream router, STREAM merge

**Goal:** write the replay side of the KV260 engine up to the lanes (A3 §6.3 dynamic group dispatch and per-slice AGU,
§6.4 stream router and KV stream mode), check it beat by beat against the A3.1 golden model under the Run-12 randomised
AXI back-pressure, and get a first resource / logic-depth estimate.

## Commands (from the repo root)
```bash
apt-get install -y iverilog yosys                                  # Icarus Verilog 12, Yosys 0.33
bash scripts/get_qwen3.sh                                          # only for the real set (weights are git-ignored)
python3 sim/2026-12-12_run20_rtl_replay/gen_vectors.py run8 shift  # vectors/run8, vectors/shift (~5 s)
python3 sim/2026-12-12_run20_rtl_replay/gen_vectors.py real        # work/run20/real (48) + work/run20/real_shift (3), ~3 min
cd sim/2026-12-12_run20_rtl_replay/sv
bash run_sv.sh base; NJ=2 bash run_sv.sh real; bash run_sv.sh perf; bash run_sv.sh faults   # -> ../sv_results.txt, ../cycles.csv (~1 h)
cd ../synth && bash synth.sh                                       # Yosys estimate per block (~1 min)
cd ../../.. && python3 sim/2026-12-12_run20_rtl_replay/analyse.py  # -> analysis.json, tables.md
python3 sim/2026-12-12_run20_rtl_replay/charts.py                  # -> R20_2, R20_3 PNGs
python3 tools/runs/r20_fig1.py && node tools/drawio/render_dv.js diagrams/daily diagrams/daily/R20_1_RTL_Replay_AGU_Router_F6.drawio
```
CI: `scripts/ci_sv.sh` runs `tb_replay` on the 4 relocated cases, one Run-8 case and one STREAM case, and the 6 planted faults.

## Files
| File | What |
|---|---|
| `../../rtl/bs_dispatch.sv` | unit table from the planner's Plan RAM writes; round-robin grants (one per cycle, double-grant mask); ping-pong window τ ≤ tiles_done + 1; incremental tile offsets |
| `../../rtl/bs_agu.sv` | per slice: FETCH → LOAD → PREP → ISSUE; len = min(16, beats left, beats to 4 KB); ≤ 16 outstanding; 38-b read tag; STREAM: read k on slice k mod 4 |
| `../../rtl/bs_router.sv` | tag FIFO (16), beat labels (SC row / operand plane-type, column, beat / STREAM), group end, RLAST check |
| `../../rtl/bs_stream_merge.sv` | STREAM staging 2 × 256 B per slice (LUTRAM, 4 banks × 8 words), in-order cut-through drain to the 64-B VU FIFO |
| `../../rtl/bs_replay.sv` | top: Plan RAM 4096 × 32 + shared read port (round robin) + dispatcher + 4 × (AGU + router) + merge |
| `gen_vectors.py` | vectors from `model/golden/bitsieve_a3.py` (`plan`, `units`, `agu16`, `run_matrix`, `reference_int`); format in `vectors/FORMAT_RUN20.md` |
| `vectors/run8/`, `vectors/shift/` | golden reads for the 7 Run-8 cases; the 4 synthetic Run-8 cases with every region moved off its alignment (full case dirs) |
| `sv/tb_replay.sv`, `sv/run_sv.sh` | testbench (Run-12 BFM `axi_rd_bfm.svh`, behavioural lanes from `bs_ref_pkg.sv`) and regression |
| `synth/synth.sh`, `synth/*_stat.txt`, `synth/*_depth.txt`, `synth/v1/` | Yosys estimate (final RTL; `v1/` = first AGU and merge) |
| `analyse.py` → `analysis.json`, `tables.md`; `charts.py` → `R20_2_util_rtl_vs_run12.png`, `R20_3_real_util_synth.png` | summary and charts |
| `sv_results.txt`, `cycles.csv`, `vectors_summary.json`, `run_sv*.log` | regression output |

## Labels
- PASS / FAIL, cycles, port utilisation: **simulated** (Icarus Verilog 12, RTL DUT, behavioural BFM and lanes). Inputs:
  **synthetic** (Run-8 synthetic, relocated) and **real** Qwen3-0.6B weights × real activations (Run-8 real cases; 48 matrix
  runs of layers 0/13/27 from the Run-19 `real_mini` activations). The BFM is not the KV260 PS: latencies are random 160–640 ns (nominal).
- LUT / FF / LUT levels: **estimated** with Yosys 0.33 (no placement, routing or timing; LUT levels count adders as LUT ripple, Vivado uses CARRY8).
