# Run 44 (2026-12-28 AM): why bench cycle counts depended on earlier jobs

BACKLOG item "Bench cycle counts depend on earlier jobs" (new in Run 43). In the board-shell bench
(`sim/2026-12-24_board_shell/`) the same job took 1.5–5 % more or fewer cycles after different earlier jobs, so the
Run-43 cycle budget had to allow 3 % and missed small performance faults.

**Labels.** [sim] Verilator 5.054, `bs_shell` + `bs_core`, host = the real driver `sw/bitsieve.h`, DDR = the bench's
4-port model with the assumed timings fast / nominal / harsh (not KV260 measurements); every job draws from its own
random stream (seed, case, timing). Synthetic = Run-8 / Run-32 / Run-41 vectors; real = Qwen3-0.6B weights × Run-19
activations (`work/run41/real`, regenerated, git-ignored). [est] Yosys 0.33, not Vivado. No board.

## Result
- Cause: `rtl/bs_dispatch.sv` kept its round-robin pointer `rr` between jobs, so a job's first grants went to
  different slices after a different previous job. `rtl/bs_replay.sv`'s Plan RAM arbiter pointer `prr` has the same
  pattern but changes no cycle count (variant vP = v0 in all 414 jobs).
- Fix: both pointers are set to 0 at `start`. Results unchanged (bit-exact everywhere); Yosys bs_dispatch 473 → 491 LUT,
  10 LUT levels [est].
- E1 (`order.sh`): 69 synthetic jobs in list order, reversed and alone, seeds 1 / 2: Run-43 RTL 45 / 43 jobs differ
  (max 4.73 / 5.53 %); fixed RTL 0 / 0; fixed RTL = Run-43 RTL with a PL reset before every job in 69 / 69 jobs.
- E2 (`budget.sh`): exact budget (1.00 ×) on the Run-43 job set (16 synthetic + 7 real cases × 3 timings): unchanged RTL
  0 / 69 over in list order, reversed, and the 12-job CI subset alone; FAULT 17 54 / 54 h < 1 024 jobs over, 0 / 15
  false alarms at h 1 024, smallest overrun 0.17 % (22 jobs below 3 %, which a 1.03 budget misses).
- CI: `run.sh` budget is now exact (`CYCTOL=1.0`), `cycles_ref_ci.txt` regenerated; Icarus CI part 2 (incl. tb_core41
  `+CYCMAX` with 2-descriptor chains) 21 / 4, 0 unexpected.

## Commands (repo root)
```
python3 -m pip install verilator==5.54.0; apt-get install iverilog yosys
bash scripts/get_qwen3.sh && python3 sim/2026-12-26_run41_tile_height/gen_vectors.py real
bash sim/2026-12-28_run44_job_state/variants.sh          # obj_shell_v{0,D,P,2} from copies of rtl/ (work/run44/)
bash sim/2026-12-28_run44_job_state/order.sh             # E1 -> order/*.txt
(cd sim/2026-12-24_board_shell && bash build.sh shell && bash build.sh shell_f17_bs_lanes)
bash sim/2026-12-28_run44_job_state/budget.sh ref && bash sim/2026-12-28_run44_job_state/budget.sh exact   # E2
(cd sim/2026-12-28_run44_job_state/synth && bash synth.sh)
python3 sim/2026-12-28_run44_job_state/order_an.py; python3 sim/2026-12-28_run44_job_state/analyse.py; python3 sim/2026-12-28_run44_job_state/charts.py
PART=2 bash scripts/ci_sv.sh; bash sim/2026-12-24_board_shell/run.sh quick
```

## Files
`variants.sh`, `order.sh`, `order/` (per variant / seed / order: "case timing cycles"), `order_an.py` → `order.json`,
`budget.sh`, `cycles_ref44.txt`, `ref44_cases.txt`, `exact_ok_{fwd,rev,ci}.txt`, `exact_f17_{fwd,rev}.txt`,
`base_seed1.txt` (24-Dec h 1 024 cases, bit-exact; no per-job streams there, so not comparable job by job),
`synth/`, `analyse.py` → `analysis.json`, `tables.md`, `charts.py` → `R44_2_job_state.png`, `ci_part2.txt`,
`ci_board_quick.txt`. Bench changes: `cpp/bench.cpp` (`RESETJOB=1`), `build.sh` (`RTLDIR=… build.sh shell_v<name>`).
