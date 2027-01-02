# Run 53 (2 Jan 2027 PM): steered or fixed reads when several words share one (A5-20)

Report: `research/reports/2027-01-02_Run53_PM_report.md`. Real Qwen3-0.6B weights, number formats of the shared-fetch engine, the 24 frozen test windows of Run 52, word 0 of every text in full precision for every format.

| Script | Does | Output |
|---|---|---|
| `common53.py`, `lad53.c` | passes of K words, column choice with free steps | |
| `screen53.py 2,13,24` | first look on single matrices: ladder steps, and a hybrid of INT4 plus finer planes (stopped after layer 13) | `screen53.json/.log` |
| `static53.py`, `dense3.py` | fixed bits per column, 7 or 8 levels at 3 bits (layers 2 and 13) | `static53.json/.log`, `dense3.json/.log` |
| `tune53.py <first> <last>` | tuned codes of all 112 matrices in five formats (two processes, about 35 min) | `work/run53/`, `tune53_0.json`, `tune53_14.json`, `tune_a.log`, `tune_b.log` |
| `quality53.py <0 or 1> <variants>` | whole model, one half of the windows each (`runq.sh` shows the call) | `work/run53/q*.npz`, `q0.log`, `q1.log`, `bits_q*.json` |
| `stats53.py` | means, ranges, paired ratios, budget of equal quality | `stats53.json/.txt` |
| `answers53.py <format>` | the 16 real answers with the real passes of text lookup, prompt included; `steer` uses the old ladder steps | `answers53.json` |
| `speed53.py` | words per second, one channel and 8 units | `speed53.json/.log` |
| `speed_one53.py 0 0.3`, `gain53.py` | one user with guesses; the table 'same quality, which is faster' | `speed_one53.json`, `gain53.json/.txt` |
| `stats_ans53.py` | paired ratios on the 16 answers | `stats_ans53.json/.txt` |
| `rtl53.py` | six real matrices with the tuned codes on the RTL, dense and steered | `rtl53.json/.txt` |
| `charts53.py`, `tools/runs/r53_fig1.py` | figures | `R53_2_steered_or_dense.png` |

Before the first run: as Run 52 (weights, `wikitext2_test_head.txt`, `texts49.py`, `mkdir work/run52`, `texts52.py`, then `git checkout` the two json files they rewrite), and `speed49.py acts`.
The calibration windows are drawn from the files of the container, so they differ a little from Run 52; none of them shares 24 words in a row with a test window.

Formats: `i4` INT4 with 15 levels; `d4`, `d3` fixed 4 and 3 bits with 16 and 8 levels and no zero; `s4:3.4` steered, 4 words per read, 3.4 bits; `s2` two words; `m4` four different texts;
`x4:3.0` mixed: qkv and gate/up as `d3`, o and down steered at 3.0 bits (`x2`, `x1` two and one word, `w4` four different texts); `y4:3.4` the same with `d4` and 3.4 bits.

`s4:3.7` and the other points near INT4 come from a second batch (`runb.sh`, `q0b.log`, `q1b.log`); `o4` = the old ladder steps 0, 3, 6, 10.

RTL: `rtl/sf/bsf_fixplan.sv`, inputs `dense` and `st2` of `bsf_engine`; cases `*_int4*` and `*_near*` in `../2026-12-29_arch1_rtl/vectors/`, fault FP = 3.
`dropped_pair_plane/`: the 3-bit read with a plane that holds one bit of two columns. Bit-exact (`rtl_with_pair_plane.txt`), +284 LUT per lane block [est], removed because dense 3-bit codes lose in the whole model. The patch applies to the commit before Run 53.
Two quality processes need about 5.5 GB together. Do not start Yosys or a Verilator build next to them (one of them was killed that way in this run).
