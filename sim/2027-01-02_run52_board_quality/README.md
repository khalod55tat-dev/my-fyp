# Run 52 (2 Jan 2027 AM): quality of the board formats (DEF-1)

Report: `research/reports/2027-01-02_Run52_AM_report.md`. All 112 layer matrices of Qwen3-0.6B in the number formats of the board design (R4C / R4M, K = 1); LM head, norms, softmax and SiLU in floating point. Real weights, held-out text.

| Script | Does | Output |
|---|---|---|
| `board52.py` | the formats, fast; run alone = check against `kv260_r4/sim/fmt.py` | `check_board.txt` |
| `texts52.py` | 24 fresh test windows, frozen as token ids; 52 calibration windows | `ids52.json` |
| `tune52.py u` | tuned weight codes for both formats, same method and text (about 20 min) | `work/run52/u_*.npz`, `tune52.json/.log` |
| `quality52.py <out> <fresh or old> <variants>` | whole-model run, per prediction KL, top word, next word, loss | `work/run52/*.npz`, `*.log`, `bits_*.json` |
| `stats52.py <name> <parts>` | means, 90 % ranges from resampling whole windows, ratios | `stats_*.txt/.json` |
| `first52.py` | error of every matrix at word 0 against later words | `first52.txt/.json` |
| `gap52.py` | which read precision the error comes from | `gap52.txt/.json` |
| `speed52.py <obj> <plain or tuned>` | cycles on the R4M RTL, 4 matrix types x 5 layers x 3 tokens | `speed52_*.json` |
| `charts52.py` | figure | `R52_1_board_quality.png` |

**Variant names:** `i4` INT4, `a27` / `a30` / `a33` 2.7 / 3.0 / 3.3 bits with the column choice, `s36` INT4 with only the largest 90 % of the inputs, `x9` full-precision weights with 9-bit inputs. Suffix `u` tuned codes, `t` tuned without the first 4 words of each calibration text (wrong for INT4, kept to show it), `p` word 0 of each text in full precision.

Order: `bash scripts/get_qwen3.sh`; `work/data/wikitext2_test_head.txt` (Run 15 README); `../2026-12-31_run49_head_misses/texts49.py` (then `git checkout` its `texts49.json`) and `speed49.py acts`; then the table from top to bottom. About 2 h on 2 CPUs.
`texts49.py` draws from the files installed in the container, so the calibration windows differ from container to container. The test windows are frozen.

**Trap:** word 0 of a text has a few huge inputs, and every later word attends to it. Calibration that leaves the first words out (Run 47 did) makes a 4-bit format fail there: output error 0.137 at word 0 against 0.004 later. Keep these words in the calibration, or store the K and V of word 0 in full precision.
