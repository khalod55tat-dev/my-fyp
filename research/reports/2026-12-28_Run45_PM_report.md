# BitSieve Run 45 · 2026-12-28 · PM · Formal check: no register survives a start

## Summary
- **New formal check.** Two copies of an RTL block get different histories, then the same start and the same inputs, and every output must stay equal. The check is generated for 7 control blocks (`sim/2026-12-28_run45_formal_start/formal/gen_ns.py`, SymbiYosys + ABC) [formal, bounded].
- **It finds Run 44's bug by itself.** The Run-43 `bs_dispatch` (round-robin pointer kept between jobs) fails at start + 3 cycles, in 3 s, in both modes. The current `bs_dispatch` shows no violation up to start + 19 (HIST) / + 16 (FREE).
- **It found one more register: `bs_agu` kept `tau`** (the tile of its last unit) across a start. STREAM reads never load it, so their read tags carried the previous matrix's tile index (HIST: fails at start + 1). No result changed, because the stream merge ignores the field. It would still break a tag-level comparison of board traces with the model. Fixed: `tau <= 0` at start. The fixed AGU is clean to start + 19 (HIST) / + 20 (FREE).
- **The other failures are start contracts or unreachable states, not bugs.** These are: AGU reads still outstanding, router pointers that differ while the FIFO is empty, a reduce read in flight, a pending planner event, controller counters that take engine events while idle, and a stuck `fr_on`. All are written down as contracts. With the contracts, the router, reduce, planner, stream merge and bs_ctrl are clean to start + 10 … + 17 (HIST).
- Regression after the AGU change [sim]: Icarus CI part 1 gives 34 positive / 32 negative, 0 unexpected. The board shell `run.sh quick` passes with the exact cycle budget (12 jobs, 0 over 1.00 ×). Lint gives 0 warnings.

## What I did
- **Decisions (unattended):**
  - Main item: the top unchecked near-memory BACKLOG item, "Formal check: nothing survives a start" (new in Run 44). The item above it in Run 44's "next" line, the HP read latency, needs the board.
  - Push check OK. No catch-up needed: Run 44 is complete at 282f45d / e3653d2.
  - Monday PM: no digest (Week 5 digest on Sat 2 Jan PM). No solid redraw left (S1–S10 were done by Run 15).
  - GPT-2 / Qwen3 weights not downloaded: the formal work needs no weights.
  - Yosys 0.33 / iverilog came from apt, SymbiYosys from its yosys-0.33 tag (as in Run 25), Verilator 5.054 from pip.
- **Method.** This is self-composition: the two-universe miter of UPEC and AutoCC, applied to a job boundary. For each block, `gen_ns.py` parses the port list and writes a harness with copies A and B of the unchanged RTL.
  - Inputs are free. Before the start, each copy has its own inputs; from the start on, both get the same inputs.
  - The start contract is assumed on outputs only, for example "AGU idle".
  - Every output is asserted equal after the start. Data outputs are compared only while their valid is high.
  - FREE mode: no reset, and every flip-flop and memory word is free in both copies. This covers every history, but a failure may be an unreachable state.
  - HIST mode: reset at cycle 0, then 8 cycles of independent free inputs (including earlier starts), then a common start. A failure here is a reachable history.
  - Reduced parameters as in Run 25: MAXU 8, OUT 4, planner G 8.
  - `bs_replay` was not checked: its 4 128-word Plan RAM is too large for bit-level BMC. Its `prr` fix is covered by Run 44's bench.
- **Code** in `sim/2026-12-28_run45_formal_start/`:
  - `formal/gen_ns.py`: block list, contracts, gating;
  - `formal/fvrun.sh`, `formal/run_all.sh`;
  - `formal/vcd_diff.py`: prints, per cycle, every signal that differs between the copies; outputs in `formal/cex/`;
  - `formal/bs_dispatch_r43.sv`, `formal/bs_agu_r44.sv`: the old RTL, for failing-first;
  - `analyse.py` → `analysis.json` / `tables.md`, `charts.py` → R45.2;
  - figure: `tools/runs/r45_fig1.py`.
- **RTL:** `rtl/bs_agu.sv` (tau cleared at start).

## Results

| Block (harness) | FREE (any state) | HIST (reset + 8 free cycles) | reading |
|---|---|---|---|
| bs_dispatch, Run-43 RTL | **FAIL at start + 3** (gnt, 3 s) | **FAIL at start + 3** (3 s) | Run 44's rr bug, found formally |
| bs_dispatch ORD 0 / ORD 1 (now) | clean to + 16 / + 12 (time-out) | clean to + 19 (PASS) / – | – |
| bs_agu, Run-44 RTL | **FAIL at start + 1** (tq_tag) | **FAIL at start + 1** (8 s) | **new: tau survives into STREAM tags** |
| bs_agu, Run 45 | clean to + 20 (time-out) | clean to + 19 (PASS) | fixed |
| bs_agu without its contract | FAIL at + 1 (arvalid) | – | outstanding reads: contract "slice idle" |
| bs_router | FAIL at + 2 (err) | clean to + 10 (time-out) | FREE only: wp ≠ rp with an empty FIFO (unreachable) |
| bs_reduce | FAIL at + 1 (done) | clean to + 17 (time-out) | FREE only: read in the sum pipeline; contract "quiet 3 cycles" |
| bs_planner (G 8) | FAIL at + 1 (busy, done) | clean to + 17 (time-out) | FREE only: a pending event register while idle |
| bs_stream_merge | clean to + 12 (time-out) | clean to + 11 (time-out) | – |
| bs_ctrl (bs.cfg + bs.run) | FAIL at + 2 (stat_data) | FAIL at + 2 | counters take engine events in any state (contract) |
| bs_ctrl, engine events only in a job | FAIL at + 2 (stat_data) | clean to + 16 (time-out) | FREE only: fr_on set while idle (unreachable) |

All results are [formal, bounded] with symbolic inputs; "time-out" means no violation up to the frame the solver reached in 600 s. Full table: `tables.md`.

![R45.2](../../sim/2026-12-28_run45_formal_start/R45_2_start_checks.png)

- **Planner detail (not a bug, but fragile).** In `bs_planner`, the start's clearing assignments come before the event-register case in the same `always_ff`. An event still pending at a start, such as V_MEND, would therefore override `active <= 1` in that cycle. HIST is clean, because no pending event exists while the planner is idle. If the planner is ever restarted while busy, the start branch should move to the end of the block or into an `if / else`, as in `bs_dispatch`.
- **bs_ctrl detail.** `pb` (planned beats per tile) keeps the last job's value until START, and counters 1–3 / 5 count engine events in any controller state. This is harmless because the engine is idle between jobs (A3 §6.7). It is written down as the contract "engine events only between start and job_done".
- **Caveats:**
  - BMC is bounded. 10–20 cycles after the start cover the first grants, entries and reads of a job, but not a whole real matrix.
  - Histories are 8 cycles long in HIST mode; FREE covers longer ones but over-approximates.
  - Parameters are reduced as stated.
  - Not checked: bs_lanes, bs_frontend, bs_topk, bs_gumbel, bs_refine.

## Design changes
- `rtl/bs_agu.sv`: `tau <= '0` at start. There is no cycle or result change: CI part 1 and the board-shell quick run with the exact budget both pass.
- A3, in the project and the repo `docs/`:
  - version line;
  - §6.3 dispatch-order bullet: the Run-45 check and the start contracts;
  - §10: Run-45 kit;
  - §11 item 9;
  - §12.
- Rule (extends Run 44): **no register that reaches an output may survive a start unless the start contract makes it unreachable.** The contracts:
  - every AGU idle;
  - no router read wanted;
  - reduce quiet for 3 cycles;
  - planner / controller not busy;
  - engine events only inside a job.

## New in this run
- **AutoCC** (Orenes-Vera, Yun, Wistoff, Heiser, Benini, Wentzlaff, Martonosi, MICRO 2023), [paper](https://morenes.github.io/files/micro23_marcelo.pdf), [code](https://github.com/morenes/AutoCC). It automatically builds an FPV miter of two DUT copies that run different "victim" histories, converge at a flush, and must then show equal outputs. It works with SymbiYosys, and it found covert channels and RTL bugs in CVA6, Vscale, MAPLE and an AES accelerator. Our HIST mode is the same construction, with "flush" replaced by "start", so it is the method citation for this check.
- **UPEC** (Fadiheh, Stoffel, Barrett, Mitra, Kunz, DATE 2019), [DATE page](https://past.date-conference.com/proceedings-archive/2019/html/1082.html), [arXiv 1812.04975](https://arxiv.org/abs/1812.04975). It is the original two-instance property ("unique program execution") for finding state that leaks across a boundary in processor RTL. Background for the thesis's verification chapter.
- **Full temporal partitioning / fence.t** (Wistoff, Schneider, Gürkaynak, Heiser, Benini; arXiv 2202.12029), [arXiv 2202.12029](https://arxiv.org/abs/2202.12029). It clears all history-dependent core state on a context switch in CVA6 for < 1 % cost and makes switch latency history-independent. This is the same design rule we now apply per descriptor (rr, prr, tau), and it is evidence that the rule is cheap.
- BACKLOG ideas added: (1) the remaining blocks; (2) the fast failing-first jobs as a formal CI step; (3) the planner start-ordering hardening.

<!-- FIGURES -->

## What I need from Khalid
- Nothing new for this run. The most useful input is still Vivado (open request 1 in INPUTS: OOC of `bs_lanes`, `bs_planner`, `bs_refine`, `bs_kv260`).

## Next steps
- Run 46: the fp16 Y writer at the reduce output (A4 §7.2): final scale + fp16 RNE per row, Y packet header, golden + vectors. The HP read-latency item waits for the board.
- Follow-up (BACKLOG): the same two-copy check for bs_frontend / bs_lanes / bs_topk / bs_gumbel / bs_refine; the 3-s failing-first jobs (dispatch_r43, agu_r44) and one PASS job as a formal CI step.

## Sources
- Orenes-Vera et al., AutoCC, MICRO 2023: https://morenes.github.io/files/micro23_marcelo.pdf · https://github.com/morenes/AutoCC
- Fadiheh et al., UPEC, DATE 2019: https://past.date-conference.com/proceedings-archive/2019/html/1082.html · https://arxiv.org/abs/1812.04975
- Wistoff et al., full temporal partitioning (fence.t): https://arxiv.org/abs/2202.12029
- SymbiYosys (yosys-0.33 tag): https://github.com/YosysHQ/sby
- Run 25 formal kit (method base): `sim/2026-12-15_run25_formal_aqed/`; Run 44 report: `research/reports/2026-12-28_Run44_AM_report.md`
