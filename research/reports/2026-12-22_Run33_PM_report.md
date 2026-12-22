# BitSieve Run 33 · 2026-12-22 · PM — Review follow-ups: CI in 4 parts, one-adder pipelined lane, scratchpad bounds check

Labels: [sim] Icarus Verilog 12 · [est] Yosys 0.33 (not Vivado) · [meas] measured wall time / GitHub API · [model] Python bit-level model. All inputs are synthetic or the committed Run-8 real Qwen3-0.6B vectors; no new real-weight runs.

## Summary
- **Decision (unattended):** the 22-Dec independent review (Opus 5.6, `research/reports/2026-12-22_Review_Opus56.md`) found that GitHub CI has not passed since Run 29, that the lane logic is about 31 % larger than needed, and that a too-large descriptor silently wraps the scratchpad. These are cheap, in-repo fixes that the review ranks second after Vivado (which only Khalid can run), so Run 33 does them before the firmware head run planned in Run 32 (now Run 34).
- **CI split:** `scripts/ci_sv.sh` now takes `PART=1..4` and the workflow runs the four parts in parallel (45-min limit each). Locally, every part passes: 74 positive and 63 negative checks, 0 unexpected [meas]. The slowest part is the Run-24 SoC firmware layer (1.07 M cycles), about 30 min locally on a shared CPU.
- **One-adder lane adopted:** `rtl/bs_lanes.sv` now uses the review's design: one 25-b add per lane behind two extra pipeline registers. It is bit-exact. An exhaustive model check of 33.6 M updates found 0 mismatches [model]. 26 / 26 engine and bs_core runs pass, faults 7–9 are caught, and 17 / 17 random bs_core cases pass [sim]. Cost: +2 cycles per matrix. Yosys estimate: **11 286 → 7 769 LUT per lane block (≈ 14 k LUT over 4 slices)** and 599 → 2 014 FF [est].
- **Scratchpad bounds check:** bs_ctrl now rejects a descriptor whose y / result region or x region would run past the scratchpad (parameters SPY / SPX; bs_soc sets 8 192 / 16 384). The tests were written to fail first: on the Run-32 RTL the bad descriptor ran and its addresses wrapped (FAIL); on Run 33 it is rejected with nothing read or written (PASS) [sim]. Cost: +91 LUT [est].

## What I did (code in `sim/2026-12-22_run33_review_fixes/`)
1. **CI** (`scripts/ci_sv.sh`, `.github/workflows/sv-regression.yml`): the checks are grouped into four parts. Part 1 = Runs 8–22. Part 2 = Runs 23 + 26 + the new bounds checks. Part 3 = the Run-24 SoC firmware layer. Part 4 = Runs 27–32. Each part writes its own results file and has its own minimum number of positive lines, and the workflow is a 4-way matrix. Local timings: `ci_local.txt`. GitHub run list before the change: `gh_runs_before.tsv`.
2. **Lane** (`rtl/bs_lanes.sv`): the prototype `sim/2026-12-22_review_opus56/bs_lanes_review.sv` is copied in, with a new header. Pipeline: S1 x bank select → SA operand bus + keep decision (registered) → SB decode / select / ≪2 / XOR into a 17-b operand register → SC one add.
   - `lane_equiv.py` checks the bit-level update exhaustively and produces the worked example.
   - `run_lane.sh engine|core|fuzz` compares the Run-32 and Run-33 RTL with the Run-21 tb_engine and the Run-23 tb_core23, and runs the review fuzz on new seeds (from 100).
3. **Bounds check** (`rtl/bs_ctrl.sv`, `rtl/bs_core.sv`, `rtl/bs_soc.sv`): y_end / x_end are computed and checked in START, and FAULT_CTL 14 turns the check off. `tb_core23.sv` gains `+BAD=9..11` and a `SPY` parameter (`-DA33`). The tests are run by `run_bounds.sh pre|post`.
4. **Yosys** (`synth/synth.sh`): bs_lanes and bs_ctrl, Run 32 vs Run 33, in the same recipe as Runs 21 and 32.
5. `analyse.py` → `analysis.json`, `tables.md`; `charts.py` → R33.2, R33.3; `tools/runs/r33_fig1.py` → R33.1.

## Results

### Scratchpad bounds check (tb_core23, syn_m1_d256) [sim]
| Test | Run-32 RTL | Run-33 RTL | Run 33 with the check off (FAULT_CTL 14) |
|---|---|---|---|
| BAD 9: y_dst 0xFE00 (y wraps past 64 Ki words) | FAIL: 392 reads, y written, JOBS 1 | **PASS: rejected in 11 cycles** | FAIL |
| BAD 10: x_src 0xFFF0 (x read wraps onto descriptors) | FAIL: ran, 12 plan writes | **PASS** | FAIL |
| BAD 11: y_dst 0x1E00 with SPY 8 192 (bs_soc size) | — | **PASS** | — |
| 4-tile qkv at SPY 8 192 / 2-descriptor chain (positive) | — | PASS / PASS | — |

### Lane: Run 32 vs Run 33 [sim, model, est]
- **Equivalence [model]:** every plane × code × INT8 x × latched sign × fresh flag, with 4 096 accumulator words: 33 562 624 updates, 0 mismatches.
- **Regression [sim]:** 26 / 26 Run-33 runs bit-exact. These are 14 tb_engine base cases, 9 runs of the 3 real Run-8 cases at nominal / harsh / ideal, and 3 tb_core23 chains with scratchpad ready at 80 %. Lane faults 7, 8 and 9 are caught. **17 / 17** random bs_core fuzz cases (new seeds 100–116, mixed modes / budgets / back-pressure / chains) pass; 40 were planned, and I stopped at 17 for time (≈ 1 case per minute with the slower lane simulation).
- **Cycles [sim]:**
  - 18 runs: +2 cycles (the two extra stages at the end of each matrix).
  - 3 STREAM runs: +0 (no lane involved).
  - 5 runs: −25 … +25 cycles (≤ 0.14 %). In these runs the random AXI / scratchpad back-pressure draws shift with the new timing.
- **Yosys [est]:**

| block | LUT | FF | LUTRAM (RAM32M16) | RAMB18 | DSP | LUT levels |
|---|---|---|---|---|---|---|
| lane block, Run 32 | 11 286 | 599 | 236 | 12 | 4 | 14 |
| lane block, Run 33 | **7 769** | 2 014 | 237 | 12 | 4 | 14 |
| bs_ctrl, Run 32 | 1 159 | 907 | 0 | 0 | 0 | 20 |
| bs_ctrl, Run 33 | 1 250 | 907 | 0 | 0 | 0 | 20 |

- **Caveats:**
  - The LUT-level estimate stays at 14, so whether the pipelining helps timing is not shown here; it needs Vivado.
  - FF rises by 1.4 k per slice (two 64-lane pipeline stages).
  - Icarus simulates the new lane about 30 % slower: real_L0_qkv took 19.1 s vs 14.5 s. That is a simulator cost only, but it is why CI part 3 (SoC) got long.
- **Area (review figure, updated) [est]:** per-block Yosys sum ≈ 85 k → ≈ 71 k LUT (≈ 60 % of the XCK26) before the VU, the AXI wrapper and the PS logic.

### CI [meas]
| Part | Contents | Local wall time | Positive / negative checks |
|---|---|---|---|
| 1 | Runs 8–22 | 285 s | 34 / 32 |
| 2 | Runs 23, 26 + bounds | 229 s | 19 / 2 |
| 3 | Run-24 SoC firmware layer | 1 784 s (CPU shared with another part) | 1 / 3 |
| 4 | Runs 27–32 | 425 s | 20 / 26 |

- **Before:** the single GitHub job took 10–11 min up to Run 28 and 19.9 min at Run 29. It was cancelled at 20.3 min on every push from Run 30 on (48a9020, 730d2e9, 328cb23, d17ea66) [meas, GitHub API].
- **After:** the GitHub result of this run's push is in the message.

## Design changes
- **A3 §6.5:** one adder per lane plus 2 pipeline stages (new RTL bullet with the bit rule a = ((o ≪ 1 | 1) + (dr ≪ 1 | nr)) ≫ 1).
- **A3 §7.1:** a new "Scratchpad bounds" paragraph (SPY / SPX; bs_soc 8 192 / 16 384).
- **A3 §10:** the Run-33 kit and the CI parts.
- Also updated: the A3 version line, §11 item 4 (bs_refine timing), and a dated line in §12.
- Both copies of A3 are updated: the project and the repo `docs/`.
- No interface change: bs_lanes ports are unchanged; bs_ctrl / bs_core gain only parameters, with defaults.
- **Not changed (review items left open):**
  - pipelining the bs_refine fp32 stage (finding 2);
  - the timing-risk paths in topk → gumbel → reduce ready and in the planner (finding 4);
  - the 40-b DDR base register (finding 7);
  - the speed-table restatement.
  - The review's fair speed split is worth adopting in the thesis: two-pass head 1.23×, tiering 1.33× (62.2 / 46.7 tok/s at ctx 512 [sim]). I left §9 as it is until Khalid confirms the framing.

## New in this run
- **Geens, Heldens, Dumoulin & Verhelst (KU Leuven), "Hardware Generation and Exploration of Lookup Table-Based Accelerators for 1.58-bit LLM Inference", arXiv 2604.25183 (Apr 2026).** https://arxiv.org/abs/2604.25183
  - What it is: an open Chisel generator and area model for LUT-based (multiplier-free) ternary MatMul, synthesised for 16 nm ASIC.
  - Finding: up to 2.2× less area than multiplier designs, and a large gain for FP16 activations but little for INT8.
  - Why it matters: our lanes are multiplier-free with INT8 x, which is the case where they find the least benefit. That supports the review's question whether the KV260's unused DSPs should do the lane work.
- **Yang et al., "SA4: A Comprehensive Analysis and Optimization of Systolic Array Architecture for 4-bit Convolutions" (FPL 2024).** https://sfu.ca/~zhenman/files/C40-FPL2024-SA4.pdf
  - What it is: they pack six 4-bit multiplications and two adds into one DSP48E2.
  - Finding: a naive integration becomes LUT-bound (74 % LUT on a 10×10 array) because of operand splitting and fetch logic. Shift-register fetchers and shared splitters recover 13.8× GOPS/DSP (Ultra96-V2).
  - Why it matters: moving our lane MACs to DSPs is not free in LUTs. Any DSP-lane experiment must count the operand-splitting logic.
- **cocotb's CI on GitHub Actions** (cocotb.org, Nov 2023). https://www.cocotb.org/2023/11/01/ci.html
  - Open-source simulators run on hosted runners, commercial ones on self-hosted runners, with PR latency down from more than 1 h to about 15 min.
  - Why it matters: a reference for the methodology chapter on how open-source HDL projects split long regressions.
- **HDLRegression (Inventas, FDF CERN 2025).** https://indico.cern.ch/event/1467417/contributions/6393970/attachments/3070854/5432627/HDLRegression_2025_fdf_cern.pdf
  - What it is: a Python regression runner with parallel test threads and re-runs of only the affected tests.
  - Why it matters: an option if our per-part shell script grows further. It does not list Icarus, so it stays a backlog note.

## Figures
<!-- FIGURES -->

## What I need from Khalid
- **Vivado OOC on `bs_lanes.sv` (now the one-adder version), then `bs_core.sv`.** The review rates this first, and it still decides more than any further simulation. The question is whether 7.8 k LUT per slice holds and whether the SC add meets 250 MHz.
- **Speed-table framing for Dr Arnidza:** may the thesis report the review's split (two-pass head 1.23× and tiering 1.33×, with dense INT4 also given the two-pass head) instead of the single 1.63×?
- For your Astra merge: bs_lanes now has 2 more pipeline stages (ports unchanged). bs_ctrl / bs_core gain parameters SPY / SPX and FAULT_CTL 14. tb_core23 needs `-DA33` for the new SPY parameter.

## Next steps
1. Run 34: the firmware run of the one-descriptor LM head on bs_soc (Run-32 next item). It also exercises the 8 Ki-word bounds: K 512 refine results need y_dst + 1 026 ≤ 8 192.
2. Pipeline the bs_refine fp32 stage (review finding 2).
3. Register the topk → gumbel → reduce ready chain (finding 4).
4. Week 3–4 digest on Sat 26 Dec PM.

## Sources
- Review report: `research/reports/2026-12-22_Review_Opus56.md` (project: `claude/fyp2/daily/2026-12-22_Review_Opus56.md`)
- [Geens et al., arXiv 2604.25183](https://arxiv.org/abs/2604.25183)
- [SA4, FPL 2024 (Yang, Lei, Fang et al.)](https://sfu.ca/~zhenman/files/C40-FPL2024-SA4.pdf)
- [cocotb CI on GitHub Actions](https://www.cocotb.org/2023/11/01/ci.html)
- [HDLRegression, FDF CERN 2025](https://indico.cern.ch/event/1467417/contributions/6393970/attachments/3070854/5432627/HDLRegression_2025_fdf_cern.pdf)
- Earlier context: [LUT-LLM, arXiv 2511.06174](https://arxiv.org/abs/2511.06174), [DSP-Packing, arXiv 2203.11028](https://arxiv.org/abs/2203.11028)
