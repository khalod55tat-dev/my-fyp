# Run 47 (29 Dec 2026 PM): column order (dropped) and read-aware weight codes (adopted)

Report: `research/reports/2026-12-29_Run47_PM_report.md`. Real Qwen3-0.6B weights, held-out text. Uses the code of `sim/2026-12-29_arch1_energy_basis/`.

| Script | Does | Output |
|---|---|---|
| `heat.py` | how often the ladder reads each column, calibration text | `work/run47/heat.npz` |
| `common47.py` | the column orders | |
| `predict.py` | share of the planes per column explained by the calibration mean | `predict.json` |
| `speed47.py`, `proxy47.py` | tok/s and output error per order | `speed47.json/.log`, `proxy47.json` |
| `readmix.py`, `scales.py`, `proxy_s.py` | read mix per column, read-aware scales, first test | `proxy_s.json/.log` |
| `readcode.py [damp] [dense]` | read-aware scales and codes for all 112 matrices | `work/run47/code_*.npz`, `readcode*.json/.log` |
| `ablate.py` | which error to pass on: read mix, plain average, 8 b only, 4 b only | `ablate.json/.log` |
| `kl47.py` | KL to full precision; `more` in the output name = 8 further windows | `kl_order`, `kl_code`, `kl_more`, `kl_mix` |
| `summary.py` | all 13 windows together | `summary.json/.txt` |
| `speed_code.py 2.6 3.1 3.3 3.4 3.5` | tok/s at the new budgets | `speed_code.json/.log` |
| `rtl_check.py 3.4` | new codes through the unchanged RTL, 6 real matrices, 2 memories | `rtl_check.txt` |
| `charts.py`, `tools/runs/r47_fig1.py` | figures | `R47_2_*.png`, `diagrams/daily/R47_1_*` |

Order: `heat.py`, `../2026-12-29_arch1_energy_basis/acts.py`, then the table from top to bottom. Needs `scripts/get_qwen3.sh`, `work/data/wikitext2_test_head.txt` (Run 7 README),
`pip install "tokenizers==0.23.3"` (1.0 has no `encode`), 8 GB RAM plus swap, about 2 hours on 2 CPUs.

Notes
- The K = 3 budget (3.3) in `speed_code.py` is interpolated, not measured.
- Dense 4-bit reads of our ±1 code give KL 0.67 on wiki, worse than plain INT4 (0.50), with or without error compensation. The code has no zero level. So `dense` is not a fair INT4 baseline; INT4 stays at 0.50 until it gets its own tuned quantiser.
- The code and notes windows depend on the installed numpy / Python and on the project documents, so absolute KL values move a little between runs. Every comparison here uses one set of windows.
