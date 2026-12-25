# Run 39 (2026-12-25 PM): NM2, one BitSieve unit per rank / DIMM

Second near-memory item (BACKLOG NM2). Run 38 showed that one engine behind one DDR channel gains only through the host
link. Here every rank / DIMM gets its own unit (the A3 KV260 engine on the rank's own 64-b data path), the rows of every
matrix are split over the units, and the host (element-wise VU, control) talks to the units over the shared channel.

**Labels.** E1 / E3: [sim] Run-9 cycle-level engine model generalised to a row slice of h rows per tile (`nm_cycle.py`,
identical to Run 9 at h = 1 024: `python3 nm_cycle.py` runs the self-test) on real Qwen3-0.6B plans (token 0, all 28
layers); Qwen3-4B / Qwen3-8B use the shapes of their Hugging Face `config.json` and **proxy activations** (0.6B
activations of the same group concatenated over consecutive layers; 7 sampled layers scaled to the layer count). Token =
Run-11 op-level VU model (all Run-11 fixes), attention split by kv head over the units, link model below. LM head pass 1
is planned on a proxy input (layer-27 qkv-input activation, as Run 38). E2: [sim] Ramulator 2.1 (DDR4-2400R, 8 Gb x8,
64-b channel = one rank's data path, FR-FCFS, open row, MOP4CLXOR, trace front-end) on one unit's real read stream.
Nothing is a board measurement.

| file | what |
|---|---|
| `nm_cycle.py` | engine model with tile height h: column = h/2 B, SC = h B, reads <= 256 B, drain / reduce h/4 |
| `nm2_engine.py` | E1: Qwen3-0.6B / 4B / 8B × N3.0 / D4 × N 1, 2, 4, 8 × policy row / tile × DRAM rule run9 / flat -> `nm2_engine.json` (40 s, 2 CPUs) |
| `ram_check.py` | E2: Ramulator 2.1, h 1 024 / 512 / 256 / 128 -> `ram_check.json` (5 s) |
| `nm2_token.py` | E3: token model, HOST baseline, shared link (serial / overlap, broadcast / unicast, y 64-b / fp16), local vs split pass 2 -> `nm2_token.json` |
| `analyse.py`, `charts.py` | `analysis.json`, `tables.md`, R39_2, R39_3 |

Policies: **row** = each unit holds ceil(d_out / N) rows (64-row multiple) as tiles of height h <= 1 024 (balanced by
construction); **tile** = whole 1 024-row tiles round robin (a unit runs ceil(n_tiles / N) tiles). DRAM rules: **run9** =
bytes / (0.845 × 19.2 GB/s) + 3.77 ns per contiguous run (Run-9 calibration); **flat** = no run-start loss (what
Ramulator shows for these streams).

## Commands (repo root)
```
bash scripts/get_qwen3.sh; pip install --break-system-packages "tokenizers<0.23"
python3 sim/2026-12-07_run9_cycle_model/capture.py          # work/run9/acts.npz (~15 s)
git clone --depth 1 https://github.com/CMU-SAFARI/ramulator2 /home/claude/ram/ramulator2 && \
  (cd /home/claude/ram/ramulator2 && mkdir -p build && cd build && cmake .. -DCMAKE_BUILD_TYPE=Release && make -j2)
python3 sim/2026-12-25_run39_nm2_ranks/nm_cycle.py          # self-test vs Run 9
python3 sim/2026-12-25_run39_nm2_ranks/nm2_engine.py
python3 sim/2026-12-25_run39_nm2_ranks/ram_check.py         # RAMULATOR_PY=<ramulator2/python> if elsewhere
python3 sim/2026-12-25_run39_nm2_ranks/nm2_token.py
python3 sim/2026-12-25_run39_nm2_ranks/analyse.py
python3 sim/2026-12-25_run39_nm2_ranks/charts.py
python3 tools/runs/r39_fig1.py && node tools/drawio/render_dv.js diagrams/daily diagrams/daily/R39_1_NM2_Rank_Units_Hierarchy_F2.drawio
```

## Results (all in `tables.md`)
- Qwen3-0.6B, ctx 512: HOST 62.2 tok/s; N = 1 / 2 / 4 / 8 units 61.4 / 115.8 / 204.5 / 341.3 (5.5× at N = 8). Qwen3-8B
  [proxy]: 5.4 → 38.9 (7.2×). BitSieve / dense INT4 at equal N: 0.6B 1.18 → 1.08×, 8B 1.27 → 1.23×.
- Whole tiles instead of row slices: 0.6B N = 8 145 tok/s (72 % idle unit-time).
- Ramulator: 93.6–94.8 % of peak at every h; the Run-9 run-start rule is pessimistic for short slices (N3.0 67.5 % at h 128).
- Plan in every unit (Plan RAM words 175 KB vs x 201 KB per token). Local top-K + host merge costs ≤ 1 % vs a split pass 2.

## Caveats
- One unit per rank assumes the rank's data path is private to its unit (buffer-chip / rank-level NMP, as RecNMP / L3);
  a plain DDR4 DIMM does not offer that. The host-side baseline sees only the channel.
- The units are identical and deterministic, so the busiest unit is simulated, not N units in one DRAM model.
- x broadcast on a DDR channel needs a rank-broadcast write (not in JEDEC DDR4); unicast is in the sweep (−3 % at N = 8).
- 4B / 8B use proxy activations and sampled layers: their tiering is plausible, not measured.
