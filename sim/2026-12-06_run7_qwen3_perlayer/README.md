# Run 7 (6 Dec 2026 AM): Qwen3-0.6B validation, part 2

Per-layer × type allocation (112 matrices × 9 options), allocator fixes, and GPTQ-rounded planes. Real Qwen3-0.6B weights, simulated BitSieve datapath (same rules as Run 6). All numbers are **measured** in software. Report: `research/reports/2026-12-06_Run7_AM_report.md`.

| File | What |
|---|---|
| `run7lib.py` | Shared datapath model + pluggable quantiser (RTN / GPTQ), metrics, 2-D knapsack |
| `calib.py` | One FP pass over 16 calibration windows (2 048 tokens): per-matrix output-error proxy for every option, GPTQ Hessians, GPTQ t → `proxy.json`, `work/run7_gptq_t.npz`, `gptq_stats.json` |
| `study.py` | Phases U (uniform), P (28 block probes), L (per-layer plans at 2.5 / 3.0 / 3.5 b/w + cap 5), Q (GPTQ runs) → `results_run7.json` |
| `fix.py` | F1 family-corrected KL model, F2 low-bit floor, F1 + F2 |
| `tables.md` | All result tables and key deltas |

Commands (repo root first runs `bash scripts/get_qwen3.sh`):
```
cd sim/2026-12-06_run7_qwen3_perlayer
python3 prep_data.py         # builds work/data/run7_seqs.npz (wiki eval 0-7, calib 8-23, 4 code windows)
python3 calib.py 16          # ~15 min
python3 study.py U P L Q     # ~35 min
python3 fix.py
```

**Missing from the repo:** this run's push was refused. `prep_data.py`, `charts.py`, `tables.py`, `results_run7.json`, `proxy.json`, `gptq_stats.json`, the R7_*.png charts, the R7.1 F3 diagram, S3 v2 (F6) and the PDF are only in `BitSieve_Run7_commit.bundle`. The tables in `tables.md` hold every number.

Key results: at 3.0 b/w uniform nested N3.0 is the best plan (a low-bit floor makes the allocator return it); per-layer plans gain −20 % KL at 2.5 b/w and −6 % at 3.5 b/w (held-out); GPTQ t breaks the nested residual (r clips for 22–31 % of weights), so M1 uses RTN.
