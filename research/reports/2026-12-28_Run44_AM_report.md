# BitSieve Run 44 · 2026-12-28 · AM · Why bench cycle counts depended on earlier jobs (and an exact cycle budget)

## Summary
- **Cause found.** The same job took 1.5–5.5 % more or fewer cycles after different earlier jobs (Run 43's open problem). The dispatcher (`rtl/bs_dispatch.sv`) kept its round-robin pointer from the previous job, so the first unit grants of a job went to different slices. The Plan RAM read arbiter in `rtl/bs_replay.sv` has the same pattern, but clearing it alone changes no cycle count.
- **Fix: both pointers restart at slice 0 when a job starts.** Results are unchanged (bit-exact everywhere). Cost: +18 LUT in bs_dispatch, still 10 LUT levels [est, Yosys].
- **Order independence** [sim]: 69 synthetic jobs (16 tile-height, 3 Run-8, 4 LM-head cases × 3 DDR timings) were run in list order, in reversed order and case by case. With the Run-43 RTL, 45 / 43 jobs differed (seeds 1 / 2; max 4.73 / 5.53 %). With the fix, 0 / 69 differ for both seeds, and every job equals the Run-43 RTL with a PL reset before each job.
- **Exact cycle budget** [sim]: on the Run-43 job set (16 synthetic + 7 real Qwen3-0.6B cases × 3 timings), the unchanged RTL is at exactly 1.00 × the reference in list order, in reversed order and as the CI subset alone. FAULT 17 (a performance-only fault) exceeds it in 54 / 54 h < 1 024 jobs, with 0 / 15 false alarms at h 1 024. Its smallest overrun is 0.17 %; Run 43's 1.03 × budget misses 22 of the 54 jobs. The CI budget is now exact.

## What I did
- Decision (unattended): the main item is the top unchecked near-memory BACKLOG item, "Bench cycle counts depend on earlier jobs" (Run 43). Push check OK. No catch-up needed: Run 43 is complete at 85370f4 / d016c66, and a later diagrams-index commit (d1c3625) is present. Not a Saturday, so no digest (the Week-5 digest is due Sat 2 Jan PM). No solid redraw is left (S1–S10 were done by Run 15).
- Bisection: a bench option `RESETJOB=1` resets the PL before every job, which makes the spread vanish, so the state is in the RTL and not in the bench. `grep` then found two round-robin pointers reset only by `rst_n`. Four RTL variants (v0 Run 43, vD dispatcher pointer cleared, vP Plan RAM arbiter pointer cleared, v2 both) were built from copies of `rtl/` and run over the same job orders.
- Code: `sim/2026-12-28_run44_job_state/` (`variants.sh`, `order.sh`, `order_an.py`, `budget.sh`, `analyse.py`, `charts.py`, `synth/synth.sh`, README). Bench: `sim/2026-12-24_board_shell/cpp/bench.cpp` (`RESETJOB`), `build.sh` (`RTLDIR=… build.sh shell_v<name>`), `run.sh` (exact budget), `cycles_ref_ci.txt` (regenerated). RTL: `rtl/bs_dispatch.sv`, `rtl/bs_replay.sv`.
- Regression [sim]: board-shell `run.sh quick` PASS (dcheck 1 M descriptors, cases, probe, faults, kv260 top, inj 1–10 all caught, exact 12-job budget). Icarus CI part 2 (incl. `tb_core41 +CYCMAX` with 2-descriptor chains): 21 positive / 4 negative, 0 unexpected. `scripts/lint.sh`: 0 warnings.

## Results

| RTL variant (board bench, per-job memory streams) | seed | jobs that differ between orders | max difference |
|---|---|---|---|
| v0 = Run 43 | 1 / 2 | 45 / 43 of 69 | 4.73 / 5.53 % |
| vP = Plan RAM arbiter `prr` cleared at start | 1 / 2 | 45 / 43 (identical to v0 in every job) | 4.73 / 5.53 % |
| vD = dispatcher `rr` cleared at start | 1 / 2 | 0 / 0 | 0 |
| **v2 = both (Run 44 RTL)** | 1 / 2 | **0 / 0**; = v0 with a reset per job in 69 / 69 | 0 |

| Exact budget, Run-43 job set (69 jobs) [sim] | over | false alarms (h 1 024) | caught (h < 1 024) |
|---|---|---|---|
| unchanged RTL, list order / reversed / CI subset (12 jobs) | 0 / 0 / 0 | – | – |
| FAULT 17, list order / reversed | 54 / 54 | 0 / 15 | 54 / 54 |
| FAULT 17 with Run 43's 1.03 × budget (for comparison) | – | – | 32 / 54 (22 jobs overrun by 0.17–2.99 %) |

- The fix changes individual job cycles, not their average. Against v0 in list order, 68 / 138 jobs changed, by −4.4 … +5.5 %, with a mean of −0.02 %. The new reference against the Run-43 reference is −0.30 % on average over the same 69 jobs [sim]. Pointer start 0 is therefore a convention, not a speed-up.
- Caveats: all numbers come from the bench's assumed DDR timings, not the KV260. The 24-Dec h-1 024 cycle lines that Run 43 matched are no longer identical: those 30 jobs stay bit-exact, but without per-job memory streams they cannot be compared job by job (`base_seed1.txt`). Icarus testbenches that start every job from reset (Runs 22–42) are unaffected; tb_core41 chains stay within their 1.03 budget.

![R44.2](../../sim/2026-12-28_run44_job_state/R44_2_job_state.png)

## Design changes
- A3 §6.3 dispatch-order bullet, new rule: **no arbitration or rotation state may survive from one descriptor to the next.** `rr <= 0` and `prr <= 0` at start. Also §10 Run-44 kit, §11 item 9, the version line and §12, in the project and in the repo `docs/`.
- Verification: the board-shell CI budget is exact (`CYCTOL=1.0`). A reference file now serves any subset or order of its jobs.
- Why it matters for near-memory work: a rank unit (A4) runs a stream of descriptors without resets. Per-job cycle counts that depend on history would blur the NM4 memory-side vs host-side comparison and any board latency measurement. The board's cycle count for one job can now be compared with the model and the bench directly.

## New in this run
- **Yu et al., AMMA: a multi-chiplet memory-centric architecture for 1M-context attention** ([arXiv 2604.26103](https://arxiv.org/abs/2604.26103)). 16 HBM cubes with compute logic dies run attention without a GPU. Cubes are grouped by KV head, and the KV cache is split by sequence inside a group. The output projection is resliced so that it needs a ReduceScatter instead of an AllReduce. Reported: 15.5× lower attention latency and 6.9× less energy than an H100 [their sim]. Why it matters: it is the HBM-level counterpart of A4's head-aligned units, and its sequence split within a head group is the (m, l)-merge option for models with n_kv < N (BACKLOG).
- **Liu et al., Endor: nearly-decode-only LLM reasoning on near-memory architecture** (DATE 2026, [PDF](https://past.date-conference.com/proceedings-archive/2026/DATA/653.pdf)). DIMM NMP with near-bank GEMV units and buffer-chip units for softmax and activations: 2.97× over an A100 and 2.52× over Hermes; the added hardware costs 1.17 mm² per DIMM (28 nm). Why it matters: it is a peer-reviewed DIMM-level design with the same bank / buffer-chip split that A4 assumes, and a direct related-work row for NM5.
- **Larson, Dickol, O'Brien (MediaTek), Performance verification of a complex bus arbiter using the VMM Performance Analyzer** ([Design & Reuse, 2010](https://design-reuse.com/articles/24477/bus-arbiter-verification-vmm-performance-analyzer.html)). Functional checks cannot show whether an arbiter meets its latency and bandwidth goals, so they record per-transaction timing and compare it across runs. Why it matters: it is the methodology reference for making cycle counts a checked output of the regression (our exact budget), as opposed to an informational number.

## What I need from Khalid
- Nothing new for this run. The standing requests stand: Vivado OOC results (`fpga/README.md` step 1), the Vivado version, the speed-table split, the near-memory definition with Dr Arnidza, and the full WikiText-2 test split.

## Next steps
- Next main item: HP read latency on the board. Prepare a timestamping STREAM probe (ARVALID → first RVALID per port, a histogram in the shell) so the KV260 measurement needs only a bitstream. Then the fp16 Y writer (A4 §7.2), toolflow per-unit packing, and NM4.
- New BACKLOG item: a formal check that every block's outputs after `start` do not depend on its state before `start` (a two-copy harness as in Run 25 with free pre-start state), so the next pointer of this kind is found by a solver rather than a bench.

## Sources
- AMMA: https://arxiv.org/abs/2604.26103
- Endor (DATE 2026): https://past.date-conference.com/proceedings-archive/2026/DATA/653.pdf
- Larson et al. 2010: https://design-reuse.com/articles/24477/bus-arbiter-verification-vmm-performance-analyzer.html
- Repo: `sim/2026-12-28_run44_job_state/`, `rtl/bs_dispatch.sv`, `rtl/bs_replay.sv`, `sim/2026-12-24_board_shell/`

<!-- FIGURES -->
