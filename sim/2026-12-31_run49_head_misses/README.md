# Run 49 (31 Dec 2026 AM): no more missed words in the word-cluster LM head

Report: `research/reports/2026-12-31_Run49_AM_report.md`. Real Qwen3-0.6B weights. Working data in `work/run49/` (not in git, about 1 h to rebuild).

| Script | Does | Output |
|---|---|---|
| `texts49.py` | freezes the 13 test windows of Runs 47 / 48; 64 new calibration windows, 40 new test windows (all from files installed in the container) | `ev13_ids.json`, `texts49.json` |
| `capture49.py`, `capture49.py ev13` | hidden states before the head | `work/run49/h_*.npy` |
| `chat49.py` | 32 short chats by the model itself | `chat49.json` |
| `tables49.py cluster`, `tables49.py old refit new two chat` | clusters, probes; score and probability of every tile at every test position | `work/run49/tab_*.npz` |
| `follow49.py new` | table "tiles that often follow a word" (only for the 5 716 words of the test texts) | `work/run49/follow_new.npy` |
| `rules49.py old refit new` | misses against tiles read, for every rule (float probes) | `rules49.json` |
| `end49.py` | is the end-of-answer word found? | `end49.json` |
| `quality49.py` | the whole head in hardware formats | `quality49.json` |
| `speed49.py acts`, `speed49.py` | tok/s | `speed49.json`, `speed49.log` |
| `draft49.py` | several guesses per pass (dropped) | `draft49.json` |
| `gen_real49.py` | real cases for the RTL bench `../2026-12-30_run48_cluster_head/sv/` | `vectors_real49.json`, `sv_real.txt` |
| `charts49.py`, `tools/runs/r49_fig1.py` | figures | |

Notes
- Heads: `old` = Run 48, `refit` = old clusters with new probes, `new` = clusters and probes from the varied text (used), `two` = two probe rows per tile (no gain), `chat` = `new` with chats in the fit (fewer tiles, more misses: no gain).
- Rules: `limit 10 next8 +4` = read tiles up to 10 logit units from the best one; tiles of all words of the text and the 8 tiles that often follow each word of the pass count as 4 units closer. `ctx<M>` = words of the last M tokens, `top512` = tiles that held a likely word in earlier passes.
- `sv_results.txt` = `RES=<file> bash run.sh` in the Run-48 bench (now with flags); `sizes.txt` = Yosys.
- A first `capture49.py` run was stopped by the memory limit; the `ev13` stage was repeated alone with a swap file.
- The test set `big` has the same kinds of files as the new calibration text (other files), so its miss counts flatter the new clusters. `gen` and the 13 windows do not have this problem to the same degree.
