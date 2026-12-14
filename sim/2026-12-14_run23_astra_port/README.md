# Run 23 (2026-12-14 PM): Astra port — six RTL corner-case fixes, each with a failing test first

One-time job from `research/INPUTS.md` (Khalid, 14 Dec): port the useful fixes of the Astra review (separate repo
`my-fyp-astra`, notes in the project `claude/fyp2/daily/ASTRA_PORT_NOTES.md`) into `rtl/`. Khalid merges both repos on
19–20 Dec, so every fix is its own commit (`git log --grep "Astra port"`).

| # | fix | RTL | test (fails on the Run-22 RTL, passes now) |
|---|---|---|---|
| 1 | Plan RAM 4 096 → 4 128 entries, 13-b addresses, full → err | bs_replay, bs_dispatch, bs_agu | `maxplan_d4096` (4 128 entries, 2 tiles) |
| 2 | empty plan: planner `empty` → dispatcher `plan_empty` → zero rows | bs_planner, bs_dispatch, bs_replay, bs_engine, bs_core, bs_ctrl | `empty_m0`, `empty_m1_2t` |
| 3 | planner `finishing`: done after the last word is accepted | bs_planner | `tb_planner_hold.sv` (last word refused 100 cycles) |
| 4 | reduce y_ready: 4-entry queue, slot reserved at read issue | bs_reduce, bs_engine, bs_core (`sb_ready`) | `tb_core23 +YBP=30/70` |
| 5 | Plan RAM read = one enabled synchronous port (block RAM) | bs_replay | Yosys: `synth/bs_replay_pre5_stat.txt` vs `_post5` |
| 6 | descriptor checks + RRESP bus errors, sticky err, irq on error | bs_ctrl, bs_core (`rresp`) | `tb_core23 +BAD=1..8`, `+RERR=1 +RERRID=5 +CHAIN` |

Not ported: REUSE_X (energy only), ZERO_ELIDE (turns the budget into a ceiling, changes C1), `bs_refine_agu` → BACKLOG.

## Files
- `gen_vectors.py` — golden corner-case vectors (Run-20 layout). Max-plan cases → `work/run23/vectors/` (git-ignored,
  8–17 MB DRAM images, rebuilt in ~4 s, also by CI); empty plans in `vectors/`. `vectors_summary.json`.
- `sv/tb_core23.sv` — Run-22 tb_core + `+YBP` (random scratchpad ready), `+RERR/+RERRID` (BFM RRESP = SLVERR),
  `+BAD=n` (invalid descriptor n), MAXW 2^20; `-DA23 -DA23R` connect the new ports `sb_ready` / `rresp`.
  `sv/build23.sh <out> [opts] [rtl dir]`. `sv/tb_planner_hold.sv` (planner alone, `+CASE`, `+HOLD`).
- `sv/run_pre.sh` — the new tests on the Run-22 RTL (snapshot of commit 04316ab in `work/run23/rtl_run22`) → `pre_results.txt`;
  `hold_pre.txt` = tb_planner_hold on the old planner.
- `sv/run_post.sh [new|base|real|hold|all]` — the same tests + base / real regression on the fixed RTL → `post_results.txt`,
  `post_cycles.csv`. `real` needs `work/run20` (`python3 sim/2026-12-12_run20_rtl_replay/gen_vectors.py real`, Qwen3 weights).
- `synth/synth.sh` — Yosys 0.33 estimates (not Vivado) before / after; `*_stat.txt`, `*_depth.txt`.
- `analyse.py` → `analysis.json`, `tables.md`; `charts.py` → `R23_2_fail_first_matrix.png`, `R23_3_real_cycles.png`.
- The shared BFM `sim/2026-12-08_run12_verif_kit/sv/axi_rd_bfm.svh` gained `rresp[]` (default OKAY) and `+RERR/+RERRID`.

## Commands (repo root)
```
python3 sim/2026-12-14_run23_astra_port/gen_vectors.py
bash sim/2026-12-14_run23_astra_port/sv/run_pre.sh
bash sim/2026-12-14_run23_astra_port/sv/run_post.sh all        # real part ~40 min on 2 CPUs
cd sim/2026-12-14_run23_astra_port/synth && bash synth.sh       # RTL=<dir> SUF=<suffix> for the "before" numbers
python3 sim/2026-12-14_run23_astra_port/analyse.py && python3 sim/2026-12-14_run23_astra_port/charts.py
```
Labels: every pass / fail and cycle count is [sim] (Icarus Verilog 12, Run-12 randomised AXI BFM); inputs synthetic
(golden-model corner cases, Run-8 synthetic) and real (Qwen3-0.6B weights × real activations, Run-20 set); LUT / FF /
RAM numbers are [est] (Yosys 0.33 synth_xilinx -family xcup, not Vivado).
