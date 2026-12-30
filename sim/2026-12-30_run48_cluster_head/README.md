# Run 48 (30 Dec 2026 AM): LM head by word clusters

Report: `research/reports/2026-12-30_Run48_AM_report.md`. Real Qwen3-0.6B weights, 13 held-out windows; inputs of the head come from the quantised engine (A5 codes, K = 4, 3.5 b/w).

| Script | Does | Output |
|---|---|---|
| `capture.py` | final hidden states: 52 calibration windows, 13 held-out windows | `work/run48/h_*.npy` |
| `cluster.py act256` | equal-sized word clusters; `act` = by expected logit difference, `cos` = by direction (FlashHead's choice); number = rows per tile | `work/run48/lab_*.npy` |
| `contain.py cos256 act256 ...` | rank of the right tile, per probe kind | `contain.json` |
| `quality.py` | the whole head as in the RTL (9-bit x, 8-bit probes, ladder in the tiles, 512 rows per token re-read) against the shared screen of all rows | `quality_final.json` |
| `train_probe.py`, `probe_eval.py` | probes trained with a softmax loss: no gain over least squares, dropped | `train_probe.json`, `probe_eval.json` |
| `speed48.py 256:90:3:512 256:146:3:875 256:210:3:1471 256:309:3:1820` | tok/s; P = measured mean number of tiles | `speed48.json/.log` |
| `gen_vectors.py small / real`, `sv/run.sh [real]` | RTL `rtl/sf/bsf_head.sv` against the golden model | `sv_results.txt` |
| `model_vs_rtl.py` | speed model against RTL cycles | `model_vs_rtl.txt` |
| `synth/sizes.txt` | Yosys sizes (`../2026-12-29_arch1_rtl/synth/one.sh`, `NODEPTH=1`) | |
| `charts.py`, `tools/runs/r48_fig1.py` | figures (the histogram in the figure needs `work/run48/vec/wiki_k4/bins.npy` = `tile_bins()` of that case) | |

Notes
- Variant names: `act256:4:256:3:512:d12` = tiles of 256 rows, 4 tokens, at most 256 tiles, 3 b/w in the tiles, 512 rows re-read per token, distance limit 12 logit units. `mix` = four different texts, `loc` = each of 8 units picks its own tiles.
- `quality_dev.json` and `quality.json` are earlier rounds: fixed number of tiles, a cruder guess for the unread rows (their KL is too high), and 10-bit x in `quality_dev.json`. Word and sampler columns are valid.
- `contain.py` counts one token with a probe that also has a constant; the final probes have none.
- The rank of a tile is measured on every third or second position, so 0.1 % is 2 to 3 positions: small samples.
- The first RTL version used `bs_topk` for the tile choice. It was bit-exact, but the list took 4 400 cycles; the version here takes 410 to 470 and is ready while the front-end still works.
