# RTL (started 12 Dec 2026, Run 19)

SystemVerilog, parameterised, vendor primitives wrapped (FPGA ↔ ASIC). Build order and interfaces follow [`docs/A3_BitSieve_Architecture_Spec.md`](../docs/A3_BitSieve_Architecture_Spec.md) and the solid figures S1–S9.

| # | Module (planned) | Spec | Figure | First test |
|---|---|---|---|---|
| 1 | **`bs_frontend.sv` — written Run 19** (abs8, log-bin ×4, bin register, 4 partial histograms, scan ×2, r, pass-2 tier logic, tier FIFO) | A3 §6.1 | S4 | **PASS** bit-exact on 2 067 cases (suite, Run 8, real Qwen3), `sim/2026-12-12_run19_rtl_frontend/` |
| 2 | **`bs_planner.sv` — written Run 19** (collector, run start/end search, event register, pending entry with Θ merge; Plan RAM write port) | A3 §6.2 | S6 | **PASS**: every Plan RAM entry == golden `plan()` |
| 3 | `bs_agu` — replay AGU, 4 KB splitter, AXI4 read master | A3 §6.3 | S5, S6 | addresses vs packer; AXI VIP / memory model |
| 4 | `bs_router` — tag FIFO, SC / N0 / N1 routing | A3 §6.4 | S3 | beat routing |
| 5 | `bs_lanes` — operand bus, decode LUT, 64 lanes, sign latch, ping-pong acc banks | A3 §6.5 | S7 | S7(c): x = 5, w/s = −5.6875 → −455 (÷16 = −28.4375) |
| 6 | `bs_scale` — 4 × DSP48 drain, output buffer | A3 §6.6 | S7 | y vs numpy GEMV |
| 7 | `bs_ctrl` — FSM, descriptor fetch, CSRs, monitor counters | A3 §6.7, §7 | S3, S8 | counters vs plan |
| 8 | `bs_pcpi` — custom-0 decoder (bs.cfg / run / wait / stat) | A3 §7.2 | S8 | PicoRV32 firmware test |
| 9 | `soc_top` — PicoRV32, AXI interconnect, MIG DDR3, scratchpad, UART | A3 §3 | S1 | Week-6 board tests |

## Status (Run 19)
- Blocks 1–2 are in CI (`scripts/ci_sv.sh`, testbench `sim/2026-12-12_run19_rtl_frontend/sv/tb_fe_plan.sv`).
- Yosys 0.33 estimate: front-end ≈ 2.6 k LUT / 1.2 k FF, planner ≈ 1.7 k LUT / 0.9 k FF (≈ 3.7 % of the XCK26 LUTs together), ≤ 11 LUT levels between flops. Vivado synthesis + timing at 250 MHz still to be run (Khalid's machine).
- The PS-side MIG row of item 9 applies to the A7-Lite only; on the KV260 the engine uses the PS DDR4 through the HP ports (A3.1).
