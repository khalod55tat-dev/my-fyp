# RTL (starts week of 7 Dec 2026)

SystemVerilog, parameterised, vendor primitives wrapped (FPGA ↔ ASIC). Build order and interfaces follow [`docs/A3_BitSieve_Architecture_Spec.md`](../docs/A3_BitSieve_Architecture_Spec.md) and the solid figures S1–S9.

| # | Module (planned) | Spec | Figure | First test |
|---|---|---|---|---|
| 1 | `bs_frontend` — abs8, log-bin, histogram, scan, tier encoder + admit counters, Tier RAM | A3 §6.1 | S4 | tier map == `budget_masks_hw()` on golden vectors |
| 2 | `bs_planner` — planner, coalescer (Θ), Plan RAM | A3 §6.2 | S6 | entry list == golden `plan()` |
| 3 | `bs_agu` — replay AGU, 4 KB splitter, AXI4 read master | A3 §6.3 | S5, S6 | addresses vs packer; AXI VIP / memory model |
| 4 | `bs_router` — tag FIFO, SC / N0 / N1 routing | A3 §6.4 | S3 | beat routing |
| 5 | `bs_lanes` — operand bus, decode LUT, 64 lanes, sign latch, ping-pong acc banks | A3 §6.5 | S7 | S7(c): x = 5, w/s = −5.6875 → −455 (÷16 = −28.4375) |
| 6 | `bs_scale` — 4 × DSP48 drain, output buffer | A3 §6.6 | S7 | y vs numpy GEMV |
| 7 | `bs_ctrl` — FSM, descriptor fetch, CSRs, monitor counters | A3 §6.7, §7 | S3, S8 | counters vs plan |
| 8 | `bs_pcpi` — custom-0 decoder (bs.cfg / run / wait / stat) | A3 §7.2 | S8 | PicoRV32 firmware test |
| 9 | `soc_top` — PicoRV32, AXI interconnect, MIG DDR3, scratchpad, UART | A3 §3 | S1 | Week-6 board tests |
