# Run 50 (1 Jan 2027 AM): guessed words count less in the shared read

Report: `research/reports/2027-01-01_Run50_AM_report.md`. Real Qwen3-0.6B weights, the 16 real answers of `../2026-12-29_arch1_energy_basis/gen.json`. Working data in `work/` (not in git).

| Script | Does | Output |
|---|---|---|
| `passes50.py` | cuts the answers into the passes of text lookup; how often is each slot used, by length of the match | `passes50.json` |
| `flow50.py` | library: replay of those passes through the quantised model, wrong guesses included | |
| `proxy50.py`, `score50.py` | output error of single matrices for many score rules | `proxy50.json/.log`, `score50.json/.log` |
| `kl50.py <half> <out> <K> <variants>` | KL per output token (used rows only) | `kl50*.json`, `kl1.log` to `kl5_*.log` |
| `pool50.py` | both halves together, block bootstrap, paired comparisons | `summary50.json` |
| `speed50.py <variants>` | tok/s with shifts and budgets per match class | `speed50.json/.log` |
| `figdata50.py 13`, `charts50.py`, `tools/runs/r50_fig1.py` | figure | `figdata50.json`, `R50_2_guess_weights.png` |
| `alloc50.py` | first look at the KL by match class | |
| `sizes.txt` | Yosys, front-end (`../2026-12-29_arch1_rtl/synth/one.sh`) | |

RTL tests: `../2026-12-29_arch1_rtl/sv/run.sh real` (cases `k4_guess`, `k4_guess1`, `k2_guess`, `*_guess`; fault FF = 5).

Before the first run: `../2026-12-31_run49_head_misses/speed49.py acts`, then `../2026-12-29_run47_column_order/readcode.py` (about 17 min).
It rewrites `readcode.json`; restore that file afterwards, because one of its test texts is LOG.md, which changes.

Notes
- Variants: `name@shifts@budgets[@rule]`. Shifts: 5 groups for a match of 1, 2, 3-4, 5-8, 9+ words, one digit per slot. Rule `mx4` = largest + half of the rest. `today` = today's {8, 4, skip} engine at 3.0 b/w.
  In the results: `base` = sum at 3.4 b/w (Run 49), `base30` = sum at 3.0, `w30` = `mx4` and shifts at 3.0, `m30` = `mx4` without shifts, `s30` = shifts with the sum (**adopted**), `cls` = other budgets per match class, `one26` = one word per pass at 2.6.
- Exact part of the replay: a row sees the prompt, the used rows of earlier passes and the rows before it in its own pass. The prompt is read four words at a time at 3.4 b/w in every variant.
- The answers are those of the full-precision model, and the LM head, the norms and the attention arithmetic are in floating point.
- KL per token has a heavy tail: 1 % of the words hold 22 % of the sum. Compare variants only in pairs on the same words.
