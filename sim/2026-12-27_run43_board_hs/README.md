# Run 43 (2026-12-27 PM): tile height hs in the KV260 board layer

BACKLOG item "hs in the board layer" (Run-41 follow-up b). Until now `rtl/board/bs_dcheck.sv` rejected every normal
descriptor with w6 ≠ 0 and sized the image regions for h = 1 024, so the board shell could not run a row slice although
`bs_core` has supported h = 1024 >> hs since Run 41.

**Labels.** [sim] Verilator 5.054, `bs_shell` + `bs_core` (the bench of `sim/2026-12-24_board_shell/`), host = the real
driver `sw/bitsieve.h`, DDR = the bench's 4-port model with the assumed timings fast (40–60 cycles), nominal (40–160,
ARREADY 90 % / RVALID 95 %, 54 B/cycle), harsh (20–300, 50 % / 60 %, 40 B/cycle), not KV260 measurements. Synthetic =
Run-41 random cases; real = Qwen3-0.6B weights × Run-19 activations (`work/run41/real`, regenerated, git-ignored).
[est] Yosys 0.33, not Vivado. No board.

## Changed
- `rtl/board/bs_dcheck.sv`: hs = w6[27:26] (normal descriptors), N0 / N1 / scale sizes ≫ hs registered in D_SIZE, result
  region n_tiles·h (19-b), n_tiles bound only by the region, normal descriptors keep w6[31:28] = w6[25:16] = 0; input nohs.
- `rtl/board/bs_shell.sv`: BUILD bit 18 (HS); nohs = planted fault 10.
- `sw/bitsieve.h`: `bs_desc_height`, `bs_desc_rows`, `BS_BUILD_HS`; `sw/bs_case.h`: rows = n_tiles·h.
- bench: `cpp/dcheck.cpp` (reference + generator with hs, `NOHS=1` negative check), `cpp/bench.cpp` (legal x / y placement
  fallback, `CYCREF` / `CYCOUT` / `CYCTOL` cycle budget with per-job memory-model streams, inj 10, 2 new bad descriptors),
  `build.sh shell_f<N>_<block>` (planted fault N of rtl/<block>.sv in a private copy), `run.sh` (+4 hs cases, inj 10, budget).

## Commands (repo root)
```
python3 -m pip install verilator==5.54.0
bash scripts/get_qwen3.sh && python3 sim/2026-12-26_run41_tile_height/gen_vectors.py real     # real cases
(cd sim/2026-12-24_board_shell && bash build.sh shell && bash build.sh dcheck && bash build.sh shell_f17_bs_lanes && bash build.sh shell_f16_bs_router)
for m in ref budget f16 inj base faults dcheck; do bash sim/2026-12-27_run43_board_hs/run_hs.sh $m; done
CYCTOL=1.0 bash sim/2026-12-27_run43_board_hs/run_hs.sh budget     # exact budget (rename outputs to *_exact.txt)
(cd sim/2026-12-27_run43_board_hs/synth && bash synth.sh)
python3 sim/2026-12-27_run43_board_hs/analyse.py && python3 sim/2026-12-27_run43_board_hs/charts.py
bash sim/2026-12-24_board_shell/run.sh quick                        # CI profile -> ci_quick.txt (copy)
```

## Files
`run_hs.sh`, `hs_cases.txt`, `cycles_ref.txt`, `budget_ok*.txt`, `budget_f17*.txt`, `fault16.txt`, `inj10.txt`,
`base_seed1.txt`, `faults.txt`, `dcheck.txt`, `ci_quick.txt`, `synth/`, `analyse.py` → `analysis.json`, `tables.md`,
`charts.py` → `R43_2_board_hs.png`.

## Open
Cycle counts of a job in the bench depend slightly on the jobs before it, even with per-job memory streams (the same
job differs by 1.5–5 % after different earlier jobs; cause not found, likely state kept between jobs). The budget therefore compares identical job
sequences and uses 1.03×; the exact budget gives 2 false alarms at h 1 024.
