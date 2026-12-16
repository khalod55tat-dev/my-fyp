# Run 26 (2026-12-16 AM): end-of-matrix imbalance — largest-unit-first dispatch in RTL (ORD 1) + Stream-K tail estimate

**Goal.** Runs 22–25 measured 2.4 % of real slice-cycles (o: 7.1 %) as end-of-matrix imbalance: three slices wait while
the fourth finishes the last scale-group unit. Test (a) a largest-unit-first order (LPT) in the RTL dispatcher and
(b) a Stream-K-style split of the matrix tail (unit-level model only), on real Qwen3-0.6B matrices.

## Commands (from the repo root)
```bash
apt-get install -y iverilog yosys                       # Icarus Verilog 12, Yosys 0.33
bash scripts/get_qwen3.sh                               # weights (git-ignored), only for the real vectors
python3 sim/2026-12-12_run20_rtl_replay/gen_vectors.py real   # -> work/run20/real (48 real matrix runs), ~1 min
cd sim/2026-12-16_run26_matrix_tail/sv
bash run_sv.sh real      # 36 real runs (N3.0/N3.5/S2.5) x ORD 0 / 1, 2 jobs, ~60 min -> ../cycles.csv ../attrib.csv ../sv_results.txt
bash run_sv.sh base      # Run-8 + relocated + STREAM cases with ORD 1
bash run_sv.sh faults    # planted faults 1-11 with ORD 1 (11 = scanner ignores the taken mask)
cd ../synth && bash synth.sh                            # Yosys: bs_dispatch ORD 0 vs 1
cd ../formal && bash fvrun.sh fv_dispatch_ord.sby main && bash fvrun.sh fv_dispatch_ord.sby f11   # SymbiYosys (Run-25 install notes)
cd ../../.. && python3 sim/2026-12-16_run26_matrix_tail/tailmodel.py   # unit-level model (fit to ORD 0, checked on ORD 1)
python3 sim/2026-12-16_run26_matrix_tail/analyse.py && python3 sim/2026-12-16_run26_matrix_tail/charts.py
python3 tools/runs/r26_fig1.py && node tools/drawio/render_dv.js diagrams/daily diagrams/daily/R26_1_Matrix_Tail_Dispatch_F1.drawio
```

## Files
| File | What |
|---|---|
| `../../rtl/bs_dispatch.sv` | parameter **ORD** (0 = plan order, Runs 20–25; 1 = largest unit first once the plan is complete): beats per unit summed from the snooped Plan RAM words, taken mask per tile, serial scanner; FAULT 11 |
| `../../rtl/bs_replay.sv`, `bs_engine.sv`, `bs_core.sv` | ORD passed down |
| `sv/tb_engine.sv`, `sv/build.sh`, `sv/run_sv.sh` | Run-22 testbench + `ORDP`; with ORD 1 the per-port order check is "tiles non-decreasing" (every other check unchanged) |
| `formal/fv_dispatch_ord.sv`, `.sby`, `fvrun.sh` | Run-25 dispatcher harness with ORD 1: D2' each unit exactly once per tile in any order, only complete units; **L1** a grant made after the plan is complete is a largest untaken unit (symbolic unit beats) |
| `synth/synth.sh`, `*_stat.txt`, `*_depth.txt`, `synth_summary.txt` | Yosys estimate |
| `tailmodel.py` → `tailmodel.json` | unit-level model: P0 plan order, P1 = ORD 1, P2 oracle LPT, P3 P1 + Stream-K tail split, perfect balance |
| `analyse.py` → `analysis.json`, `tables.md`; `charts.py` → `R26_2_dispatch_order.png`, `R26_3_slice_timeline.png` | summary and charts |
| `cycles.csv`, `attrib.csv`, `sv_results.txt`, `run_*.log` | regression output (CSV / ATT rows carry ORD after PF) |

## Labels
- PASS / FAIL, cycles, attribution: **simulated** (Icarus Verilog 12, RTL engine = replay + lanes + reduce, Run-12 randomised
  AXI read-slave BFM at the nominal profile, seed 7; not the KV260 PS). Inputs **real** (Qwen3-0.6B weights × Run-19 real_mini
  activations, layers 0 / 13 / 27 × qkv / o / gate;up / down × N3.0 / N3.5 / S2.5). D4 (dense, equal-size units) was left
  out to save time; the layer-0 D4 ORD-0 rows come from a first, aborted pass over all 48 runs.
- Policy comparison P2 / P3: **simulated with a behavioural unit model**, fitted to the RTL ORD-0 cycles and checked
  (not fitted) against the RTL ORD-1 cycles.
- LUT / FF / levels: **estimated** with Yosys 0.33 (not Vivado). Formal: **bounded** (ABC bmc3, symbolic inputs).
- Per-token ms: **estimate** from the simulated per-matrix cycles (engine only, mean of 3 layers × 28).
- Note: the container restarted once during the real regression; the remaining runs were restarted from the list
  (`run_real3.log`); results are per-run and unaffected.
