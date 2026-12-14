# BitSieve Run 22 · 14 Dec 2026 (AM) · RTL block 7 (control FSM, descriptor fetch, counters) + first descriptor → y top; AGU prefetch measured

Khalid Ahmed Elzubair Ahmed · FYP2, UTM · supervisor Dr Arnidza Ramli · prepared by the scheduled research run

Labels: **[sim]** simulated (Icarus Verilog 12, RTL DUT, behavioural AXI BFM, not the KV260 PS) · **[est]** Yosys 0.33 estimate (not Vivado). Inputs are **synthetic** (Run-8 synthetic, relocated) or **real** (Qwen3-0.6B weights × real activations).

## 1. Summary
- **The engine now runs a whole matrix from a descriptor, in RTL.** New `rtl/bs_ctrl.sv` (block 7: FSM, descriptor fetch with chaining, 64-b monitor counters) and top `rtl/bs_core.sv` (control + front-end + planner + engine). Only the scratchpad and the 4 HP ports are modelled. **65 / 65 tb_core runs are bit-exact** from x in the scratchpad to y_int in the scratchpad, including 51 real Qwen3-0.6B matrix runs and 11 two-descriptor chains. The counters match the plan in every run, and 3 / 3 planted control faults FAIL [sim].
- **The AGU next-entry prefetch (Run-20 backlog item) does not help, so it is not adopted.** PF 1 and PF 2 change the matrix cycles by −0.6 % to +0.3 % on the perf set, and real-matrix port utilisation is 0.8865 → 0.8862 [sim]. A per-cycle attribution of every port cycle explains why: the entry change costs ≤ 0.04 % of slice-cycles, because 16 outstanding reads hide it. The parameter stays in the RTL with default 0.
- **Where the port cycles go on 48 real matrices (nominal BFM) [sim]:** 90.1 % beats, 5.2 % data in flight (BFM latency / back-pressure), 2.4 % end-of-matrix imbalance (o: 7.1 %), 1.8 % the fixed drain + reduce tail, 0.4 % waiting for the plan. The ping-pong window and the lanes almost never stall a slice (0.00 % and 0.04 %). The next speed lever is the end of the matrix, not the AGU.
- **Front-end cost in the real pipeline [sim]:** the first Plan RAM entry arrives at d/4 + 58 + 11 cycles after `bs.run` (11 = descriptor fetch + start; the Run-19 figure was d/4 + 58). The whole matrix takes +511 cycles (+2.3 %) more than the engine-only testbench, and CYC_FRONT is 0.7–3.6 % of a matrix (gate;up 0.7 %, down 3.6 %).
- **Small RTL changes:** the front-end passes x with each tier word (`t_x`). The lane x / tier RAM is now 4 banks with a 4-column write port and a registered read per bank (4 RAMB18). Yosys first mapped the banks to LUTRAM (+1 k LUT) and the registered bank reads fixed that. The lane block is ≈ 11.3 k logic LUT (+3.5 %) [est].

## 2. What I did
Decision (unattended): Run 21 named "AGU next-entry prefetch, then the control FSM / descriptor fetch (block 7) and one front-end → y_tile top" as the next item, so this run did all three. RTL has been running since 12 Dec, so the pre-RTL list no longer applies. It is Monday AM, so no digest.

| Step | Where |
|---|---|
| AGU parameter PF: 0 = Run-20 pipeline (FETCH → WAIT → LOAD → PREP → ISSUE per entry), 1 = read the unit's next Plan RAM entry into a 32-b register during the current entry (entry change ISSUE → LOAD → PREP), 2 = also pre-form the next address (ISSUE → PREP) | `rtl/bs_agu.sv` (+ PF through `bs_replay.sv`, `bs_engine.sv`) |
| Testbench `tb_engine` = Run 21 + `PFP` + a per-slice, per-cycle attribution of every port cycle into beat / lane stall / data in flight / entry pipeline / window / plan / claim / finished (split into imbalance and tail in `analyse.py`) | `sim/2026-12-14_run22_agu_prefetch/sv/tb_engine.sv`, `run_sv.sh` |
| **Block 7** `bs_ctrl`: IDLE → DESC (8 words) → START → RUN → FLUSH → next descriptor (w6) or DONE (irq); registers w0–w7; counters 0 CYC_BUSY, 1 CYC_FRONT, 2 BEATS_TOTAL, 3 BEATS_PLANNED, 4 BEATS_PROMO (0), 5 AXI_TXN, 6 STALL_DRAM, 7 STALL_SCALE, 8 SLICE_IDLE, 11 JOBS | `rtl/bs_ctrl.sv` |
| **Top** `bs_core`: scratchpad port A (descriptor + x), front-end → planner → engine, 4-column x / tier writes, y_int to scratchpad port B (4 rows per cycle); control faults 1–3 | `rtl/bs_core.sv`, `rtl/bs_frontend.sv` (`t_x`), `rtl/bs_lanes.sv` (x RAM banks), `rtl/bs_replay.sv` / `bs_engine.sv` (`s_idle`) |
| `tb_core`: 2-descriptor chain (the matrix twice, y at 0x0000 and 0x8000), every tier word, plan entry and y row checked, counters vs plan, one irq, STREAM VU words | `sv/tb_core.sv`, `sv/build_core.sh`, `sv/run_core.sh` |
| Yosys (AGU PF 0/1/2, control, front-end, lanes), analysis, charts, Figure R22.1 (F6), CI (tb_core + PF 1 build added) | `synth/`, `analyse.py`, `charts.py`, `tools/runs/r22_fig1.py`, `scripts/ci_sv.sh` |

No new vector files: the Run-8, Run-20 (relocated, real) and Run-12 (STREAM) sets are reused. The real vectors are rebuilt with `sim/2026-12-12_run20_rtl_replay/gen_vectors.py real`.

## 3. Results

### 3.1 Regressions [sim]
| Testbench | Set | Runs | PASS |
|---|---|---|---|
| tb_engine | perf: 3 real Run-8 cases × (nominal seeds 1–3, harsh 1–3, ideal) × PF 0 / 1 / 2 | 63 | 63 |
| tb_engine | base: 7 Run-8 + 4 relocated + 3 STREAM, PF 1 | 14 | 14 |
| tb_engine | real: 48 + 3 relocated Qwen3-0.6B matrix runs, PF 1 (316 355 reads, 5.06 M beats) | 51 | 51 |
| tb_engine | planted faults 1–10 (PF 0 build) | 10 | 10 / 10 detected |
| **tb_core** | 7 Run-8 + 4 relocated cases, each as a 2-descriptor chain; 3 STREAM | 14 | 14 |
| **tb_core** | real: 48 + 3 relocated, one descriptor each | 51 | 51 |
| **tb_core** | control faults 1 (x RAM address stuck), 2 (y without the tile offset), 3 (chain ignored) | 3 | 3 / 3 detected |
| CI (`scripts/ci_sv.sh`) | all testbenches since Run 8 | 34 + 32 | 0 unexpected |

Note on process: two copies of the real tb_engine list ran at once for a while (a restarted job overlapped an old one). The runs are deterministic, the duplicate rows are identical, and `analyse.py` drops them. Under the tb_engine perf set the PF 0 / 1 / 2 binaries were built from the final engine RTL. The lane x-RAM read register (§3.5) was changed after the tb_core real set, so the tb_core base set and CI were re-run on the final RTL with cycle-identical results.

### 3.2 AGU prefetch: no gain [sim]
| case | profile | PF 0 cycles | PF 1 | PF 2 |
|---|---|---|---|---|
| L0 qkv N3.0 | nominal (3 seeds) | 14 101 | +0.30 % | +0.21 % |
| L0 qkv N3.0 | harsh (3 seeds) | 22 048 | −0.27 % | +0.00 % |
| L13 o N3.5 | nominal | 17 657 | +0.34 % | +0.16 % |
| L13 o N3.5 | harsh | 27 729 | −0.32 % | −0.64 % |
| L27 down S2.5 | nominal | 18 135 | +0.13 % | +0.04 % |
| L27 down S2.5 | harsh | 28 417 | −0.00 % | +0.08 % |
| all three | ideal (fixed latency) | 13 402 / 16 785 / 17 241 | 0.00 % | 0.00 % |

Real set (51 runs, seed 7, same vectors as Run 21): PF 1 / PF 0 cycles 1.0003 on average (0.9970–1.0034); port utilisation 0.8865 → 0.8862. The changes are as large as the effect of shifting the random back-pressure by one cycle, in both directions, so they are noise. With fixed latency (ideal) the cycle counts are identical. The prefetch does remove AR-side bubbles (0.48 → 0.29 → 0.18 per 1 000 slice-cycles, PF 0 / 1 / 2), but those cycles were never on the critical path. **Decision: PF = 0 (Run-20 behaviour) stays the default.** PF 1 / PF 2 stay as parameters, and CI builds PF 1.

### 3.3 Where every port cycle goes [sim]
Share of slice-cycles (4 HP ports × matrix cycles), PF 1, nominal BFM:

| Set | beat | in flight | imbalance | tail | plan | entry | window | lane stall |
|---|---|---|---|---|---|---|---|---|
| real, all (48) | 90.07 | 5.21 | 2.44 | 1.84 | 0.37 | 0.02 | 0.00 | 0.04 |
| real qkv (12) | 91.46 | 5.23 | 1.14 | 1.76 | 0.39 | 0.02 | 0.00 | 0.00 |
| real o (12) | 83.80 | 5.24 | **7.11** | **3.22** | 0.60 | 0.03 | 0.00 | 0.00 |
| real gate;up (12) | 91.98 | 5.17 | 1.39 | 1.18 | 0.27 | 0.01 | 0.00 | 0.00 |
| real down (12) | 89.03 | 5.24 | 2.85 | 2.28 | 0.38 | 0.02 | 0.00 | 0.19 |
| Run-8 real, harsh, PF 0 (9) | 54.84 | 37.23 | 5.67 | 2.00 | 0.21 | 0.02 | 0.00 | 0.02 |

- "in flight" = a slice has reads outstanding but no beat arrives: that is the BFM's latency / RVALID gaps. With fixed latency (ideal) it drops to 0.44 %.
- "imbalance" = a slice has nothing left while another still reads. It is largest on o (one tile, 16 units of very different size).
- "tail" = the fixed 519-cycle drain + reduce after the last beat (Run 21).
- The entry pipeline that the prefetch targets is 0.01–0.03 %. The ping-pong window (`tiles_done`) never held a slice in any real run.

### 3.4 bs_core: from the descriptor to y [sim, 51 real matrix runs]
| | qkv | o | gate;up | down |
|---|---|---|---|---|
| first Plan RAM entry after bs.run (cycles) | 325 (d = 1 024) | 581 (2 048) | 325 (1 024) | 837 (3 072) |
| = d/4 + 58 + 11 | 325 | 581 | 325 | 837 |
| bs_core − tb_engine cycles (mean) | +321 | +584 | +282 | +846 |
| CYC_FRONT / matrix cycles | 1.16 % | 3.47 % | 0.73 % | 3.63 % |
| SLICE_IDLE / slice-cycles | 4.7 % | 14.4 % | 3.7 % | 9.4 % |

- The extra cost of the real front-end and the controller over the engine-only testbench (where x is preloaded and the plan streams in from cycle 0) is 198–920 cycles, +2.3 % on average.
- In every run, BEATS_PLANNED = BEATS_TOTAL = golden beats × jobs and AXI_TXN = golden reads × jobs. This is the A3 §10 "counters against the plan" check, now in hardware.
- Mean port utilisation in bs_core is 0.867, against 0.886 in tb_engine.
- These counter shares are per matrix and include the dense D4 points, so they are not the per-token 1.96 % of Run 19.

### 3.5 Resources [est, Yosys 0.33, not Vivado]
| Block | LUT | FF | other | LUT levels |
|---|---|---|---|---|
| bs_agu PF 0 / 1 / 2 | 421 / 437 / 547 | 306 / 307 / 364 | — | 13 (32-b add) |
| bs_ctrl | 1 066 | 898 | 176 CARRY4 | 20 (64-b counter add; CARRY8 in Vivado) |
| bs_frontend (with `t_x`) | 2 668 (Run 19: 2 635) | 1 346 (1 186) | — | 9 |
| bs_lanes (x RAM in 4 banks) | 11 286 (Run 21: 10 902) | 599 | 236 RAM32M16, **12 RAMB18** (was 11), 4 DSP | not re-run |

Two notes on these numbers:
- **LUTRAM mapping.** My first banked x RAM selected the bank before the read register, and Yosys then mapped the four 1 024 × 10 banks to LUTRAM (128 RAM64M8 ≈ 1 k LUT, RAMB18 11 → 8). Registering each bank's read and selecting afterwards gives 4 RAMB18 and no RAM64M8, at the cost of one 4:1 mux after the register.
- **Counter depth.** In bs_ctrl, registering the event popcounts did not shorten its 20-level path: the remaining path is the 64-b counter adder itself, which Vivado builds from carry chains.

## 4. Design changes (A3 edited in the project and in the repo `docs/`; §12 line added)
- **§6.7:** control FSM as RTL: IDLE / DESC / START / RUN / FLUSH / DONE. Every block starts on one pulse and they overlap through valid/ready. Descriptors chain through w6 without the CPU. RUN ends on engine done with the front-end and planner idle. Scratchpad port A (descriptor + x) and port B (y, 4 rows per cycle, 4 banks by row[5:4]).
- **§7.3:** the counter rules as implemented (BEATS_PLANNED per finished tile, BEATS_PROMO = 0 in RTL v1, STALL_DRAM / SLICE_IDLE definitions), plus a **new counter 11 JOBS**.
- **§6.1 / §6.5:** the front-end hands x along with each tier word, and the lane x / tier RAM is 4 banks with a 4-column write port (+1 RAMB18 per slice).
- **§6.3:** AGU next-entry prefetch **measured and rejected** (no cycle change; the entry pipeline is ≤ 0.04 % of slice-cycles behind 16 outstanding reads).
- §10 Run-22 kit, §11 item 2.

## 5. New in this run (papers and projects)
- **PCCX** (open-source KV260 LLM decode accelerator, Altifigence, public alpha). It has an AXI-Lite controller with a 64-bit VLIW ISA (GEMV / GEMM / MEMCPY / MEMSET / CVO), 4 GEMV cores fed by the HP ports, a 32×32 systolic array, an SFU, W4A8 packed 2 MACs per DSP, and a 250 / 400 MHz clock split. It matters because it is the closest public KV260 design to ours (4 HP-port compute cores, descriptor-like control) and a natural related-work and baseline row. It is not peer reviewed and has no measured numbers yet. https://github.com/pccxai/pccx
- **Stream-K** (Osama et al., PPoPP 2023). Work-centric decomposition: instead of whole output tiles, each core gets an equal share of the MAC-loop iterations, and partial tiles are fixed up at the end. It removes the "last wave" imbalance on GPUs. It matters because our new attribution shows the end-of-matrix imbalance (o: 7 % of slice-cycles) is now the largest avoidable loss. A Stream-K-style split of the last units (column ranges of a group spread over idle slices, partial y already reduced per slice) is the natural fix to test; added to BACKLOG. https://arxiv.org/abs/2301.03598
- **FlexLLM** (Zhang et al., UCLA / AMD, 2026). A composable HLS library (TAPA) for stage-customised prefill / decode FPGA accelerators, with Llama-3.2 1B on an Alveo U280 at 1.64× A100 decode throughput. It is a related-work row for the HLS vs hand-written RTL choice (datacentre card, not an edge board). https://arxiv.org/abs/2601.15710
- Checked, not adopted: **SISA** (scale-in systolic array split into slabs for skewed small-batch GEMMs; ASIC, static tile scheduling, not GEMV decode). https://arxiv.org/abs/2603.29913

## 6. Figures
<!-- FIGURES -->

## 7. What I need from Khalid
- **Vivado, still the main request.** Please run OOC synthesis (xck26-sfvc784-2LV-c, 250 MHz) of `rtl/bs_lanes.sv` first, then `rtl/bs_core.sv` (blocks 1–7). Send LUT / LUTRAM / FF / BRAM / DSP and the worst negative slack. Two Yosys-specific questions to check there: (a) do the 4 x / tier banks map to RAMB18 (Yosys: yes after the Run-22 fix), and (b) does the 64-b counter adder in `bs_ctrl` meet 250 MHz (if not, the counters can be split into 32-b halves with a registered carry).
- **Confirm the control contract** (A3 §6.7, §7.3) before the PCPI decoder is written: descriptor at a scratchpad word address, chaining through w6, y written as 64-b words at y_dst + 1024τ + row, a new counter 11 JOBS, and BEATS_PROMO fixed at 0 in RTL v1.
- **For Dr Arnidza:** the whole matrix path (descriptor → front-end → plan → 4 HP ports → lanes → reduce → y) is RTL and bit-exact on 51 real Qwen3-0.6B matrices under random AXI back-pressure. 90 % of all port cycles carry data [sim]. The remaining loss is the end of each matrix (imbalance + drain / reduce tail, ≈ 4.3 %) and memory latency (5.2 %).

## 8. Next steps
1. Block 8, `bs_pcpi` (custom-0 decoder: bs.cfg / run / wait / stat), with PicoRV32 firmware that runs one real layer's descriptor chain (qkv, o, gate;up, down) through `bs_core`. The SoC top follows.
2. End-of-matrix imbalance: a Stream-K-style split of the last units over idle slices (o: 7 % of slice-cycles), measured first with the attribution testbench.
3. Lane LUT reduction, once the Vivado numbers arrive (the lanes are still ≈ 83 % of the engine logic).

## 9. Sources
- PCCX, Parallel Compute Core eXecutor (GitHub, Altifigence): https://github.com/pccxai/pccx
- M. Osama, D. Merrill, C. Cecka, M. Garland, J. D. Owens, "Stream-K: Work-centric Parallel Decomposition for Dense Matrix-Matrix Multiplication on the GPU", PPoPP 2023: https://arxiv.org/abs/2301.03598
- J. Zhang, Z. He, N. Fraser, M. Blott, Y. Sun, J. Cong, "FlexLLM: Composable HLS Library for Flexible Hybrid LLM Accelerator Design", 2026: https://arxiv.org/abs/2601.15710
- L. Altamura et al., "SISA: A Scale-In Systolic Array for GEMM Acceleration", 2026: https://arxiv.org/abs/2603.29913
- Yosys Open SYnthesis Suite (C. Wolf et al.): https://github.com/YosysHQ/yosys
- Earlier runs: A3 spec `docs/A3_BitSieve_Architecture_Spec.md`; Run 19–21 reports in `research/reports/`.
