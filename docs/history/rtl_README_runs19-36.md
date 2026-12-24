> Archived on 24 Dec 2026. This is the per-run build log of the RTL; the current overview is `rtl/README.md`.

# RTL (started 12 Dec 2026, Run 19)

SystemVerilog, parameterised, vendor primitives wrapped (FPGA ↔ ASIC). Build order and interfaces follow [`docs/A3_BitSieve_Architecture_Spec.md`](../A3_BitSieve_Architecture_Spec.md) and the solid figures S1–S9.

| # | Module (planned) | Spec | Figure | First test |
|---|---|---|---|---|
| 1 | **`bs_frontend.sv` — written Run 19** (abs8, log-bin ×4, bin register, 4 partial histograms, scan ×2, r, pass-2 tier logic, tier FIFO) | A3 §6.1 | S4 | **PASS** bit-exact on 2 067 cases (suite, Run 8, real Qwen3), `sim/2026-12-12_run19_rtl_frontend/` |
| 2 | **`bs_planner.sv` — written Run 19** (collector, run start/end search, event register, pending entry with Θ merge; Plan RAM write port) | A3 §6.2 | S6 | **PASS**: every Plan RAM entry == golden `plan()` |
| 3 | **`bs_dispatch.sv` + `bs_agu.sv` — written Run 20** (unit table from the Plan RAM writes, round-robin grants, ping-pong window; per slice FETCH → LOAD → PREP → ISSUE, 4 KB splitter, ≤ 16 outstanding, read tags) | A3 §6.3 | S5, S6 | **PASS**: every read = golden `agu16()`, `sim/2026-12-12_run20_rtl_replay/` |
| 4 | **`bs_router.sv` + `bs_stream_merge.sv` — written Run 20** (tag FIFO, beat labels SC / operand / STREAM; STREAM staging 2 × 256 B per slice in LUTRAM, in-order drain to the VU FIFO); top `bs_replay.sv` (Plan RAM + arbiter + 4 slices + merge) | A3 §6.4 | S3 | **PASS**: every beat label, final y (behavioural lanes), VU FIFO words |
| 5 | **`bs_lanes.sv` — written Run 21** (x / tier RAM, operand bus, decode LUT, 64 lanes, sign latch, one 24-b accumulator per row in LUTRAM banks with fresh flags) | A3 §6.5 | S7 | **PASS**: final y bit-exact; S7(c) x = 5, w/s = −5.6875 → −455 checked in the R21.1 worked example |
| 6 | **drain in `bs_lanes.sv` + `bs_reduce.sv` — written Run 21** (s8 buffer, 4 × DSP48 drain, partial y 2 × 4 × 256 × 36 b, 4-way reduce at 4 rows/cycle, `tiles_done`); top **`bs_engine.sv`** (blocks 3–6) | A3 §6.6 | S7 | **PASS**: y_tile = golden y.hex, `sim/2026-12-13_run21_rtl_lanes/` |
| 7 | **`bs_ctrl.sv` — written Run 22** (FSM IDLE/DESC/START/RUN/FLUSH/DONE, descriptor fetch + w6 chaining, 64-b monitor counters 0–8 + 11 JOBS); top **`bs_core.sv`** (ctrl + front-end + planner + engine, scratchpad ports A/B) | A3 §6.7, §7 | S3, S8 | **PASS**: 65 / 65 tb_core runs bit-exact x → y, counters = plan, `sim/2026-12-14_run22_agu_prefetch/` |
| 8 | **`bs_pcpi.sv` — written Run 24** (custom-0 decoder: bs.cfg / run / wait / stat, 2-cycle answers, job id, status word); PL control top **`bs_soc.sv`** (PicoRV32 from `third_party/picorv32.v` + 64 KB firmware BRAM + 4-bank 64 KB scratchpad + mailbox + bs_core) | A3 §7.2, §3 | S8, S1 | **PASS**: firmware runs real layers 0 / 13 / 27 bit-exact (8 descriptors, 7 mailbox records each), PCPI faults 1–3 caught, `sim/2026-12-15_run24_pcpi_firmware/`; **Run 30:** Gumbel CSRs at 0x1100_0000 (GSEED_LO / HI, TOK, GSCALE, GSH, GSTAT; `FAULT_CSR` 1–4), firmware LM-head runs greedy + Gumbel bit-exact incl. the real S2.0 head, `sim/2026-12-18_run30_soc_head/` |
| 9 | **`bs_topk.sv` — written Run 27** (LM-head top-K tracker: beat register + 4-wide pre-filter vs the root, FIFO 8, min-heap = root register + sibling-pair RAM (one level per cycle), fill → heapify → heapreplace → K extract-min steps in the golden order) | A3 §6.6 | S8 | **PASS**: 58 / 58 runs bit-exact incl. 20 real head screens, faults 1–7 caught, `sim/2026-12-16_run27_topk_rtl/`; not yet in bs_core |
| 10 | **`bs_gumbel.sv` — written Run 28** (Gumbel noise unit: `bs_gnu_ks` Speck32/64 key schedule FSM (21 cycles after seed_load), 4 × `bs_gnu_lane` 30-stage pipeline = block register, 22 ARX rounds, leading-one count, segmented ROM `bs_gumbel_rom.hex` (2 048 × 17 b), DSP scale, round half up, sat36; one stall enable; sits between the reduce and `bs_topk`). Bit-exact on the Run-14 vectors and on real head screens chained with `bs_topk`; `sim/2026-12-17_run28_gumbel_rtl/`. Yosys ≈ 5.8 k LUT, 4 DSP, 4 RAMB36 [est] |
| 11 | **`bs_refine.sv` — written Run 31, stage B pipelined Run 36** (stage B = free-running 18-cycle pipeline of `bs_fp_mul` / `bs_fp_i2f` / `bs_fp_add` (defined at the end of the file) + 8-entry result FIFO with credits; FAULT 10 / 11) (LM-head pass 2: tracker row list → 4 port slices (Q chunk c on HP port c, scale beat on port k mod 4, ≤ 16 outstanding, 16 INT8 MACs per beat) → stage A y2 = Σ s8·P → stage B fp32 final scale (A3 §7.5, fp16 subnormal S_i exact), Gumbel score with one `bs_gnu_lane` for g, pick (ties → lower row); result words {row, z}). Standalone block (not yet in `bs_core`); bit-exact on 11 synthetic + 14 real Qwen3-0.6B head cases; `sim/2026-12-21_run31_vu_pass2/`. Yosys ≈ 7.8 k LUT, 71 DSP, 41 levels (behavioural fp32) [est] |
| 10 | PS side of the SoC — PS mailbox, DDR window (HPC1), HP-port wrapper (KV260); MIG DDR3 + UART (A7-Lite) | A3 §3 | S1 | Week-6 board tests |

## Status (Run 22)
- `bs_core.sv` (blocks 1–7) runs a descriptor chain from the scratchpad: front-end, planner and engine start on one pulse and overlap; y_int goes back to the scratchpad. Only the scratchpad and the HP ports are modelled (`sv/tb_core.sv`). In CI. `bs_agu.sv` has a PF parameter (next-entry prefetch), default 0: measured, no gain. The front-end passes x with each tier word; the lane x / tier RAM is 4 banks (4 RAMB18) with a 4-column write port.

## Status (Run 21)
- Blocks 3–6 (`bs_engine.sv` = `bs_replay` + 4 × `bs_lanes` + `bs_reduce`) pass `sim/2026-12-13_run21_rtl_lanes/sv/tb_engine.sv`: everything from the Plan RAM to y_tile is RTL, `tiles_done` comes from the RTL reduce. Only the planner write stream, the front-end x / tier writes and the HP ports are modelled. In CI. Yosys estimate in the Run-21 report: the 4 × 64 lanes are most of the engine's logic.

## Status (Run 20)
- Blocks 3–4 (`bs_replay.sv` and its sub-blocks) pass `sim/2026-12-12_run20_rtl_replay/sv/tb_replay.sv` against the Run-12 randomised AXI BFM (Run-8, relocated, 48 real Qwen3-0.6B and STREAM cases) and are in CI. Yosys estimate in the Run-20 report.

## Status (Run 19)
- Blocks 1–2 are in CI (`scripts/ci_sv.sh`, testbench `sim/2026-12-12_run19_rtl_frontend/sv/tb_fe_plan.sv`).
- Yosys 0.33 estimate: front-end ≈ 2.6 k LUT / 1.2 k FF, planner ≈ 1.7 k LUT / 0.9 k FF (≈ 3.7 % of the XCK26 LUTs together), ≤ 11 LUT levels between flops. Vivado synthesis + timing at 250 MHz still to be run (Khalid's machine).
- The PS-side MIG row of item 9 applies to the A7-Lite only; on the KV260 the engine uses the PS DDR4 through the HP ports (A3.1).

## Status (Run 29)
- `bs_core.sv` (TOPK = 1) now contains blocks 9 (`bs_topk.sv`) and 10 (`bs_gumbel.sv`) on the y stream for topk_en descriptors; new ports `sk_we/sk_addr/sk_wdata` (result words) and `g_seed/g_seed_load/g_rk_ok/g_tok/g_scale/g_sh` (Gumbel CSRs); `bs_ctrl.sv` takes the chain pointer from w6[15:0] and n_pad from w6[31:16]. Builds that compile `bs_core.sv` must also compile `bs_gumbel.sv` and `bs_topk.sv` (ROM file `bs_gumbel_rom.hex`, parameter ROM_FILE). Testbench: `sim/2026-12-17_run29_head_core/sv/tb_head.sv`.

## Status (Run 33, review follow-ups)
- `bs_lanes.sv`: one adder per lane behind two extra pipeline registers (S1 → SA → SB → SC), adopted from the 22-Dec review prototype (`sim/2026-12-22_review_opus56/bs_lanes_review.sv`); bit-exact, +2 cycles per matrix; Yosys 11 286 → 7 769 LUT per lane block [est]. Ports unchanged.
- `bs_ctrl.sv` / `bs_core.sv`: new parameters SPY / SPX (scratchpad size in 64-b / 32-b words, default 65 536); a descriptor whose y / result region (y_dst + 1024 n_tiles, + K, or + 2K + 2) or x region (x_src + d_in/4) ends past them is rejected in START (err + irq). `bs_soc.sv` passes SPY 8 192 / SPX 16 384. FAULT_CTL 14 = check off (verification only).
- CI: `PART=1..4 bash scripts/ci_sv.sh`; the GitHub workflow runs the 4 parts in parallel.

## Status (Run 35, review left-overs (a) + (b))
- `bs_reduce.sv`: pair sums registered after the partial-y read (R2), final add in R3; queue reservation counts both reads in flight (used + a1 + a2 < 4); +1 cycle per tile, one beat per cycle kept; FAULT 15 = R2 read not reserved. Ports unchanged.
- `bs_gumbel.sv`: lanes run every cycle (en = 1), 32-entry output FIFO + credit counter, y_ready = !cnt[5] (register bit); latency 30 → 31; FAULT 7 = credit check off (FIFO overflow). Ports unchanged. The tracker's ready no longer reaches the reduce or the lane flip-flops in one cycle (8 607 → 0 FF bits on a ready-derived enable [est]).
