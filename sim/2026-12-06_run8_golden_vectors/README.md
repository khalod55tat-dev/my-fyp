# Run 8 (2026-12-06 PM): A3.1 golden model and RTL test vectors

**Goal:** a bit-exact golden model of every A3.1 RTL block, test-vector files the SystemVerilog testbenches can read, and a
full-model check on real Qwen3-0.6B weights and activations.

## Commands (from the repo root)
```bash
bash scripts/get_qwen3.sh                                   # weights (release asset, git-ignored)
pip install --break-system-packages tokenizers
python3 sim/2026-12-06_run8_golden_vectors/capture.py      # real activations -> work/run8/acts.npz (git-ignored), ~15 s
python3 sim/2026-12-06_run8_golden_vectors/replay.py       # full-model golden replay, 2 CPUs, ~9 min -> replay_results.json
python3 sim/2026-12-06_run8_golden_vectors/analyse.py      # -> analysis.json, tables.md
python3 sim/2026-12-06_run8_golden_vectors/balance.py      # slice dispatch policies -> balance.json, ~1 s
python3 sim/2026-12-06_run8_golden_vectors/gen_vectors.py  # -> vectors/ (+ vectors_summary.json), ~1 min
python3 sim/2026-12-06_run8_golden_vectors/charts.py       # -> R8_2..R8_4 PNGs
cd sim/2026-12-06_run8_golden_vectors/sv && bash run_sv.sh  # Icarus Verilog 12 (apt-get install iverilog) -> sv_results.txt, ~1 min
```

## Inputs
- Qwen3-0.6B BF16 weights (repo release), read one stacked matrix at a time by `wload.py` (memmap).
- Activations: FP forward of a fixed 59-token English prompt (in `capture.py`), inputs of all 112 linear groups at the last two positions (`capture_info.json`).
- Quantiser: RTN with the hardware scale format (8-bit s8 × FP16 super-scale), A3 §4. Activations INT8 per token.
- Points: N3.0 (M1, r_hi 0.05), N3.5 (M1, 0.10), S2.5 (M0), D4 (M3 dense). Budgets as in the accuracy model (`budgets()`).

## Files
| File | What |
|---|---|
| `../../model/golden/bitsieve_a3.py` | the A3.1 golden model (reusable; packer, front-end, planner, dispatch, AGU, router, lane, drain, reduce) |
| `capture.py`, `wload.py` | real-data preparation |
| `replay.py` → `replay_results.json` | 896 runs (112 matrices × 4 points × 2 tokens), every beat replayed; checks bit-exactness, tier map = `budget_masks_hw`, beat count |
| `analyse.py` → `analysis.json`, `tables.md` | widths, plan depth, AXI reads, balance, scale format, frac-field error |
| `balance.py` → `balance.json` | per-tile barrier vs matrix barrier vs LPT dispatch |
| `gen_vectors.py` → `vectors/` | test vectors ($readmemh); format in `vectors/FORMAT.md` |
| `sv/` | SystemVerilog reference package + 3 testbenches, `run_sv.sh`, `sv_results.txt` |
| `R8_2_widths.png`, `R8_3_dispatch.png`, `R8_4_axi_plan.png` | charts |

## Labels
- Bit-exactness, widths, plan entries, AXI reads, scale-format error: **measured** in software on **real** Qwen3-0.6B weights and activations (2 tokens of one prompt; a small sample).
- Worst-case widths: **analytic**.
- Slice efficiency: **simulated**, unit-level model (busy = max(beats, 256) cycles per scale group; no DRAM latency or HP-port effects). The cycle-level model (next item) refines it.
- `rel_err_vs_fp` in `replay_results.json`: GEMV output error vs FP32 for one token, not a model-quality metric.
