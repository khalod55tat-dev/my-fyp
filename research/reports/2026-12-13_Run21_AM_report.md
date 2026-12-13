# BitSieve Run 21 · 13 Dec 2026 (AM) · RTL blocks 5–6: lanes, drain, reduce — the engine is RTL from the Plan RAM to y_tile

Khalid Ahmed Elzubair Ahmed · FYP2, UTM · supervisor Dr Arnidza Ramli · prepared by the scheduled research run

Labels: **[sim]** simulated (Icarus Verilog 12, RTL DUT, behavioural AXI BFM) · **[meas]** measured in software on real weights · **[est]** Yosys 0.33 estimate (not Vivado). Inputs are **synthetic** (Run-8 synthetic, relocated) or **real** (Qwen3-0.6B weights × real activations).

## 1. Summary
- **The arithmetic end of the KV260 engine is now RTL** (`rtl/bs_lanes.sv`, `rtl/bs_reduce.sv`, top `rtl/bs_engine.sv`). With the Run-20 replay side, everything from the Plan RAM to y_tile is RTL, and the dispatcher's `tiles_done` comes from the RTL reduce. **117 / 117 runs give a bit-exact y_tile** (every row, exactly once) under the Run-12 randomised AXI back-pressure, including 51 real Qwen3-0.6B matrix runs; 10 / 10 planted faults FAIL [sim].
- **One design change, A3 §6.5:** the lanes keep **one 24-bit accumulator per row, a = 16·acc0 + acc1**, instead of two 20-bit banks that the drain combines. The result is bit for bit the same, and the accumulator LUTRAM shrinks by 35 % (2 912 → 1 888 LUTs per slice) [est]. Two smaller RTL choices: negation folded into the adder's carry-in, and "fresh" flags instead of a clearing pass at the bank swap.
- **Timing on real matrices [sim]:** port utilisation 0.887 (Run 20 with behavioural lanes: 0.854). Each matrix exposes a fixed **519-cycle tail** after its last beat (drain 256 + reduce 256 + 7 pipeline cycles, as the Run-9 cycle model assumed), 2.2 % of a real matrix. The 256-beat stall rule only fires on the sparsest matrices (layer-27 down): ≤ 1.3 % of slice-cycles.
- **Resource warning [est]:** Yosys puts one lane block at ≈ 10.9 k logic LUTs. **The 4 × 64 lanes are ≈ 83 % of the engine's logic.** Blocks 1–6 together come to ≈ 52.5 k LUTs, 45 % of the XCK26, before the VU and the top-K tracker are added. This is the first number to check in Vivado.

## 2. What I did
Decision (unattended): Run 20 named RTL blocks 5–6 as the next item, so that is the main item. RTL started on 12 Dec, so the pre-RTL list no longer applies. Sunday AM, so no digest.

| Step | Where |
|---|---|
| RTL lane block per slice: x / tier RAM, operand bus {0, x, 2x, 3x}, 64 lanes (decode, 4:1 select, ≪2, ± via carry-in), accumulator LUTRAM with fresh flags, sign latch, s8 buffer (4 banks), drain (4 DSP48, 256 cycles), partial y (2 parities × 4 banks × 256 × 36 b, yval flag) | `rtl/bs_lanes.sv` |
| RTL reduce: drain-done counts per parity, 4-way adder tree at 4 rows/cycle, y_tile stream, `rr_clr`, `tiles_done` | `rtl/bs_reduce.sv` |
| Top: `bs_replay` + 4 × `bs_lanes` + `bs_reduce`; dispatcher/replay export `n_units` and `plan_done` | `rtl/bs_engine.sv`, `rtl/bs_dispatch.sv`, `rtl/bs_replay.sv` |
| Testbench: the planner write stream (golden Plan RAM words at a random 50 % rate) and the front-end's x / tier writes are modelled; everything else is RTL. Checks: every read (= golden `agu16()`), unit claims and order, no read before a unit's plan entries, the ping-pong window against the RTL `tiles_done`, every y_tile row exactly once and equal to the golden `y.hex`; STREAM VU words | `sim/2026-12-13_run21_rtl_lanes/sv/tb_engine.sv`, `sv/run_sv.sh`, `sv/build.sh` |
| Four lane versions synthesised (v1 → v4) and regressions on v1 / v2 before v4 was adopted | `synth/`, `v1/`, `v2/` |
| Analysis, charts, Figure R21.1 (F6) | `analyse.py`, `charts.py`, `tools/runs/r21_fig1.py` |
| CI: tb_engine on 3 relocated cases + 1 STREAM case and faults 7–10 | `scripts/ci_sv.sh` |

The test vectors are the Run-20 sets (no new vector files). The real ones are rebuilt by `sim/2026-12-12_run20_rtl_replay/gen_vectors.py real`.

## 3. Results

### 3.1 Regression [sim]
| Set | Runs | PASS |
|---|---|---|
| Run-8 cases (4 synthetic + 3 real), 3 seeds, + perf profiles | 45 | 45 |
| relocated synthetic (regions off 4 KB / 256 B alignment), 3 seeds | 12 | 12 |
| STREAM (Run 12), 3 seeds | 9 | 9 |
| real Qwen3-0.6B: layers 0 / 13 / 27 × qkv, o, gate;up, down × N3.0 / N3.5 / S2.5 / D4 | 48 | 48 |
| real, relocated | 3 | 3 |
| **total** (466 789 reads, 7.46 M beats) | **117** | **117** |

Planted faults, each detected on at least one of 6 runs: 1–6 (replay side, Run 20) and 7 (P1 ignores the sign latch), 8 (drain takes the next row's s8 byte), 9 (partial y never "fresh"), 10 (reduce starts one unit early): **10 / 10 detected**. The Run-20 label checks are gone (the lanes consume the labels), so faults 1–6 are now caught through the reads and the final y.

### 3.2 Utilisation and tail [sim, real, nominal BFM]
![R21.2](../../sim/2026-12-13_run21_rtl_lanes/R21_2_util_tail.png)

- Mean port utilisation over the 51 real runs: **0.887** vs 0.854 in Run 20 (same cases and seeds; 3.7 % fewer cycles). Per group: qkv 0.87–0.93, o 0.79–0.91, gate;up 0.88–0.94, down 0.82–0.93.
- Why Run 20 was lower: its behavioural consumer accepted a beat with 95 % probability (70 % in the harsh profile). The RTL lanes take one beat every cycle except under the stall rule.

| Real Run-8 case | profile | Run 21 (RTL lanes) | Run 20 (behavioural) |
|---|---|---|---|
| L0 qkv N3.0 | nominal / harsh / ideal / O = 4 | 0.89 / 0.57 / 0.94 / 0.44 | 0.86 / 0.46 / 0.95 / 0.45 |
| L13 o N3.5 | nominal / harsh / ideal / O = 4 | 0.83 / 0.53 / 0.87 / 0.41 | 0.80 / 0.43 / 0.88 / 0.42 |
| L27 down S2.5 | nominal / harsh / ideal / O = 4 | 0.87 / 0.55 / 0.91 / 0.44 | 0.84 / 0.44 / 0.93 / 0.43 |

- At the *ideal* profile the RTL is 1.5 points lower. Run 20 counted a tile as reduced 256 cycles after its last unit ended, with no drain time; the RTL adds the 259-cycle drain. 16 outstanding reads still matter (O = 4: 0.41–0.44).
- **Tail:** the last beat of a matrix is followed by exactly **519 cycles** before the last y_tile row, in every matrix: the last group's drain (256 + 3) and the reduce (256 + 4). That is 1–4 % of a matrix (2.2 % mean). Over 112 matrices per token it is ≈ 58 k cycles ≈ 0.23 ms [est from the measured tail]. The Run-9 cycle model assumed 512, so the token-level tok/s figures stand.
- **STALL_SCALE:** non-zero only in 4 of 51 real runs, all layer-27 down (very sparse SwiGLU input, so some units have < 256 beats). At most 957 slice-cycles per matrix, ≤ 1.3 % of the slice-cycles.

### 3.3 Resources [est, Yosys 0.33 `synth_xilinx -family xcup`, not Vivado]
![R21.3](../../sim/2026-12-13_run21_rtl_lanes/R21_3_synth_engine.png)

| Block (one instance) | logic LUT | LUTRAM LUT | FF | RAMB18 | DSP | LUT levels |
|---|---|---|---|---|---|---|
| lanes v1 (two 20-b accumulators, separate negate) | 11 587 | 2 912 | 633 | 11 | 4 | 14 |
| lanes v2 (negate as carry-in) | 10 948 | 2 912 | 633 | 11 | 4 | 14 |
| lanes v3 (experiment: no accumulate adder at all) | 8 907 | 2 912 | 633 | 11 | 4 | 14 |
| **lanes v4 (final: one 24-b accumulator)** | **10 902** | **1 888** | 597 | 11 | 4 | 14 |
| reduce | 568 | 0 | 251 | 0 | 0 | 15 |

- **Engine blocks 1–6:** front-end 2.6 k + planner 1.7 k + replay side 3.9 k + 4 × lanes 43.6 k + reduce 0.6 k ≈ **52.5 k LUT (45 % of 117 k)**. Also ≈ 8.8 k LUTRAM LUTs, 44 RAMB18 + 4 RAMB36, and 16 DSP48.
- **What the v3 experiment shows:** removing the accumulate adder entirely saves only 2 k LUTs per slice. Most of the 10.9 k is therefore the muxing around the 1 536-bit LUTRAM words (the drain's 16:1 selects, the read-modify-write path), which Yosys 0.33 maps less tightly than Vivado usually does. Backlog item: get Vivado's number first, then reduce it.
- **Depth:** the 14 (lanes) and 15 (reduce) LUT levels are 24- and 36-bit additions counted as LUT ripple. In Vivado they are CARRY8 chains. The other logic is shallow.

## 4. Design changes (A3 edited: version line, §6.5 per-lane line + RTL notes, §6.6 RTL notes, §10 Run-21 kit, §11 item 2, §12; project and repo `docs/`)
- **§6.5 (changed):** the lanes accumulate a = 16·acc0 + acc1 directly in one 24-b word per row (P-plane contributions enter 4 bits up), instead of 2 × 20-b banks. Bit-exact (linear); 24 b covers the analytic worst case (23 b); −35 % accumulator LUTRAM [est]. The drain loses its shift-and-add.
- **§6.5 (RTL notes):** an x / tier RAM in each lane block (the keep decision moved here in Run 20); negation through XOR + carry-in; fresh flags 2 × 16 instead of clearing the bank.
- **§6.6 (RTL notes):** s8 buffer in 4 banks (bank = 16-row word mod 4), so each DSP needs only a 16:1 select. Partial y is 2 parities × 4 banks in RAMB18 with a yval flag (first drain writes, the reduce clears). The reduce is driven by drain-done counts; the measured tail is 519 cycles.
- **Rejected:** a separate negate stage (v1); two accumulator banks (v1/v2); a clearing pass at the bank swap. **Deferred:** a "chase" reduce that would hide ≈ 256 of the 519 tail cycles. It needs a second partial-y read port, for ≈ 0.7 % of a token [est].

## 5. New in this run (papers)
- **MxGLUT** (Zhou et al., arXiv 2607.01607, Jul 2026): a LUT-centric broadcast-dataflow accelerator (28 nm) that runs FP8×INT4 linear layers and FP8 attention on one multiplier-free LUT datapath, weight-stationary in decode. It uses the same principle as our operand bus {0, x, 2x, 3x} broadcast to 64 lanes, so it belongs in the lane section of the thesis. https://arxiv.org/abs/2607.01607
- **SwiftKV** (Zhang et al., HUST, arXiv 2601.10953, Jan 2026): single-pass attention with running max / normaliser and 32 head processors on an Alveo U55C (HBM). Attention falls from 43 % to 3.2 % of decode latency; 81.5 tok/s. It is independent support for our online-softmax-in-blocks VU (A3 §7.5) and a recent FPGA decode row for related work (HBM card, not an edge board). https://arxiv.org/abs/2601.10953
- **EVA** (Duan et al., Duke, arXiv 2605.24144): a vector-quantised decode accelerator that multiplies inputs by the codebook first, so decode becomes GEMM (up to 11× vs FIGLUT). It cuts weight bytes with codebooks rather than per-token column budgets; related-work row and a possible "bytes vs quality" comparison point. https://arxiv.org/abs/2605.24144
- Checked: LUT-LLM (2511.06174; already noted in Run 14) and TeLLMe v2 (2510.15926; already in the baseline list).

## 6. Figures
<!-- FIGURES -->

## 7. What I need from Khalid
- **Vivado on `rtl/bs_lanes.sv` first** (out-of-context, part xck26-sfvc784-2LV-c, 250 MHz), then `bs_engine.sv` if you have time. Please send LUT / LUTRAM / FF / BRAM / DSP and the worst negative slack. Yosys says ≈ 10.9 k logic LUTs per lane block (83 % of the engine). If Vivado agrees, the lanes need a redesign before the VU is added; if it is much lower, we keep going.
- Confirm the §6.5 change: one 24-b accumulator per row (a = 16·acc0 + acc1) in place of two 20-b banks.
- Still open from Runs 19–20: Vivado on the front-end, planner and replay blocks; the simulator you will use (xsim / VCS / Questa).
- For Dr Arnidza: the engine datapath is now RTL and bit-exact on real Qwen3-0.6B matrices. Each matrix costs a fixed 519-cycle tail after its last DRAM beat (2.2 %) [sim].

## 8. Next steps
1. AGU next-entry prefetch (Run-20 backlog), re-measured with `tb_engine`.
2. Control FSM / descriptor fetch (block 7). Then one front-end → y_tile top (blocks 1–6 together) running the whole-token layer cases.
3. Lane LUT reduction once Vivado numbers arrive; chase reduce if the tail matters.
4. Week-3 digest: Saturday 19 Dec, PM run.

## 9. Sources
- MxGLUT: https://arxiv.org/abs/2607.01607
- SwiftKV: https://arxiv.org/abs/2601.10953
- EVA: https://arxiv.org/abs/2605.24144
- LUT-LLM: https://arxiv.org/abs/2511.06174 · TeLLMe v2: https://arxiv.org/abs/2510.15926
- Repo: `rtl/bs_lanes.sv`, `rtl/bs_reduce.sv`, `rtl/bs_engine.sv`, `sim/2026-12-13_run21_rtl_lanes/`
