# Run 51 (1 Jan 2027 PM): how precisely must the prompt be read?

Report: `research/reports/2027-01-01_Run51_PM_report.md`. Real Qwen3-0.6B weights. Working data in `work/` (not in git).

| Script | Does | Output |
|---|---|---|
| `prompt51.py <fp\|pass> <out> <gen\|win\|all\|new> <variants>` | prompt rows through the quantised engine, KL of the answer that follows | `kl_fp.json` (16 texts), `kl_new.json`, `kl_new2.json` (5 fresh windows), `kl_pass.json` (whole engine quantised), `fp1.log` to `fp6.log`, `pass.log` |
| `fast51.py`, `fast51.c` | column choice of `flow50.py` in C; run `fast51.py` alone for the check against numpy | |
| `fit51.py 14 18 21 24` | maps that guess the input of a late layer from an earlier state (closed form, calibration text) | `work/run51/ridge_*.npz`, `fit51.json/.log` |
| `stats51.py <out> <reference> <npz> ...` | paired ratios, bootstrap over texts | `stats_fp.json`, `stats_new.json`, `stats_pass.json` |
| `speed51.py <variants>` | prompt tok/s and time for 512 words | `speed51.json/.log` |
| `rtl_kv51.py` | passes that only store K and V, budgets 2.0 to 4.8 b/w and one fill map on the unchanged RTL | `rtl_kv51.txt/.json` |
| `first51.py <b/w> <variants>` | KL of the first answer word, 24 chat prompts, its pass at the given budget | `first51.json`, `first46.log` |
| `charts51.py`, `tools/runs/r51_fig1.py` | figure | `R51_2_prompt_budget.png` |

Before the first run: `work/data/wikitext2_test_head.txt` (Run 15 README), `../2026-12-31_run49_head_misses/speed49.py acts`, `../2026-12-29_run47_column_order/readcode.py` (19 min; then `git checkout` its `readcode.json`).
One variant on `all` takes about 5 min on 2 CPUs; variants that share their first layers share the work. The weights are converted layer by layer, so 8 GB RAM is enough for 7 variants.

Variant = `name@budget@S@fill@tail`, explained at the top of `prompt51.py`. Names in the results: `b34` = 3.4 b/w everywhere (A5 until now), `b30` / `b26` / `b22` = lower, `dn26` / `up26` = 3.4 → 1.8 and the reverse, `r40` / `r42` / `r46` = steeper slopes, `id21` / `rg18` / `rg21` / `rg24` = late layers only store K and V, input copied (id) or mapped (rg),
`...q` = map in the hardware weight format, `f21t` = the last 16 prompt words run every layer, **`k21q` = 4.6 → 2.2 b/w, map from layer 21 (adopted)**, `today` = today's engine, one word per pass.

Notes
- Mode `fp`: the answer runs in full precision, so the KL is caused by the prompt alone. Mode `pass`: the answer runs in the guess passes of Run 50, so the KL is the whole error.
- The last prompt word is not part of the prompt here: it gives the first word of the answer and runs as an output pass.
- Nothing reads the output of the last layer for a prompt word, so its o and FFN are skipped in every variant of the quality test. This changes nothing. In the speed table S = 28 means "not skipped".
- Order of the choices: shape and S on the 16 texts of `all`; the slope 4.6 → 2.2 on the 5 windows of `new`; then checked back on `all` and with `pass`.
