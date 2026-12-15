# Run 24 (2026-12-15 AM): RTL block 8 (bs_pcpi) + PicoRV32 firmware running a real layer through bs_core

**What:** the PCPI decoder `rtl/bs_pcpi.sv` (A3 §7.2: bs.cfg / bs.run / bs.wait / bs.stat) and the PL control top
`rtl/bs_soc.sv` (PicoRV32 RV32I + PCPI from `rtl/third_party/picorv32.v`, 64 KB firmware BRAM, 64 KB scratchpad in
4 × 64-b banks, mailbox, `bs_core`). A C firmware (`fw/`) runs one real Qwen3-0.6B layer through the engine and reports
each run to the mailbox; `sv/tb_soc.sv` checks every y row and every report.

Labels: all results are **[sim]** (Icarus Verilog 12, RTL; only the 4 HP ports are modelled, by the Run-12 randomised
AXI read-slave BFM, nominal profile `+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160`, seed 7) on **real** Qwen3-0.6B weights
× real activations (Run-19 `real_mini`, prompt 'en', last position: each group's x is the FP model's input to that
group, not chained through BitSieve, because the VU is not RTL yet). Resource numbers are **[est]** (Yosys 0.33
`synth_xilinx -family xcup`, not Vivado). The synthetic CI layer is **synthetic** (random weights / activations).

## Files
| File | What |
|---|---|
| `gen_layer.py` | packs the 4 matrices of one layer into one DRAM image (4 KB-aligned regions), golden y (beat-level `run_matrix` == `reference_int` asserted), `fw_data.h`, `order.hex`, `expect.hex`, `case.json`; `fmt = syn` = small synthetic CI layer |
| `fw/` | `start.S`, `link.ld`, `bs.h` (PCPI inline asm, `.insn r 0x0B, funct3, 0, rd, rs1, x0`), `main.c` (run program, 17-word mailbox records), `build.sh` (riscv64-unknown-elf-gcc -march=rv32i → `fw.hex`) |
| `sv/tb_soc.sv`, `sv/build.sh`, `sv/run_sv.sh` | testbench (y rows per descriptor, mailbox records vs `expect.hex`, trap, AXI protocol), build, regression (`layers`, `faults`) |
| `vectors/syn_layer/` | synthetic CI layer (d_in 128/256/128/384, 2+1+1+1 tiles) incl. `fw.hex` and `fw.lst` |
| `analyse.py`, `charts.py` | `analysis.json`, `tables.md`, `R24_2_firmware_timeline.png`, `R24_3_chain_util.png` |
| `sv_results.txt`, `mb/` | regression lines and raw mailbox logs |
| `synth/synth.sh` | Yosys estimates for bs_pcpi and the PicoRV32 configuration |

## Firmware run program (same for every layer)
records 0–3: qkv, o, gate;up, down, one `bs.cfg / bs.run / bs.wait` each (A3 §7.4 order), y at row 0 · record 4: one
hardware chain qkv → o → down (w6 links), y at rows 0 / 4096 / 5120 · record 5: invalid descriptor (d_in = 0) → status
err, nothing read, JOBS 0 · record 6: o again (bs.cfg clears err). The firmware copies x into the scratchpad before each
run; in the real SoC the VU writes x, so the copy time is not part of the control cost.

## Commands (repo root)
```
apt-get install -y iverilog yosys gcc-riscv64-unknown-elf
bash scripts/get_qwen3.sh
for L in 13 0 27; do python3 sim/2026-12-15_run24_pcpi_firmware/gen_layer.py $L N3.0 work/run24/L${L}_N3.0
  bash sim/2026-12-15_run24_pcpi_firmware/fw/build.sh work/run24/L${L}_N3.0; done
bash sim/2026-12-15_run24_pcpi_firmware/sv/run_sv.sh all        # ≈ 15 min per layer in Icarus, 2 in parallel
python3 sim/2026-12-15_run24_pcpi_firmware/analyse.py && python3 sim/2026-12-15_run24_pcpi_firmware/charts.py
bash sim/2026-12-15_run24_pcpi_firmware/synth/synth.sh
```
CI (`scripts/ci_sv.sh`) runs the synthetic layer and PCPI faults 1–3 (1 bs.wait does not wait, 2 bs.cfg address one
word off, 3 job id not counted).
