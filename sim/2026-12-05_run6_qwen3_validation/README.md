# Run 6 (5 Dec 2026 PM): Qwen3-0.6B validation, part 1

First BitSieve check on a modern SwiGLU model. Real Qwen3-0.6B weights, simulated BitSieve datapath (INT8 per-token activations, G = 128, INT4 sign-magnitude + residual nibble, hardware Ckt-1 scan, LM head FP). All numbers are **measured** in software. Report: `research/reports/2026-12-05_Run6_PM_report.md`.

| File | What |
|---|---|
| `qwen3_study.py` | Phases U (12 uniform formats), A (20 isolated group × format runs), J (per-type 2-D knapsack plans, fit on H0, scored on H1 + code) |
| `results_run6.json` | All 36 results (KL / top-1 / PPL per half, fetched and stored bits, plan) |
| `charts_rebuilt.py` | Re-draws R6_2 and R6_4 from `results_run6.json` |
| `R6_2_uniform_formats.png`, `R6_4_allocation.png` | Charts |

Commands (repo root first runs `bash scripts/get_qwen3.sh`):
```
cd sim/2026-12-05_run6_qwen3_validation
python3 qwen3_study.py U A J     # ~55 min on 2 CPUs; needs work/data/run6_seqs.npz from prep_data.py
python3 charts_rebuilt.py
```

Text: 8 × 128-token windows of WikiText-2 raw test (first ≈ 131 KB, public GitHub copy), H0 = 0–3 fit, H1 = 4–7 held-out; 4 windows of numpy source (domain shift).

**Missing from the repo:** this run's push was refused. `prep_data.py`, `sanity.py`, the original `charts.py` / `tables.py`, the R6.1 F3 diagram, S1 v2 (F6) and the PDF are only in `BitSieve_Run6_commit.bundle`. Run 6's window recipe was not saved, so Run 7 re-built its own windows (`sim/2026-12-06_run7_qwen3_perlayer/`) and re-measured every baseline.

Key result: nested N3.0 halves dense-INT4 KL (0.216 vs 0.437) at 25 % fewer fetched bytes; {4,skip} at 2 b/w is not quality-feasible on Qwen3 (PPL 143).
