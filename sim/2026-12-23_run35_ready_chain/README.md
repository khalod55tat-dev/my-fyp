# Run 35 (2026-12-23 PM): review left-overs (a) + (b) — the LM-head ready chain and the reduce sum

RTL under test: `rtl/bs_gumbel.sv` (block 10: free-running 30-stage pipeline + 32-entry output FIFO + credit counter
instead of a global stall enable) and `rtl/bs_reduce.sv` (block 6: pair sums registered after the partial-y read, final
add one cycle later; queue reservation counts both reads in flight). Before = commit 3629fed (Run 34 RTL, `git worktree`).

Labels: [sim] Icarus Verilog 12 (Run-12 randomised AXI BFM); real = real Qwen3-0.6B tied head (Run-16 uniform-S planes for the
S2.0 screen, Run-16 per-row-S INT8 copy for pass 2, FP-model hidden state, prompt 'en' position 37; `work/run32/` from the
Run-32 `gen_vectors.py real`); synthetic = the committed Run-23/28/29/32 vectors; [est] Yosys 0.33, not Vivado.

## Commands (repo root)
```
git worktree add /home/claude/old34 3629fed                                   # Run-34 RTL for the before/after set
bash sim/2026-12-23_run35_ready_chain/sv/run_cmp.sh .                 new     # 46 runs on the Run-35 RTL
bash sim/2026-12-23_run35_ready_chain/sv/run_cmp.sh /home/claude/old34 old    # the same 46 runs on the Run-34 RTL
python3 sim/2026-12-22_run32_refine_core/gen_vectors.py real                   # work/run32 (needs models/qwen3-0.6b)
bash sim/2026-12-22_run32_refine_core/sv/build.sh work/run35/tbh2_big -Ptb_head2.MAXW=16777216
bash sim/2026-12-23_run35_ready_chain/sv/run_real.sh real_en_p37_S2_K512        # ~40 CPU-min each; run the two in parallel
bash sim/2026-12-23_run35_ready_chain/sv/run_real.sh real_en_p37_S2G_K128_T0.7
bash sim/2026-12-23_run35_ready_chain/sv/run_faults.sh                         # new planted faults (reduce 15, gumbel 7)
bash sim/2026-12-23_run35_ready_chain/synth/synth.sh rtl run35; bash .../synth/synth.sh /home/claude/old34/rtl run34
bash sim/2026-12-23_run35_ready_chain/synth/fanout.sh rtl run35; bash .../synth/fanout.sh /home/claude/old34/rtl run34
cd sim/2026-12-23_run35_ready_chain && python3 analyse.py && python3 charts.py
PART=1..4 bash scripts/ci_sv.sh                                                # full CI on the new RTL
```

## Files
- `sv/run_cmp.sh` (before/after set: tb_head2 20 runs, tb_core23 6, tb_head 8, tb_gumbel_rtl 6), `sv/run_real.sh`, `sv/run_faults.sh`
- `cmp_results.txt` (one line per run, prefixed new / old), `real_results.txt`, `fault_results.txt`, `ci_local.txt`
- `synth/` (`synth.sh`, `fanout.sh`, `fanout.py`, `chain_top.sv` = reduce → gumbel → topk wrapper; `run34/`, `run35/` outputs)
- `analyse.py` → `analysis.json`, `tables.md`; `charts.py` → `R35_2_ready_chain_results.png`, `R35_3_ready_chain_synth.png`
