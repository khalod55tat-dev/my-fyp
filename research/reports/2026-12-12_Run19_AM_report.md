# BitSieve Run 19 · 2026-12-12 · AM · First RTL blocks: front-end + planner, bit-exact against the golden model

## Summary

- **The RTL has started.** Today is the planned RTL start (about 12 Dec), so this run wrote the first two blocks of the engine in SystemVerilog: `rtl/bs_frontend.sv` (A3 §6.1, budget-exact tiering at 4 columns per cycle) and `rtl/bs_planner.sv` (A3 §6.2, planner and coalescer, one Plan RAM entry per cycle). Decision taken unattended: the run picked the RTL blocks over the next BACKLOG item, because Run 18 named them as the next step and every pre-RTL item is done.
- **Both blocks are bit-exact with the A3.1 golden model in every case.** That is 2,019 cases: 220 suite cases (44 Run-8 front-end cases × 5 mode/θ settings), the 7 Run-8 full-chain cases and 1 792 real Qwen3-0.6B cases (2 prompts × 2 tokens × 112 matrices × N3.0 / N3.5 / S2.5 / D4). Each one checks every tier word, the histograms, the scan result and every Plan RAM entry. They also pass with 30 % random back-pressure on the Plan RAM port, and all 6 planted faults FAIL [sim, Icarus].
- **Timing in the RTL [sim]:** the scan result is ready at d/4 + 19 cycles and the first Plan RAM entry at d/4 + 58 in every case. Replay can start at that point. Summed over a token that is 0.227 ms, or **1.96 % of the N3.0 engine time**. This agrees with the Run-9 cycle model's 2.3 % "front-end" loss, so the A3.1 overlap claim holds in real logic.
- **A timing problem was found and fixed.** The first versions had 15 (front-end) and 57 (planner) LUT levels between flip-flops, which is far too deep for 250 MHz. Three local changes bring this to **10 and 11 levels** with the same cycle behaviour: a bin register, a prefix-count admit and a run search that clears the bits it has found. The fixes also shrink the planner from 4.2 k to 1.7 k LUTs. The final estimate is front-end ≈ 2.6 k LUT / 1.2 k FF and planner ≈ 1.7 k LUT / 0.9 k FF, together ≈ 3.7 % of the XCK26 LUTs [est, Yosys, not Vivado].
- On real activations the planner needs at most 51 entries for one scale group. It plans a group faster than 4 slices can replay it in 100.00 % of groups [meas]. Both blocks are now in CI (20 positive and 19 negative checks).

## What I did
Code: `rtl/bs_frontend.sv`, `rtl/bs_planner.sv`; study `sim/2026-12-12_run19_rtl_frontend/` (the README has the commands). Diagram: `tools/runs/r19_fig1.py`.

1. **RTL block 1, `bs_frontend.sv`.** The pipeline is:
    - a scratchpad word of 4 int8 columns → 4 abs8 + log-bin encoders → **bin register**;
    - 4 partial histograms (15 bins × 13 b, flops) → Σ (1 cycle) → two top-down scans (N_hi, N_any; 15 cycles) → r = N − cum (1 cycle);
    - pass 2 re-reads x and makes 4 tier codes per cycle. The admit decision of each column compares the number of boundary-bin columns before it in the same word with the admit counter;
    - a 4-entry tier FIFO with valid/ready (reads are issued only when a slot is free);
    - M0 maps hi → 1; M3 forces every column to 1 and reports the scan as 0, as the golden model does.
2. **RTL block 2, `bs_planner.sv`.** The pipeline is:
    - a shift-register collector holds one 128-column group of {non-skip, hi} bits;
    - when a group is loaded, its run-start and run-end bit vectors are formed (s = c & ~(c≪1), e = c & ~(c≫1));
    - each cycle, the lowest remaining start bit and end bit are found with a log-depth prefix OR and cleared;
    - an event register (SC / RUN / group end / matrix end) feeds a **pending entry**. The pending entry applies θ merging (N0 only), group_end and last before it writes the 32-bit Plan RAM word.
3. **Vectors** (`gen_vectors.py`, format `vectors/FORMAT_RUN19.md`):
    - all sets come from `model/golden/bitsieve_a3.py` (`front_end`, `plan`, `plan_word`);
    - the generator asserts that the golden model reproduces the Run-8 `fe_tiers.hex` (44 cases) and the Run-8 `plan.hex` (7 cases);
    - real activations come from `capture.py`: an English prompt and a code prompt, last 2 positions, inputs of all 112 linear groups, INT8 per token.
4. **Testbench** `sv/tb_fe_plan.sv`:
    - a scratchpad model and random Plan-RAM back-pressure (+BP);
    - per-case checks of tier words, partial and total histograms, scan and Plan RAM entries;
    - a cycle CSV per case;
    - 6 planted faults through module parameters: scan `<` instead of `≤`, a stuck admit counter, a wrong bin edge, θ applied to N1, a lost `last` flag, an SC entry for an empty group.
    - `sv/run_sv.sh` runs the regression; `scripts/ci_sv.sh` now includes the `run8` and `ci` sets and all 6 faults.
5. **Synthesis estimate** (`synth/synth.sh`):
    - Yosys 0.33 `synth_xilinx -family xcup` for cell counts;
    - `synth` + `abc -lut 6` + `ltp` for the longest flop-to-flop path in 6-input LUT levels;
    - three versions of each block were compared (`synth/history.json`).
6. **New research:** a scan for recent FPGA / accelerator work on per-token column skipping and hardware top-K selection (see "New in this run").

## Results
### Regression [sim, Icarus Verilog 12]
| Check | Set / fault | Cases | Columns | Plan entries | Plan-RAM back-pressure | Mismatches | Result |
|---|---|---|---|---|---|---|---|
| positive | run8 BP0 | 7 | 7,680 | 893 | 0 % | 0 | **PASS** |
| positive | run8 BP30 | 7 | 7,680 | 893 | 30 % | 0 | **PASS** |
| positive | suite BP0 | 220 | 321,280 | 35,466 | 0 % | 0 | **PASS** |
| positive | suite BP30 | 220 | 321,280 | 35,466 | 30 % | 0 | **PASS** |
| positive | real_mini BP0 | 48 | 86,016 | 13,109 | 0 % | 0 | **PASS** |
| positive | real_mini BP30 | 48 | 86,016 | 13,109 | 30 % | 0 | **PASS** |
| planted fault | FAULT_FE=1 | 220 | 321,280 | 35,466 | 0 % | 96 | **FAIL** |
| planted fault | FAULT_PL=1 | 220 | 321,280 | 35,466 | 0 % | 4,804 | **FAIL** |
| planted fault | FAULT_FE=2 | 220 | 321,280 | 35,466 | 0 % | 19,956 | **FAIL** |
| planted fault | FAULT_PL=2 | 220 | 321,280 | 35,466 | 0 % | 216 | **FAIL** |
| planted fault | FAULT_FE=3 | 220 | 321,280 | 35,466 | 0 % | 2,618 | **FAIL** |
| planted fault | FAULT_PL=3 | 220 | 321,280 | 35,466 | 0 % | 24 | **FAIL** |
| positive | real[a] BP0 | 896 | 1,605,632 | 266,189 | 0 % | 0 | **PASS** |
| positive | real[b] BP0 | 896 | 1,605,632 | 264,823 | 0 % | 0 | **PASS** |
| positive | real BP30 | 1,792 | 3,211,264 | 531,012 | 30 % | 0 | **PASS** |

### Cycle structure [sim, RTL, ideal 1-cycle scratchpad]
| Point (from start) | Cycles | Note |
|---|---|---|
| scan result valid | d/4 + 19 (every case) | 2-cycle read + bin pipeline, Σ 1, scan 15, r 1 |
| first Plan RAM entry | d/4 + 58 (every case) | group 0 through pass 2 (32 cycles) + search + one held-back entry |
| front-end done | d/2 + 31 … 157 | the upper end is when the planner back-pressures pass 2 |
| planner done after the front-end | 5 … 65 (mean 28) cycles | the last group's search + flush |

Exposed front-end per token (start → first plan entry, summed over the 112 matrices of a token, mean of 4 real tokens) [sim]:

| Point | exposed ms / token | scan-only ms | engine ms (Run 9, nominal) | exposed share |
|---|---|---|---|---|
| N3.0 | 0.227 | 0.209 | 11.59 | 1.96 % |
| N3.5 | 0.227 | 0.209 | 13.29 | 1.71 % |
| S2.5 | 0.227 | 0.209 | – | – |
| D4 | 0.227 | 0.209 | 14.59 | 1.55 % |

![timeline](../../sim/2026-12-12_run19_rtl_frontend/R19_2_rtl_timeline.png)

Caveat: "exposed" here means start → first plan entry. The Run-9 model's 2.3 % also includes the fill of the first unit and the matrix tails, so the two numbers measure overlapping things. The RTL number is the part the front-end causes.

### Planner load on real activations [meas, golden plans of the 1 792 real cases]
| Point | groups | mean entries / group | p99 | max | groups > 28 entries | groups > 60 entries |
|---|---|---|---|---|---|---|
| N3.0 | 6,271 | 27.9 | 42 | 49 | 55.45 % | 0.00 % |
| N3.5 | 6,271 | 27.43 | 44 | 51 | 49.15 % | 0.00 % |
| S2.5 | 6,271 | 27.35 | 38 | 43 | 57.82 % | 0.00 % |
| D4 | 6,272 | 2.0 | 2 | 2 | 0.00 % | 0.00 % |


- The search stage needs (entries + 3) cycles per group in M0/M3 and (entries + 4) in M1. Pass 2 supplies a group every 32 cycles, and 4 slices consume one every ≥ 64 cycles on average (a unit is busy for at least the 256-cycle drain).
- When a group has more than 28 entries, the planner briefly back-pressures pass 2. This shows up as the spread of "front-end done". It costs nothing as long as the planner stays ahead of the slices.
- Margin: the deepest real group (51 entries) needs 55 search cycles against ≥ 64 for the slices. The analytic worst case (129 entries: alternating skip / non-skip with every non-skip column hi) needs 133 cycles, so on a pathological token the slices could wait for the planner. Real activations do not come close, and the Plan RAM decouples the two (the planner runs ahead by whole groups). If needed, a second search lane (N0 and N1 runs in parallel) halves this; not added now.

![entries](../../sim/2026-12-12_run19_rtl_frontend/R19_4_entries_per_group.png)

### Logic depth and size [est, Yosys 0.33, no place-and-route]
| Version | Block | LUT | FF | LUT levels (flop to flop) | What changed |
|---|---|---|---|---|---|
| v1 | bs_frontend | 2966 | 1167 | 15 | serial admit chain; histogram increment straight from the scratchpad data; r = N - cum in the last scan cycle |
| v1 | bs_planner | 4189 | 620 | 57 | two chained linear priority searches from a position register; decoded collector writes |
| v2 | bs_planner | – | – | 25 | start/end searched in parallel above the position (prefix-OR isolate) |
| v3 (final) | bs_frontend | 2635 | 1186 | 10 | bin register stage, prefix-count admit, separate r = N - cum cycle |
| v3 (final) | bs_planner | 1749 | 901 | 11 | found bits cleared (no position register), event register before the merge logic, shift-register collector |

Final: front-end 2635 LUT (2.25 % of 117 120), 1186 FF (0.51 %), 143 CARRY4; planner 1749 LUT (1.49 %), 901 FF (0.38 %); no BRAM or DSP (the 4 096 × 32 b Plan RAM is outside these blocks: 4 BRAM36 [est]).

![synth](../../sim/2026-12-12_run19_rtl_frontend/R19_3_synth_versions.png)

Caveats:

- ABC counts adders as LUT ripple; Vivado maps them to CARRY8 chains, which are much faster. The 10-level front-end path is the scan's 15:1 histogram mux + 14-bit add + compare, so it is mostly a carry chain on the real device.
- None of these numbers is a timing report. Vivado synthesis and timing at 250 MHz is the next check (see "What I need from Khalid").

## Design changes
No change to the architecture or to any interface; A3 is edited to record how the RTL implements §6.1 and §6.2 (version line, §6.1, §6.2, §10, §11 item 2, §12; project and repo `docs/`):

- §6.1: **pipeline register after the log-bin encoders** (+1 cycle of latency); pass-2 admit by **prefix count within the word** (no serial decrement chain); **r = N − cum in its own cycle** (the scan takes 15 + 1 cycles). Scan valid at d/4 + 19, first entry at d/4 + 58 [sim].
- §6.2: the planner as **collector → run-start/run-end search with cleared bits → event register → pending entry**. It writes one entry per cycle; a group costs entries + 3–4 cycles.
- Rejected: v1 linear priority searches (57 LUT levels) and the serial admit chain (15 levels).

## New in this run
- **SPDP: Unified Static–Dynamic Pruning for Efficient LLM Inference** (Kim, Lee, Do; PVLDB 19(11), 2026). https://arxiv.org/abs/2607.21985
    - What it does: combines static unstructured pruning with TEAL-style per-token activation thresholds that decide which weight columns to fetch at decode. It uses a tiled column bitmap format and GPU kernels (≈ 1.34× end-to-end TPOT).
    - Why it matters: it is the newest GPU-side example of per-token column skipping. The threshold is fixed, so the bytes per token float. BitSieve's selection is budget-exact and made in near-memory hardware. Add it to the related-work table next to TEAL and GRINQH.
- **Salca: a sparsity-aware accelerator for long-context attention decoding** (Fan et al., Fudan; ASIC, 28 nm). https://arxiv.org/abs/2604.24820
    - What it does: picks relevant KV positions with heavy-channel 2-bit keys and replaces exact top-K sorting with an **approximate histogram-based O(n) selection** (3.82× over A100 at about 2 % accuracy loss).
    - Why it matters: it is independent evidence that a histogram-and-scan selector, the same family as our front-end, is the right hardware primitive for top-K selection. It also supports reusing the front-end for SparQ-style K-cache selection (backlog). Our scan is exact for the budget, not approximate.
- **Kogge & Stone (1973)**, "A Parallel Algorithm for the Efficient Solution of a General Class of Recurrence Equations", IEEE Trans. Computers C-22(8):786–793. https://doi.org/10.1109/TC.1973.5009159
    - What it does: introduces the log-depth parallel prefix.
    - Why it matters: the planner's lowest-set-bit search uses it (prefix OR in 7 stages) instead of a 128-bit linear priority chain. Cite it in the RTL chapter.
- **Yosys** (Wolf, Glaser, Kepler, "Yosys – A Free Verilog Synthesis Suite", Austrochip 2013). https://research.jku.at/en/publications/yosys-a-free-verilog-synthesis-suite/ The tool behind this run's resource and depth estimates. State in the thesis that these are pre-Vivado estimates.
- Checked, not adopted: a persistent-state dataflow accelerator for linear-attention decode on an Alveo U55C (https://arxiv.org/abs/2603.05931). It covers recurrent-state models, not weight streaming.

<!-- FIGURES -->

## What I need from Khalid

- **Run Vivado on the two RTL files** (your Vivado version, part `xck26-sfvc784-2LV-c`, 250 MHz clock constraint, out-of-context): `rtl/bs_frontend.sv` and `rtl/bs_planner.sv`. Send back the utilisation and the worst negative slack. This gives the first real timing number, and it tells us whether the Yosys depth estimate (≤ 11 LUT levels) is trustworthy before the next blocks are written the same way.
- **Confirm the RTL conventions used here** before more blocks follow them: active-low asynchronous reset `rst_n`; valid/ready streams between blocks; `FAULT` parameters (default 0) for verification only; plain SV-2012 that also runs in Icarus. Also tell me if you want to write some of the RTL blocks yourself. The runs can then build the testbench and vectors for a block and leave the RTL to you.
- Still open: which simulator you will use (xsim / VCS / Questa); the Run 15–18 spec confirmations in INPUTS.md.

## Next steps

- **RTL blocks 3–4 (replay AGU + 4 KB splitter, stream router)** behind the Plan RAM, checked in the existing `tb_engine_axi` slot against the Run-8 `agu.hex` / `router_tags.hex` vectors and the Run-12 randomised AXI BFM.
- Then lanes + scale stage (Run-8 lane table, `acc_t0.hex`, `ypart_t0.hex`) so one slice runs a whole matrix in RTL.
- Week-2 digest: Saturday 12 Dec PM run.

## Sources

- SPDP (PVLDB 19(11), 2026): https://arxiv.org/abs/2607.21985
- Salca: https://arxiv.org/abs/2604.24820
- Kogge & Stone 1973: https://doi.org/10.1109/TC.1973.5009159
- Yosys (Austrochip 2013): https://research.jku.at/en/publications/yosys-a-free-verilog-synthesis-suite/
- Linear-attention decode accelerator (checked): https://arxiv.org/abs/2603.05931
- TEAL (context for SPDP): https://arxiv.org/abs/2408.14690
- SparQ Attention (backlog link for Salca): https://arxiv.org/abs/2312.04985
