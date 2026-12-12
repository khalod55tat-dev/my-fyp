# BitSieve Run 20 · 12 Dec 2026 (PM) · RTL blocks 3–4: dispatcher, replay AGU + 4 KB splitter, stream router, STREAM merge

Khalid Ahmed Elzubair Ahmed · FYP2, UTM · supervisor Dr Arnidza Ramli · prepared by the scheduled research run (Saturday PM, with the Week-2 digest)

Labels: **[sim]** simulated (Icarus Verilog 12, RTL DUT, behavioural AXI BFM and lanes) · **[meas]** measured from golden plans · **[est]** Yosys 0.33 estimate (not Vivado).

## 1. Summary
- **The replay side of the KV260 engine is written in RTL** (`rtl/bs_dispatch.sv`, `bs_agu.sv`, `bs_router.sv`, `bs_stream_merge.sv`, top `bs_replay.sv`). It is **bit-exact with the A3.1 golden model**: 117 / 117 runs PASS under the Run-12 randomised AXI back-pressure (466 789 reads and 7.46 M beats checked, including 51 runs on real Qwen3-0.6B weights and activations) and 6 / 6 planted faults FAIL [sim].
- **The testbench found one real bug** in the first dispatcher: a slice granted in one cycle still showed its request in the next, so it was granted twice and one unit of tile 1 was never read. Fixed with a one-line mask.
- **Port utilisation on real matrices: 0.855 on average** (o 0.77–0.79, qkv / gate;up 0.86–0.90) at the nominal profile. Against the Run-12 behavioural path with the golden slice assignment, the RTL is 1–2 points lower at the nominal / ideal profiles and **5 points higher under harsh back-pressure** (dynamic dispatch absorbs slow ports) [sim].
- **Small and shallow:** 4 slices + dispatcher + merge ≈ 3.9 k LUT / 5.0 k FF (3.4 % of the XCK26 LUTs) + 4 RAMB36 [est]. Two fixes from the first synthesis: the STREAM staging moved from flops (16 k FF) to LUTRAM, and the AGU's length / end tests got their own register stage. The AGU's longest paths (13 LUT levels in Yosys' metric) are plain 32-bit additions, which Vivado maps to carry chains.
- **Spec additions (A3 §6.3, §6.4):** a shared Plan RAM read port with a round-robin arbiter, an explicit `tiles_done` input for the ping-pong window, the keep decision moved from the router to the lanes, and LUTRAM staging. No change to the descriptor or DRAM layout.

## 2. What I did
Decision (unattended): the next RTL item from Run 19 (blocks 3–4) is the main item; it is Saturday PM, so the run also builds the Week-2 digest.

| Step | Where |
|---|---|
| RTL: dispatcher (unit table snooped from the planner's Plan RAM writes; round-robin grants; ping-pong window; tile offsets by addition) | `rtl/bs_dispatch.sv` |
| RTL: AGU per slice (FETCH → LOAD → PREP → ISSUE; len = min(16, beats left, beats to the 4 KB boundary); ≤ 16 outstanding; 38-b tag per read; STREAM read k on slice k mod 4) | `rtl/bs_agu.sv` |
| RTL: router (16-entry tag FIFO; labels SC row / operand plane type, column, beat / STREAM; group end; RLAST check) | `rtl/bs_router.sv` |
| RTL: STREAM merge (2 × 256 B staging per slice, in-order cut-through drain to the 64-B VU FIFO) and the top with the Plan RAM | `rtl/bs_stream_merge.sv`, `rtl/bs_replay.sv` |
| Vectors from the golden model (`plan`, `units`, `agu16`, `run_matrix`, `reference_int`): reads with unit ids for the 7 Run-8 cases; 4 synthetic cases with every region moved off its 4 KB / 256 B alignment; 48 real matrix runs (layers 0/13/27 × 4 groups × N3.0 / N3.5 / S2.5 / D4, real weights, Run-19 activations) + the 3 real Run-8 cases relocated; the Run-12 STREAM cases | `sim/2026-12-12_run20_rtl_replay/gen_vectors.py`, `vectors/FORMAT_RUN20.md` |
| Testbench: DUT on 4 ports of the Run-12 BFM; planner modelled by writing the plan at a random 50 % rate from the start (overlap); behavioural lanes / scale / reduce consume the DUT's labels; checks every read, unit contiguity and claims, no read before a unit's plan entries exist, every beat label, the ping-pong window, final y; STREAM: every VU word | `sv/tb_replay.sv`, `sv/run_sv.sh` |
| Yosys estimate per block; analysis; charts; Figure R20.1 (F6) | `synth/synth.sh`, `analyse.py`, `charts.py`, `tools/runs/r20_fig1.py` |
| CI: tb_replay on 4 relocated + 1 Run-8 + 1 STREAM case and 6 planted faults (now 26 positive, 25 negative checks, all as expected) | `scripts/ci_sv.sh` |

## 3. Results

### 3.1 Regression [sim]
| Set | Runs | PASS | What it exercises |
|---|---|---|---|
| Run-8 cases (3 seeds) + perf profiles | 45 | 45 | 4 synthetic + 3 real cases, M0 / M1 / M3, θ = 2 with promotion, 1–2 tiles |
| relocated synthetic (3 seeds) | 12 | 12 | reads that start mid-chunk and are cut to 13 / 3 / … beats at 4 KB |
| real Qwen3-0.6B (48) + real relocated (3) | 51 | 51 | real plans and weights; gate;up has 6 tiles, so the ping-pong window is exercised |
| STREAM (3 seeds) | 9 | 9 | read k on port k mod 4, in-order VU FIFO |
| planted faults (1 no 4 KB split, 2 N1 uses N0 base, 3 unit end on the wrong read, 4 SC row ignores the beat, 5 wrong tile stride, 6 drain does not wait for beats) | 6 | 6 / 6 FAIL | each caught by at least one case |

### 3.2 Read-path utilisation [sim]
| Case | ideal RTL / Run 12 | nominal | harsh | 4 outstanding |
|---|---|---|---|---|
| real L0 qkv N3.0 | 0.955 / 0.970 | 0.863 / 0.873 | **0.461 / 0.406** | 0.447 / 0.450 |
| real L13 o N3.5 | 0.883 / 0.904 | 0.799 / 0.814 | **0.426 / 0.381** | 0.416 / 0.416 |
| real L27 down S2.5 | 0.927 / 0.942 | 0.840 / 0.846 | **0.445 / 0.393** | 0.431 / 0.436 |

Run 12 replayed the golden dispatcher's slice assignment; the RTL decides at run time. Under harsh random back-pressure the slice that happens to be slow takes fewer units, so utilisation rises by 5 points; with gentle back-pressure the RTL loses 1–2 points, most likely from the per-entry Plan RAM fetch (FETCH → LOAD → PREP before the first read of each entry) when entries are short. With 4 outstanding reads the result equals Run 12 (≈ 0.43), so the 16-outstanding rule of A3 §6.3 stands.

Real matrices (nominal, Figure R20.3): qkv / gate;up 0.86–0.90, down 0.83–0.89, **o 0.77–0.79** (16 units on one tile for 4 slices: the matrix tail, as in Run 9). First read 12–97 cycles after the matrix start; in 78 of the 84 runs with the plan written in parallel, replay began before the plan was complete (overlap works). Plan RAM port conflicts ≤ 0.09 % of cycles; worst slice carries 1.14× the mean beats.

STREAM (VU words per cycle; 1.0 = 64 B/cycle): 256 KB 0.96, 16 KB 0.61, 9 KB 0.48. Short streams are latency-bound, as in Run 12.

### 3.3 Resources [est, Yosys 0.33, not Vivado]
| Block | LUT | FF | LUTRAM | LUT levels |
|---|---|---|---|---|
| AGU (one slice) | 395 | 282 | – | 13 (32-b adds; v1: 13 via a stream compare) |
| router (one slice) | 271 | 790 | – | 8 |
| dispatcher | 480 | 600 | – | 9 |
| STREAM merge | 788 | 103 | 160 RAM32M16 | 7 (v1 with flops: 6 592 LUT / 16 487 FF) |
| **total, 4 slices** | **3 932** | **4 991** | | + 4 RAMB36 Plan RAM (analytic) |

Caveats: Yosys has no placement or timing; LUT levels count adders as LUT ripple. A whole-top Yosys run of `bs_replay` did not finish in 10 minutes, so the total is the sum of the blocks. The BFM is not the KV260 PS (random 160–640 ns latency at the nominal profile); the lanes are behavioural.

## 4. Design changes (A3 edited: version line, §6.3 RTL notes, §6.4 RTL notes, §10 Run-20 kit, §11 item 2, §12; project and repo `docs/`)
1. **Plan RAM read side:** one read port shared by the 4 AGUs through a round-robin arbiter (A3.1 did not say how 4 slices read one Plan RAM). Measured conflicts ≤ 0.09 % of cycles.
2. **New interface signal `tiles_done`** from the reduce to the dispatcher: a unit of tile τ is granted only while τ ≤ tiles_done + 1 (two partial-y buffers per slice, A3 §6.3).
3. **Dispatcher masks a slice it granted in the previous cycle** (bug found by the testbench).
4. **AGU stage structure:** FETCH → LOAD (32-b add) → PREP (len and the 4 KB cut, registered) → ISSUE; at most one read address every second cycle (8× the need of a 16-beat read stream).
5. **Router:** the keep decision (planned or promoted column) moves to the lane block, which reads the tier map with x_j; the router only labels beats.
6. **STREAM staging in LUTRAM** (per slice 4 banks × 8 words of 128 b).
- Rejected: staging in flops; computing len, the 4 KB cut and the address add in one cycle; the combinational stream end test sk + S ≥ n.

## 5. New in this run (papers and documents)
- **SpQt: practical activation sparsity for quantized LLMs on personal devices** (Wang, Shu, Lin): https://arxiv.org/abs/2511.04477. Skips weight columns of near-zero activations with per-projection thresholds and stores each column's quantised weights contiguously ("zigzag" layout) so skipped columns save real reads; 1.45–2.15× decode at 50 % sparsity on phones and Jetson GPUs. Why it matters: it confirms our column-major plane layout is what makes column skipping pay off in DRAM, and it is a related-work row (fixed thresholds → bytes per token float; BitSieve is budget-exact in hardware).
- **FAST-Prefill** (Jayanth & Prasanna, arXiv 2602.20515): https://arxiv.org/abs/2602.20515. FPGA (Alveo U280) sparse-attention prefill with a hybrid DSP + LUT bit-plane matrix unit. Why it matters: a recent FPGA LLM design using bit-plane arithmetic; different phase (prefill, not decode), so a related-work row, not a baseline.
- **AMD PG313, single vs multiple AXI IDs** (and the read reorder buffer): https://docs.amd.com/r/en-US/pg313-network-on-chip/Single-ID-Versus-Multiple-ID-for-AXI-Transactions. Why it matters: our router needs no tag RAM only because each HP port uses one AXI ID and returns reads in order; with several IDs the interconnect may reorder and a tag RAM / reorder buffer would be needed. Recorded in A3 §6.4.
- Checked, not used: Fast Forward (predictive FFN sparsity for prefill on GPUs, https://arxiv.org/abs/2602.00397).

## 6. Figures
<!-- FIGURES -->

## 7. What I need from Khalid
- **Vivado OOC synthesis** of the RTL so far (still open from Run 19): `rtl/bs_frontend.sv`, `rtl/bs_planner.sv`, and now `rtl/bs_replay.sv` (with `bs_dispatch.sv`, `bs_agu.sv`, `bs_router.sv`, `bs_stream_merge.sv`), part xck26-sfvc784-2LV-c, 250 MHz; send utilisation and worst negative slack. For the replay top, check that the Plan RAM maps to 4 RAMB36 and the STREAM staging to LUTRAM.
- **Confirm the interface addition:** a `tiles_done` count from the reduce stage back to the dispatcher (ping-pong window), and that the keep decision lives in the lane block.
- For Dr Arnidza: under harsh random AXI back-pressure, run-time dispatch reads 5 points more of the port bandwidth than a fixed slice assignment [sim]; the replay side costs ≈ 3.4 % of the XCK26 LUTs [est].

## 8. Next steps
- RTL blocks 5–6: lanes + scale + reduce (Run-8 lane table, `acc_t0.hex`, `ypart_t0.hex`, `y.hex`); then the replay top drives real lanes instead of the testbench model, and `tiles_done` comes from the RTL reduce.
- Look at the 1–2 point loss at gentle back-pressure: prefetch the next Plan RAM entry during the last read of the current one (one register; expected to recover most of it).
- Week 3: control FSM + descriptor fetch (block 7), then the whole-token case as the top-level regression.

## 9. Sources
- SpQt: https://arxiv.org/abs/2511.04477
- FAST-Prefill: https://arxiv.org/abs/2602.20515
- AMD PG313 Single vs multiple AXI IDs: https://docs.amd.com/r/en-US/pg313-network-on-chip/Single-ID-Versus-Multiple-ID-for-AXI-Transactions
- AMD PG313 Read reorder buffer: https://docs.amd.com/r/en-US/pg313-network-on-chip/Read-Reorder-Buffer
- Fast Forward: https://arxiv.org/abs/2602.00397
- Earlier context: Run 9 cycle model (16 outstanding reads), Run 12 BFM and STREAM contract, Run 19 RTL (repo reports).
- Repo commit: see the run message / LOG.md.
