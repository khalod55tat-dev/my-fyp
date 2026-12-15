# BitSieve Run 24 · 2026-12-15 · AM · RTL block 8 (bs_pcpi) + PicoRV32 firmware running a real layer through bs_core

**Main item (decided unattended):** the next item named by Runs 22 and 23 and at the top of BACKLOG: the PCPI decoder `bs_pcpi` on a PicoRV32, and firmware that runs one real layer (qkv, o, gate;up, down) through `bs_core`, checked against the golden y. I also wrote the PL control top it needs (`bs_soc`: CPU + firmware BRAM + scratchpad + mailbox + engine). The PS side (mailbox to Linux / bare-metal, DDR window, HP-port wrapper) is left for the bring-up item.

## Summary
- **The engine is now driven by real firmware.** A C program on the RTL PicoRV32 uses the four custom-0 instructions (`bs.cfg`, `bs.run`, `bs.wait`, `bs.stat`) to run one real Qwen3-0.6B layer through `bs_core`. **Layers 0, 13 and 27 (N3.0) pass bit-exact**: every y row of all 8 descriptors per layer is correct, and all 7 firmware reports per layer (job id, status, counters, the firmware's own check word of y) match the golden model. This holds under the randomised AXI BFM [sim, real weights].
- **The control cost is negligible:** `bs.cfg` + `bs.run` take 18 cycles, `bs.wait` returns 2 cycles after the engine goes idle, and 8 counter reads take 83 cycles. That is **103 cycles per matrix, 0.38 % of the engine time** of a layer (20 cycles, 0.07 %, without the counter reads) [sim]. Over a whole token this is about 113 runs × 103 cycles ≈ 46 µs [est from sim].
- **A descriptor chain (w6) saves no engine time.** The qkv → o → down chain takes 65 382 cycles, against 65 385 for the same three matrices run separately (layer 13; layers 0 and 27: −0.15 % / −0.21 %, within BFM noise) [sim]. The descriptors of a chain run back to back, so the chain only saves the ≈ 100 CPU cycles per matrix.
- **The CPU must not move x.** Copying x by firmware costs about 30 cycles per 32-b word on the PicoRV32: 22 771 cycles for down's 3 KB, more than the 21 689 cycles the engine needs for down itself [sim]. This confirms A3 §7.4: the VU writes x into the scratchpad and the firmware only issues commands.
- **New block costs** (Yosys [est, not Vivado]): bs_pcpi ≈ 100 LUT / 86 FF; PicoRV32 (RV32I + PCPI + counters) ≈ 1.1 k LUT / 0.6 k FF. The 3 planted PCPI faults are all caught, and a synthetic layer + the faults run in CI.

## What I did (repo paths)
- **RTL block 8, `rtl/bs_pcpi.sv`:** custom-0 decoder (opcode 0001011, funct7 0, funct3 0–3); every command answers in 2 cycles; `bs.wait` holds `pcpi_wait` until the engine is idle (a pending-start flag stops a wait right after a run from slipping through); `bs.run` returns a job id (−1 if busy); `bs.stat` reads the low or high half of a 64-b counter. Planted faults: 1 = `bs.wait` does not wait, 2 = `bs.cfg` address one word off, 3 = job id not counted.
- **PL control top, `rtl/bs_soc.sv`:** the PicoRV32 (`rtl/third_party/picorv32.v`, YosysHQ, ISC licence, main branch, sha256 0836…0622), a 64 KB firmware BRAM, a **64 KB scratchpad in 4 banks × 2 048 × 64 b** (64-b word q in bank q[5:4], so the 4 y rows r + 16k written per cycle land in 4 banks), a mailbox at 0x1000_0000, and `bs_core` (Run-23 RTL, unchanged). The CPU waits (mem_ready low) while the engine owns the scratchpad.
- **Firmware, `sim/2026-12-15_run24_pcpi_firmware/fw/`:** `start.S`, `link.ld`, `bs.h` (inline `.insn r 0x0B, f3, 0, rd, rs1, x0`), `main.c`; built by `build.sh` with riscv64-unknown-elf-gcc 13.2 `-march=rv32i` (8.8 KB). Run program: records 0–3 = qkv, o, gate;up, down with one cfg/run/wait each (A3 §7.4 order); record 4 = one chain qkv → o → down; record 5 = an invalid descriptor (d_in = 0); record 6 = o again (bs.cfg clears the error). Each run sends a 17-word mailbox record (job id, status, 8 counters, `rdcycle` stamps, a check word of each y region; a rotate-xor-add sum, because a byte-wise CRC-32 took ≈ 1 M CPU cycles per 32 KB in simulation).
- **Vectors, `gen_layer.py`:** packs the 4 matrices of one layer into one DRAM image (4 KB-aligned regions; ≈ 15.9 MB at N3.0), runs the golden model (beat-level `run_matrix` = `reference_int` asserted; golden beats = the agu16 read list) and writes `fw_data.h`, `order.hex`, `expect.hex`, `case.json`; `fmt = syn` builds a small synthetic CI layer (`vectors/syn_layer/`).
- **Testbench, `sv/tb_soc.sv`:** every y row bs_core writes vs the golden y of the running descriptor (each row exactly once), every mailbox record vs `expect.hex`, no CPU trap, no CPU scratchpad access while busy, AXI protocol (Run-12 BFM). `sv/run_sv.sh` runs the layers and faults; `analyse.py` → `analysis.json`, `tables.md`; `charts.py`; `synth/synth.sh` (Yosys).
- **CI, `scripts/ci_sv.sh`:** +1 positive check (synthetic layer, all 7 records) and +3 negative checks (PCPI faults 1–3); positive threshold 49.

## Results

### Firmware runs of one real layer [sim; Icarus 12, nominal BFM, seed 7; real Qwen3-0.6B weights × real activations]
| layer | verdict | total cycles | engine busy, 4 matrices | control, 4 matrices | control / engine |
|---|---|---|---|---|---|
| 0 | PASS (8 descriptors, 7 records, 0 mismatches) | 2 226 728 | 107 638 | 412 | 0.38 % |
| 13 | PASS | 2 225 357 | 107 053 | 412 | 0.38 % |
| 27 | PASS | 2 231 181 | 109 567 | 412 | 0.38 % |

Most of the total cycles are firmware copying x and computing the y check words; both are test scaffolding, not part of the control cost.

Layer 13 per record [sim]:

| record | run | status | BEATS_TOTAL | AXI_TXN | JOBS | CYC_BUSY | HP util | cfg+run | wait after idle | 8 × stat | x copy |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 0 | qkv | 0x00010005 | 100 352 | 6 272 | 1 | 27 957 | 0.897 | 18 | 2 | 83 | 7 920 |
| 1 | o | 0x00010005 | 50 176 | 3 136 | 1 | 15 739 | 0.797 | 18 | 2 | 83 | 15 347 |
| 2 | gate;up | 0x00010005 | 150 528 | 9 408 | 1 | 41 668 | 0.903 | 18 | 2 | 83 | 7 923 |
| 3 | down | 0x00010005 | 75 264 | 4 704 | 1 | 21 689 | 0.868 | 18 | 2 | 83 | 22 771 |
| 4 | chain qkv→o→down | 0x00030005 | 225 792 | 14 112 | 3 | 65 382 | 0.863 | 18 | 2 | 83 | 45 977 |
| 5 | bad descriptor (d_in = 0) | 0x00000007 | 0 | 0 | 0 | 11 | — | 18 | 2 | 83 | 7 961 |
| 6 | o after the error | 0x00010005 | 50 176 | 3 136 | 1 | 15 767 | 0.796 | 18 | 2 | 83 | 15 347 |

Status bits: {JOBS[31:16], irq seen[2], err[1], done[0]}. The bad descriptor gives err + irq, nothing read and JOBS 0; the next bs.cfg clears it. The full tables for layers 0 and 27 are in `tables.md`.

### Planted faults and CI [sim]
| fault | effect | result |
|---|---|---|
| 1 bs.wait does not wait | the firmware reads stale counters and y | FAIL at record 0 → detected |
| 2 bs.cfg address +1 word | descriptor rejected (misaligned fields) | FAIL at record 0 → detected |
| 3 job id not counted | record 1 reports job id 1 | FAIL at record 1 → detected |
| synthetic CI layer (seed 3) | 7 records, 8 descriptors | PASS, 1.07 M cycles |

### Resources (Yosys 0.33 synth_xilinx xcup) [est, not Vivado]
| block | LUT | FF | other |
|---|---|---|---|
| bs_pcpi | ≈ 100 | 86 | — |
| PicoRV32 (RV32I, PCPI, 64-b counters, dual-port regs) | ≈ 1 099 | 612 | 6 RAM32M16 (register file) |

Caveats: the activations are the FP model's inputs to each group, not chained through BitSieve (no VU RTL yet); only the HP ports are modelled; the chain-vs-separate difference is within the BFM's random variation; the total-cycle figure is dominated by test scaffolding (x copy, check word).

## Design changes
A3 edited (version line, §3 scratchpad row, §7.2 encodings + measured cost, §10 Run-24 kit, §11 item 2, §12; in the project and in repo `docs/`):
- **§7.2 encodings fixed:** bs.cfg rs1 = CPU address of the descriptor (bits [15:2] = word address), ignored while busy; bs.run rd = job id, or −1 when busy (no queue in v1); bs.wait rd = {JOBS[15:0], 13'b0, irq, err, done}; bs.stat rs1[3:0] = counter, rs1[4] = high half; unknown funct3 / funct7 trap as illegal instructions.
- **§3 scratchpad banking:** 4 × 2 048 × 64 b, 64-b word q in bank q[5:4]. y_dst is a 64-b word offset; x_src and the descriptor address are 32-b word offsets. The CPU waits while the engine owns the scratchpad.
- **No change to blocks 1–7.**
- **Not adopted / noted:** hardware descriptor chaining does not shorten a layer, because chained descriptors do not overlap. In a real layer each matrix also depends on the VU output of the previous one, so a chain would only be useful for independent matrices, which are already stacked (q/k/v, gate/up).

## New in this run (papers and tools)
- **RISCBench** (Ojika et al., arXiv 2603.06580): a benchmark and a "sustained instantaneous throughput" metric for how RISC-V orchestration limits sustained accelerator throughput on FPGAs. It is the question this run measured for BitSieve: our orchestration cost is ≈ 0.4 % because one instruction starts a whole matrix. It gives no numbers yet, so it is cited as framing only. https://arxiv.org/abs/2603.06580
- **FPGA-accelerated RISC-V ISA extensions** (Parameshwara & Mokashi, arXiv 2511.06955): custom RISC-V instructions that hand conv / GEMM / ReLU to PL accelerators on a PYNQ-Z2 (2.14× vs a Cortex-A9). It is the closest recent "custom instruction → FPGA accelerator" control model. Its instructions work per operator tile; ours start a whole budget-planned matrix. https://arxiv.org/abs/2511.06955
- **MARVEL** (Kumar M et al., arXiv 2508.01800): profile-driven custom RISC-V extensions (fused MAC, hardware loops) on a ZCU104 at 100 MHz, 2× speed-up for CNNs. It contrasts with our choice to keep the CPU out of the datapath. https://arxiv.org/abs/2508.01800
- **PCPI reference:** the KU Leuven HW/SW co-design course page on the Pico Co-Processor Interface (handshake and the 16-cycle timeout we rely on), next to the PicoRV32 sources. https://kuleuven-diepenbeek.github.io/hwswcodesign-course/200_coprocessor/202_pcpi · https://github.com/YosysHQ/picorv32

<!-- FIGURES -->

## What I need from Khalid
- **Confirm the §7.2 encodings** before the PS side is written: bs.cfg takes the CPU address of the descriptor, bs.run returns a job id (−1 when busy), the bs.wait status layout, and bs.stat rs1[4] = high half. If you prefer a command queue (several bs.run calls in flight), say so now; the results above show it is not needed for speed.
- **Vivado OOC** (still the most useful input): `rtl/bs_lanes.sv`, then `rtl/bs_core.sv`, and now also `rtl/bs_soc.sv` (xck26-sfvc784-2LV-c, 250 MHz). Please check that PicoRV32 meets 250 MHz in this configuration; if it does not, the CPU + PCPI can move to a slower clock with a CDC on the 4 command signals.
- **For Dr Arnidza:** firmware on the RTL RISC-V core now runs a real Qwen3-0.6B layer through the engine bit-exact, and the RISC-V control costs 0.38 % of the engine time [sim]. This supports contribution C5 (RISC-V PCPI control + hardware counters) with a measured number.
- **For your merge on 19–20 Dec:** this run adds new files (`rtl/bs_pcpi.sv`, `rtl/bs_soc.sv`, `rtl/third_party/picorv32.v`) and changes no Run-23 RTL.

## Next steps
1. A SymbiYosys response-bound proof (A-QED idea) on bs_planner + bs_dispatch, and "every accepted plan word read once" on bs_replay.
2. End-of-matrix imbalance (o runs at 0.77–0.80 HP utilisation in every layer here): a Stream-K-style split of the last units with `tb_engine +ATT`.
3. The top-K tracker RTL (two-pass LM head pass 1), then the VU, with the whole-token case as the top-level test.
4. Week-3 digest on Saturday 19 Dec (PM run).

## Sources
- Ojika et al., RISCBench, https://arxiv.org/abs/2603.06580
- Parameshwara & Mokashi, FPGA-Accelerated RISC-V ISA Extensions, https://arxiv.org/abs/2511.06955
- Kumar M et al., MARVEL, https://arxiv.org/abs/2508.01800
- KU Leuven HW/SW co-design course, PCPI, https://kuleuven-diepenbeek.github.io/hwswcodesign-course/200_coprocessor/202_pcpi
- YosysHQ PicoRV32, https://github.com/YosysHQ/picorv32
- Stream-K (backlog item), https://arxiv.org/abs/2301.03598
- A-QED (backlog item), https://vast.cs.ucla.edu/sites/default/files/publications/AQED.DAC_.2020.pdf
