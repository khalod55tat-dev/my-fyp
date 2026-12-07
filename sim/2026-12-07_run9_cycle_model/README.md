# Run 9 (2026-12-07 AM): cycle-level model of the KV260 engine

**Goal:** turn the A3.1 engine into tok/s for Qwen3-0.6B on the KV260 with a cycle-level model that uses the *real*
per-token burst lists of the golden model, and find what the RTL must provide: outstanding reads per HP port, dispatch rule,
front-end and reduce rates, scale stalls, slice count.

## Commands (from the repo root)
```bash
bash scripts/get_qwen3.sh                                   # weights (release asset, git-ignored)
pip install --break-system-packages tokenizers
python3 sim/2026-12-07_run9_cycle_model/capture.py          # real activations, 8 decode tokens -> work/run9/acts.npz (git-ignored), ~15 s
cd sim/2026-12-07_run9_cycle_model
python3 calib.py                                            # DRAM run-start penalty calibrated to Run 3 -> calib.json, ~5 s
python3 study.py                                            # E1-E5 -> results.json, ~2.5 min on 1 CPU
python3 charts.py                                           # R9_2..R9_5 PNGs
python3 tables.py                                           # tables.md
```

## Model (`model/cycle/bitsieve_cycle.py`)
Discrete-event, one event per 256-B (16-beat) AXI read, PL clock 250 MHz. Work units, run lengths and read counts come from
`model/golden/bitsieve_a3.py` (`front_end`, `plan`, `units`) on each token's real activations, so the burst list is exact.
- AR issue ≤ 1 read/cycle/port; at most **O** reads in flight per port (counted in 256-B reads: the PS slices HP bursts longer than
  16 beats and the issuing capability is ≤ 16, AMD wiki).
- DDR4: one shared FCFS server, sustained rate η·19.2 GB/s, + a penalty per read that starts a new run (row-miss proxy).
  Request/return latency L/2 each.
- Port + lanes: ≤ 1 beat/cycle/slice. Scale drain 256 cycles; unit n waits for the drain of unit n−2 (STALL_SCALE).
- Dispatch: dynamic, in (tile, group) order, no tile barrier (Run 8); a slice claims its next unit at its last issue (look-ahead).
- Front-end: descriptor fetch (L + 8) → pass 1 (d_in/4) → scan (15) → pass 2 + planner (4 columns/cycle); group g is dispatchable
  when its plan entries exist. Matrix end: last drain + last tile's reduce (1024/4 cycles).
- Engine only: VU work (norms, RoPE, attention, SiLU) is **not** modelled; we add the A3 §3.1 attention estimate (1.8 ms) where stated.

## DRAM bounds
| Model | η (sustained / peak) | run-start penalty | L |
|---|---|---|---|
| optimistic | 0.914 (Run 3, Ramulator dense) | 0 | 300 ns |
| **nominal** | 0.845 (Li et al., measured dense W4 on a KV260) | 3.77 ns, calibrated so N3.0 loses 3.25 % vs dense as in Run 3 | 300 ns |
| pessimistic | 0.845 | 28 ns (tRP + tRCD, every run start a row miss) | 600 ns |

The nominal calibration (fitted on N3.0 only) predicts S2.0 at 0.950 of dense efficiency; Run 3's Ramulator gave 0.95 — an independent check.

## Inputs
- Activations: FP forward of `model/qwen3np.py`, inputs of all 112 linear groups at 8 decode positions (4 from the Run-8 English
  paragraph, 4 from a short Python function), `capture_info.json`.
- Points: D4 (dense INT4), N3.0, N3.5, S2.5 (Run 6/7 menu) and P3.5 (Run 7 per-layer 3.5 b/w plan with the low-bit floor,
  read from `../2026-12-06_run7_qwen3_perlayer/results_run7.json`).
- LM head: tied 151 936 × 1024, 149 tiles (last tile padded), INT8 (M1 all hi) or INT4 (M3).

## Labels
All times and tok/s are **simulated** (cycle-level model) on **real** Qwen3-0.6B plans (real activations; byte counts are exact).
DRAM parameters are taken from the literature or calibrated to Run 3 (simulated); the HP latency is an assumption swept from
100 to 800 ns. The A7-Lite rows use Qwen3-0.6B for comparison only (it does not fit 512 MB at N3.0).

## Files
| File | What |
|---|---|
| `capture.py` | activations (8 tokens) |
| `common.py` | plans per token / point, LM head, config helper |
| `calib.py` → `calib.json` | DRAM run-start penalty |
| `study.py` → `results.json`, `study.log` | E1 points × DRAM bounds, E2 O × L, E3 ablations, E4 per group, E5 A7-Lite |
| `charts.py` → `R9_2_toks.png`, `R9_3_outstanding.png`, `R9_4_ablations.png`, `R9_5_timeline.png` | charts |
| `tables.py` → `tables.md` | tables used in the report |
| `../../model/cycle/bitsieve_cycle.py` | the reusable cycle-level model |
