# Run 17 (2026-12-11 AM): how cheap can the LM-head screen be? (+ the first-token error)

Questions:
1. BACKLOG "two-pass head follow-up (d)": with **every block at spec** (Run-16 path), can the pass-1 screen of the two-pass
   LM head use fewer columns than N3.0, and which K does it then need? Effect on quality (KL, greedy token) and on tok/s.
2. BACKLOG idea "first-token weight error" (Run 16): position 0 has 5–7× the KL of later positions. Does a per-token budget
   boost for position 0 fix it, and is it really the weights?

Labels: quality numbers are **measured** on **real Qwen3-0.6B weights** (teacher forcing, KL / top-1 against the FP model);
times are **simulated** (Run-9 cycle model for pass 1 on real plans; Run-11 op-level model for the full token).

## Commands (repo root; needs `bash scripts/get_qwen3.sh`, the WikiText-2 copy (see Run 15 README) and `work/run15/kmax.npy`)
```
python3 sim/2026-12-10_run15_vu_formats/kcal.py              # K-smoothing factors (2 min), if work/run15/kmax.npy is missing
python3 sim/2026-12-11_run17_head_screen/capture.py          # spec head inputs hn + FP hidden for the 4 windows (5 min, 4.5 GB)
python3 sim/2026-12-11_run17_head_screen/screens.py          # E1: 7 screens x 5 K, 1 980 positions (10 min, 4 GB) -> screens.json
python3 sim/2026-12-11_run17_head_screen/head_time.py        # E2: pass-1 ms, full-token tok/s, tracker load (1 min) -> head_time.json
python3 sim/2026-12-11_run17_head_screen/boost.py            # E3: position-0 budget boost (12 min) -> boost.json
python3 sim/2026-12-11_run17_head_screen/boost2.py           # E3b: weights vs INT8 activation at position 0 (15 min) -> boost2.json
python3 sim/2026-12-11_run17_head_screen/charts.py           # R17_2..R17_4 PNGs + tables.md
python3 tools/runs/r17_fig1.py                               # R17.1 (F2) -> diagrams/daily/
```

## Inputs
- Run 15: `hwlin.py` (A3 engine + §7.5 VU forward), `study.py` (windows, K smoothing), `kcal.py`.
- Run 16: `headspec.py` (uniform-S screen planes, per-row-S INT8 copy, exact screen / pass 2, greedy rule).
- Golden: `model/golden/bitsieve_a3.py` (budgets, front-end, `topk_reference`, timed `topk_tracker`), `model/golden/vu_a3.py`.
- Cycle models: `model/cycle/bitsieve_cycle.py` (+ `sim/2026-12-07_run9_cycle_model/common.py`, `calib.json`),
  `model/cycle/bitsieve_vu.py` with `sim/2026-12-08_run11_vu_token/engine_N3.0.json` / `engine_D4.json`.
- Text: Run-15/16 windows (WikiText-2 tokens 3072–4607 as 3 × 512, numpy `_function_base_impl.py` tokens 0–511; numpy 2.5.3), positions 16–510.

## Experiments
- **E1 `screens.py`**: screens N3.0 (A3 until now), S3.0, S2.5, S2.0, S1.5, S1.0 ({4,skip} at B b/w) and I4 (all columns 4 b),
  same uniform-S planes and golden scan; K = 32, 128, 256, 512, 1024. Per position: merged-logit KL, hardware greedy token
  vs FP argmax and vs the full INT8 head, recall, screen rank of the INT8-head / FP argmax. Reproduces Run 16 (N3.0, K = 128:
  0.2252 / 0.1987 vs 0.225 / 0.199).
- **E2 `head_time.py`**: pass-1 time per screen on 8 real spec head inputs (nominal / pessimistic DRAM), full-token tok/s at
  ctx 512 / 2048 (N3.0 layers, all Run-11 fixes), timed tracker with each screen's tile period. Reproduces Run 11 (57.9 tok/s).
- **E3 `boost.py` / `boost2.py`**: position 0 only at N4.0 / N5.0 / INT8 weights / FP weights; FP weights with INT8 x;
  N3.0 or INT8 weights with a 16-bit x (two INT8 engine passes). Six texts (Run-16 E4), positions 0–63, FP head.
  Reproduces Run 16 E4 (prompt A position 0: 0.874).

## Files
capture.py, screens.py, head_time.py, boost.py, boost2.py, charts.py, README.md, capture_info.json, screens.json,
head_time.json, boost.json, boost2.json, tables.md, *.log, R17_2_screen_pareto.png, R17_3_rank_cdf.png, R17_4_first_token.png.
Captured arrays stay in `work/run17/` (git-ignored).
