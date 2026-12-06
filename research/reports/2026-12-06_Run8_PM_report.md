# BitSieve Run 8 · 2026-12-06 · PM

**Topic:** golden test-vector generator for every RTL block (backlog item 2), with a full-model bit-exact check on real Qwen3-0.6B. Also: S7 lane redrawn in format F6 with a worked example.

Labels: **[meas]** measured in software on real Qwen3-0.6B weights and activations · **[sim]** simulated · **[analytic]** worst-case arithmetic · **[est]** estimate. The real-data sample is small: two decode tokens of one 59-token prompt.

## 1. Summary
- **A new A3.1 golden model** (`model/golden/bitsieve_a3.py`) covers every RTL block: packer, front-end, planner, dispatch, AGU, router, lane, scale drain and reduce. The old `bitsieve_model.py` still modelled the A2 datapath (offset-binary weights, midpoint tier), so it could not produce RTL vectors.
- **It is bit-exact on the whole model.** I replayed all 112 Qwen3 matrices at 4 operating points for 2 tokens, beat by beat (91 M beats). Every y matched a plain int64 GEMV, every tier map matched the accuracy model's `budget_masks_hw()`, and every beat count matched the plan [meas].
- **Test vectors are ready for the testbenches** (`$readmemh` files, 9 cases including 3 with real Qwen3 data). An independent SystemVerilog reference read them in Icarus Verilog 12 and found 0 mismatches. A single flipped DRAM bit made it FAIL, as it should.
- **Two design bugs found and fixed:**
  - The 32-bit tile reduce can overflow: the worst case needs 35 b. It is now 36 b.
  - The per-tile slice barrier wastes 9 % of slice time on real activations. With the barrier removed, slice efficiency goes from 90.8 % to 97.1 % at N3.0 [sim].
- **Smaller spec fixes:** exact budgets in descriptor w7, fixed Plan RAM and code bit layouts, and M2 dropped from RTL v1. The 8-bit + FP16 scale format costs ≤ 1 % extra weight error [meas].

## 2. What I did
All code is in `sim/2026-12-06_run8_golden_vectors/`; its README lists the commands. Compute took ≈ 12 min on 2 CPUs.
1. **Golden model** `model/golden/bitsieve_a3.py`: one function per block, with A3.1 widths and encodings. Where A3.1 left a choice open, I fixed it and recorded it in A3 (§4, §6.2, §7.1).
2. **Real data** (`capture.py`, `wload.py`): an FP forward pass of Qwen3-0.6B on a fixed prompt. It records the inputs of all 112 linear groups at the last 2 positions.
3. **Full-model replay** (`replay.py`). For each matrix it builds the DRAM image with hardware scales. For each point (N3.0, N3.5, S2.5, dense D4) and each token it then runs the front-end, plans, dispatches to 4 slices, splits AXI bursts at 4 KB, and replays every beat through the lanes, the drain and the reduce. It checks the result against an int64 GEMV, `budget_masks_hw()` and the beat count. 896 runs in total.
4. **Analysis** (`analyse.py`): widths, plan depth, AXI reads, slice balance, the cost of the scale format, and the error of the 8-bit `frac` descriptor fields.
5. **Dispatch study** (`balance.py`): three slice-scheduling policies on the real per-group unit sizes.
6. **Vectors** (`gen_vectors.py` → `vectors/`, format in `vectors/FORMAT.md`):
   - `lane_exh`: the exhaustive lane table, 8 192 rows.
   - `fe_suite`: 44 front-end cases (edge cases, random, and 20 real activation vectors).
   - Full-chain cases: M1 N3.0; M0 with Θ = 2 and PROMO_EN; M3 dense; a worst-case width case; and 3 real ones (L0 q;k;v with 2 tiles; L13 o at N3.5; L27 down at S2.5).
7. **SystemVerilog** (`sv/`): the reference package `bs_ref_pkg.sv`, plus `tb_lane`, `tb_frontend` and `tb_engine`. `run_sv.sh` runs them under Icarus Verilog 12 (`-g2012`); output is in `sv_results.txt`. From 12 Dec the RTL replaces the reference model as the DUT, and the same files act as the scoreboard.
8. **Figures:**
   - `tools/runs/r8_fig1.py` (R8.1, F4);
   - `tools/solid_v2/s7_lane_f6.py` (S7 v2, F6; its worked-example numbers are computed by the golden model);
   - `charts.py` (R8.2–R8.4).

## 3. Results

### 3.1 Correctness [meas, real weights]
| Check | Result |
|---|---|
| Full-model replay: 112 matrices × {N3.0, N3.5, S2.5, D4} × 2 tokens | 896 / 896 bit-exact; 91 176 768 beats |
| Tier map vs `budget_masks_hw()` (accuracy model, Runs 1–7) | identical in every run |
| BEATS = 16·planned chunks + 64 per non-empty group | holds in every run |
| Float path (s_x·S_i·y/16) vs dequantised GEMV | max rel. diff 1.9e-15 |
| Icarus: lane table / front-end suite / 7 engine cases | 0 / 0 / 0 mismatches (PASS) |
| Negative control: one DRAM bit flipped | 3 mismatches → FAIL (detected) |

### 3.2 Datapath widths
| Signal | real max (bits) [meas] | worst case [analytic] | A3.1 |
|---|---|---|---|
| acc0 / acc1 | 14 / 15 | 18 / 18 | 20 ✓ |
| a = (acc0≪4)+acc1 | 18 | 22 | DSP A port 27 ✓ |
| s8·a | 26 | 30 | DSP P 48 ✓ |
| y (tile, after reduce) | 27 | **35** (d_in 3072 or 4096) | **32 ✗ → 36** |

The worst case is all columns hi, t = −7, r = −8, |x| = 127 and s8 = 255. A real token never comes close (27 b), but the hardware must not wrap silently, so the partial-y buffers and the reducer become 36 b. That adds 4 b × 1024 rows per buffer.

### 3.3 Slice dispatch (4 slices, real unit sizes) [sim, unit-level: busy = max(beats, 256) per scale group; no DRAM latency]
| Point | per-tile barrier (A3.1) | matrix barrier (Run 8) | + largest-first |
|---|---|---|---|
| N3.0 all / qkv / o / gu / down | 90.8 / 87.0 / 91.0 / 90.7 / 96.7 % | **97.1** / 97.9 / 91.0 / 98.9 / 96.7 % | 97.3 % |
| N3.5 all | 92.1 % | 97.4 % | 97.6 % |
| S2.5 all | 93.2 % | 97.0 % | 97.5 % |

q;k;v and gate;up have only 8 scale groups per tile, so 4 slices receive 2 units each, and the bytes per group vary with the token. A barrier at every tile end then loses 9–13 %. If a slice may start the next tile's units, it needs a second partial-y buffer per slice. That costs one 1024 × 36 b BRAM per slice [est], and the loss falls to ≈ 3 %. The o projection (1 tile, 16 groups) stays at 91 %; finer units would be needed there, and the cycle-level model will check that.

### 3.4 Plans and AXI traffic [meas]
| Point | weight MB/token (layers) | AXI reads/token | mean bytes per read (qkv / o / gu / down) | max plan entries (any matrix) |
|---|---|---|---|---|
| N3.0 | 168.6 | 124 768 | 1350 / 1465 / 1313 / 1426 | 779 (down) |
| N3.5 | 196.1 | 129 002 | 1529 / 1602 / 1476 / 1590 | 746 |
| S2.5 | 141.1 | 117 511 | 1188 / 1361 / 1164 / 1280 | 760 |
| D4 (dense) | 223.6 | 57 120 | 3915 (all) | 48 |

- The Plan RAM (4096 entries) has ≥ 5× headroom on real data. The analytic worst case for down is 3 096.
- Sparse plans issue reads 2.5–3.3× smaller than dense, and about twice as many of them. At 16 GB/s and N3.0 that is ≈ 31 k reads per HP port per token, one every ≈ 340 ns on average [est].
- This feeds the next item, the cycle-level model. Run 3 already showed that small transactions cost efficiency on DDR4 ×64. Hummingbird (below) reports that column-aligned DDR access cuts AXI port arbitration loss on the KV260.

### 3.5 Formats [meas]
- **Scale format.** S_i is FP16 and s8 = ⌈s/S_i⌉. Over all 112 matrices the mean relative weight-error energy is 0.01507 against 0.01499 with float scales (INT4); the worst matrix is 1.01× its float-scale error, and nested is unchanged. The format is confirmed.
- **Descriptor fractions.** The 8-bit `frac` fields differ from the allocator's budgets by up to 5 columns. They also cannot express N = d_in (at d_in 1024 the maximum is 1020), so dense INT8 for the LM head would be impossible. The budgets now go to w7 as exact 13-bit counts.

## 4. Design changes (A3 edited: version line, §2, §4, §6.1–6.3, §6.6, §7.1, §10, §11, §12; project and repo `docs/`)
1. **Partial y and reduce: 32 → 36 b** (§2, §6.3, §6.6).
2. **No per-tile barrier** (§6.3). Slices take the next tile's units when they are free. Each slice gets two partial-y buffers (ping-pong by tile parity), and tile τ is reduced when all of its units are done. Slice efficiency rises from 90.8 % to 97.1 % at N3.0 [sim].
3. **Descriptor w7 = {tag[31:29], N_any[28:16], N_hi[12:0]}**: exact budgets. The w0 `frac` fields become informative only (§7.1, §6.1).
4. **Bit layouts fixed:**
   - Plan RAM entry: [31:30] region, [29:18] start_col, [17:10] ncols, [9:8] planes, [7] group_end, [6] last. An SC entry carries the group index with ncols = 0.
   - Θ merging applies to N0 runs only.
   - Code bit order: bit 1 is sign / m1 / r3 / r1.
   - Scan output = {b_full, r}.
   - The scale-format rule.
5. **M2 {4,2,skip} dropped from RTL v1** (§4). It never won (Day 1, Day 2, Run 6) and needs a fractional operand; mode code 2 is reserved.
6. The datapath is otherwise unchanged. The 20-b accumulators, 4 DSPs and 4096-entry Plan RAM are all confirmed.

## 5. New in this run (papers and tools)
- **Hummingbird** (Li et al., arXiv 2507.03308): LLaMA3-8B W4 on a **KV260 at 4.8 tok/s with 94 % of DDR bandwidth**, and 8.6 tok/s on a ZCU104. It uses column-aligned DDR access to cut AXI port arbitration loss. *Why it matters:* it is the strongest KV260 dense baseline so far (above Li et al.'s 84.5 %). The 16 GB/s figure in A3 §9 may therefore be conservative for dense streaming, and the comparison has to be made against 94 %. Its column alignment is relevant to our many small reads (§3.4). https://arxiv.org/abs/2507.03308
- **CGRA4ML** (Abarajithan et al., arXiv 2408.15561): an open framework that verifies bit-parity with a Python golden run. Its randomised SystemVerilog testbenches toggle AXI valid/ready at set probabilities to mimic congestion, run the same firmware in simulation through DPI-C, and use Verilator for CI. *Why it matters:* this is the next step for our testbenches (backlog). https://arxiv.org/abs/2408.15561
- **AMD wiki, "Traffic Shaping of HP Ports on Zynq UltraScale+":** QoS and traffic-shaping controls for the S_AXI_HP ports. *Why it matters:* the cycle-level model and the bring-up must set these for 4 engine ports plus HPC0/HPC1. https://xilinx-wiki.atlassian.net/wiki/spaces/A/pages/688128001/Traffic+Shaping+of+HP+Ports+on+Zynq+UltraScale
- Checked and judged not relevant to BitSieve: AQPIM (arXiv 2604.18137; KV-cache product quantisation in HBM-PIM) and a linear-attention decode accelerator on Alveo (arXiv 2603.05931).

## 6. Diagrams
- **R8.1 (F4)**: the golden-vector verification loop. It includes a real tier map of one Qwen3 scale group, shown before and after the front-end.
- **R8.5 = S7 v2 (F6)**: the lane and the scale stage, with a worked example (x = 37, t = −5, r = +6, s8 = 200 → a = −2738, s8·a = −547 600; every step computed by the golden model).
- **Charts (R8.2–R8.4):** widths, dispatch policies, burst sizes and plan depth.

<!-- FIGURES -->

## 7. What I need from Khalid
- **Nothing blocking.** Three optional items:
  - Confirm the Run-8 spec changes before RTL starts: the 36-b reduce, no tile barrier, exact budgets in w7, and M2 dropped.
  - Tell me your simulator (Vivado xsim, VCS or Questa). The testbenches use plain SV-2012 and run on Icarus, so they should port.
  - The earlier open requests still stand: the full WikiText-2 split, and confirming the ≈ 3 b/w operating point and the C1 wording.

## 8. Next steps
1. **Cycle-level KV260 engine model** (next run): 4 slices on HP ports with real plans from this run (the burst sizes in §3.4), HP latency and outstanding reads, exposed front-end, and scale stalls, giving tok/s. It also settles finer units for o.
2. Testbench upgrades: randomised AXI back-pressure, and a Verilator/Icarus CI job.
3. Solid redraw: S5 layout → F2.

## Sources
- Hummingbird: https://arxiv.org/abs/2507.03308
- CGRA4ML: https://arxiv.org/abs/2408.15561
- Traffic Shaping of HP Ports on Zynq UltraScale+ (AMD wiki): https://xilinx-wiki.atlassian.net/wiki/spaces/A/pages/688128001/Traffic+Shaping+of+HP+Ports+on+Zynq+UltraScale
- Li et al., KV260 W4 decoder (baseline): https://arxiv.org/abs/2502.10659
- Galimberti et al., DDR4 FPGA benchmark (burst-size effect): https://arxiv.org/abs/2501.15582
- AQPIM: https://arxiv.org/abs/2604.18137 · Linear-attention decode on FPGA: https://arxiv.org/abs/2603.05931
- Icarus Verilog: https://github.com/steveicarus/iverilog
