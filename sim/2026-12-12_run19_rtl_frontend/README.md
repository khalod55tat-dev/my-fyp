# Run 19 (2026-12-12 AM): first RTL blocks — front-end + planner, bit-exact against the A3.1 golden model

**Goal:** start the RTL with the two blocks that run once per token per matrix before replay (A3 §6.1 front-end,
§6.2 planner / coalescer), check them cycle by cycle against the golden model on synthetic and real Qwen3-0.6B cases,
measure their timing in cycles, and get a first resource / logic-depth estimate.

## Commands (from the repo root)
```bash
bash scripts/get_qwen3.sh                                         # weights (release asset, git-ignored), only for the real sets
pip install --break-system-packages tokenizers
apt-get install -y iverilog yosys                                 # Icarus Verilog 12, Yosys 0.33
python3 sim/2026-12-12_run19_rtl_frontend/capture.py              # real activations -> work/run19/acts.npz (~1 min)
python3 sim/2026-12-12_run19_rtl_frontend/gen_vectors.py          # vectors/ (+ work/run19/vectors_real), ~5 s
cd sim/2026-12-12_run19_rtl_frontend/sv && bash run_sv.sh real    # regression -> ../sv_results.txt, ../cycles_*.csv (~1.5 h with 'real')
cd ../synth && bash synth.sh                                      # Yosys estimate -> *_stat.txt, *_depth.txt (~3 min)
cd ../../.. && python3 sim/2026-12-12_run19_rtl_frontend/analyse.py   # -> analysis.json, tables.md, entries_hist.json
python3 sim/2026-12-12_run19_rtl_frontend/charts.py               # -> R19_2..R19_4 PNGs
python3 tools/runs/r19_fig1.py                                    # Figure R19.1 (F6)
```
CI: `scripts/ci_sv.sh` runs `tb_fe_plan` on the `run8` and `ci` sets (with 30 % Plan-RAM back-pressure) and all 6 planted faults.

## Files
| File | What |
|---|---|
| `../../rtl/bs_frontend.sv` | RTL block 1: abs8 + log-bin (×4), bin register, 4 partial histograms, Σ, two top-down scans, r = N − cum, pass-2 tier logic (prefix-count admit), tier FIFO |
| `../../rtl/bs_planner.sv` | RTL block 2: collector, run start/end vectors, lowest-bit search with cleared bits, event register, pending entry (θ merge, group_end, last) |
| `capture.py` | real activations (2 prompts × last 2 positions × 112 linear groups) |
| `gen_vectors.py` | vectors from `model/golden/bitsieve_a3.py`; asserts golden tiers = Run-8 `fe_tiers.hex` and golden plan = Run-8 `plan.hex` |
| `vectors/{ci,suite,run8,real_mini}/` | $readmemh sets (format in `vectors/FORMAT_RUN19.md`); `real` (1 792 cases) is generated into `work/` |
| `sv/tb_fe_plan.sv`, `sv/run_sv.sh` | testbench (scratchpad model, random Plan-RAM back-pressure, per-case cycle CSV) and regression |
| `synth/synth.sh`, `synth/*_stat.txt`, `synth/*_depth.txt`, `synth/history.json` | Yosys estimate (final RTL) and the v1 → v3 history |
| `analyse.py` → `analysis.json`, `tables.md`, `entries_hist.json` | cycle structure, token-level exposed front-end, entries per group, synthesis |
| `charts.py` → `R19_2_rtl_timeline.png`, `R19_3_synth_versions.png`, `R19_4_entries_per_group.png` | charts |
| `sv_results.txt`, `cycles_*.csv`, `run_sv.log` | regression output |

## Labels
- PASS / FAIL and cycle counts: **simulated** (Icarus Verilog 12, RTL; ideal 1-cycle scratchpad; random Plan-RAM back-pressure), on
  **synthetic** (suite, Run-8 synthetic) and **real** Qwen3-0.6B activations (Run-8 real cases, `real_mini`, `real`).
- Entries per group: **measured** from the golden plans of real activations.
- LUT / FF / LUT levels: **estimated** with Yosys 0.33 (`synth_xilinx -family xcup` for counts; `abc -lut 6` + `ltp` for depth).
  No placement, routing or timing analysis; Vivado numbers will differ. LUT levels count adders as LUT ripple (Vivado uses CARRY8).
- Token-level exposed front-end: simulated cycles × 4 ns, compared with the Run-9 engine time [sim].
