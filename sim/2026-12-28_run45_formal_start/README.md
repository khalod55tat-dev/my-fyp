# Run 45 (2026-12-28 PM): formal check "nothing survives a start"

BACKLOG item (new in Run 44): Run 44 found by bench that `bs_dispatch`'s round-robin pointer carried one job's history
into the next. This study checks the same property formally for every replay-control block, so that any such
register is found without needing the right job order in a bench.

**Property.** Two copies A and B of an unchanged RTL block. Both get `start` in the same cycle T0 and satisfy the
block's start contract at T0 (a condition on outputs only, e.g. "AGU idle"). From T0 on they get identical inputs
(every input free / symbolic). Assert: every output of A equals the same output of B in every cycle after T0
(data outputs only while their valid is high). A counterexample names an output that depends on state from before the
start. This is self-composition, the same two-universe construction as UPEC (DATE 2019) and AutoCC (MICRO 2023), applied
to a job boundary instead of a security-domain switch.

Two ways the copies get different pasts:

| mode | before the start | what a FAIL means |
|---|---|---|
| FREE | no reset; every flip-flop and memory word free in both copies; start at cycle 0 | candidate: the state may not be reachable |
| HIST | reset at cycle 0, then **independent** free inputs (incl. earlier starts) for H = 8 cycles; common start at 8 | real: a reachable history changes the job |

Labels: **[formal, bounded]** (BMC, ABC `bmc3`, to the depth given; "time-out" = no violation up to the frame reached).
Inputs are symbolic, not real-weight data. Parameters reduced as in Run 25 where the full size is too deep for BMC
(bs_dispatch MAXU 8, bs_agu / bs_router OUT 4, bs_planner G 8); the logic around start is the same.

## Commands (from `formal/`)
```
apt-get install yosys iverilog            # Yosys 0.33 (+ yosys-abc, yosys-smtbmc)
git clone --branch yosys-0.33 https://github.com/YosysHQ/sby && make -C sby install PREFIX=/usr/local
python3 gen_ns.py                         # writes fv_ns_<block>_<free|hist>.sv and ns_<block>_<mode>.sby
TMO=600 ./run_all.sh [ns_x.sby ...]       # 2 jobs in parallel; one RESULT line per job (see run_*.log)
python3 vcd_diff.py ns_<job>              # per cycle: every signal that differs between copy A and copy B
cd .. && python3 analyse.py && python3 charts.py
```
`fvrun.sh` runs one job and, on FAIL, replays the ABC witness with `yosys sim` to name the failing assertion
(`ns_<output>`) and write `engine_0/trace.vcd`. Blocks and contracts are listed in `BLOCKS` in `gen_ns.py`;
`bs_dispatch_r43.sv` / `bs_replay_r43.sv` (Run-43 RTL, before the Run-44 fix) and `bs_agu_r44.sv` (Run-44 AGU, before this
run's fix) are kept for the failing-first jobs. `bs_replay` itself is not checked: its 4 128-word Plan RAM is too large
for bit-level BMC (its `prr` fix is covered by Run 44's bench).

## Results
See `tables.md` (generated) and `R45_2_start_checks.png`. In short:
- Run-43 `bs_dispatch` fails at start + 3 in both modes (the Run-44 bug, found in 3 s); the current one is clean (HIST to start + 19).
- **New:** `bs_agu` kept `tau` (the tile index of its last unit) across a start. STREAM reads never load it, so their
  read tags carried the previous matrix's tile (HIST: start + 1). The stream merge ignores the field, so no result changed,
  but tags must not depend on history (trace comparison between board and model). Fixed: `tau <= 0` at start
  (`rtl/bs_agu.sv`); fixed AGU clean in HIST.
- FREE-only failures (HIST clean): `bs_router` (read / write pointer differ while empty), `bs_reduce` (a read still in
  the two-stage sum pipeline), `bs_planner` (an event pending while idle would override the start in the same cycle).
  These are invariants of reachable states, not bugs; they are written down as start contracts.
- Without the AGU start contract (slice idle), reads still outstanding change `arvalid`: by design.
- `bs_ctrl` (job = bs.cfg + bs.run while idle): the monitor counters take engine events in any controller state and `pb` keeps the last job's planned beats until START, so free events while idle change BEATS_PLANNED (FREE and HIST). The engine is idle between jobs; with the contract "engine events only between start and job_done" (`ctrl_c`) HIST is clean to start + 16; FREE then only shows `fr_on` set while idle (unreachable).
- `run_all.log`'s `ns_agu_free` line is the Run-44 AGU (run before the fix); `analyse.py` renames it `ns_agu_r44_free`. The fixed AGU's FREE job is in `run_b3.log`.

Regression after the AGU change: `PART=1 scripts/ci_sv.sh` 34 positive / 32 negative, 0 unexpected (`ci_part1.txt`);
`sim/2026-12-24_board_shell/run.sh quick` PASS with the exact cycle budget (`ci_board_quick.txt`); `scripts/lint.sh` 0 warnings.

## Files
- `formal/gen_ns.py`, `formal/fv_ns_*.sv`, `formal/ns_*.sby`, `formal/fvrun.sh`, `formal/run_all.sh`, `formal/vcd_diff.py`, `formal/run_*.log`
- `formal/bs_dispatch_r43.sv`, `formal/bs_replay_r43.sv`, `formal/bs_agu_r44.sv`
- `formal/cex/` counterexample diffs (`vcd_diff.py` output) of every FAIL job
- `analyse.py` → `analysis.json`, `tables.md`; `charts.py` → `R45_2_start_checks.png`; `ci_part1.txt`, `ci_board_quick.txt`
