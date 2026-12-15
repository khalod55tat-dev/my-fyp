#!/usr/bin/env bash
# Yosys 0.33 estimates (synth_xilinx -family xcup, not Vivado) for the Run-24 blocks:
#   bs_pcpi alone; picorv32 as configured in bs_soc (RV32I, PCPI, counters, no MUL/DIV/IRQ)
cd "$(dirname "$0")"; R=../../../rtl
yosys -q -p "read_verilog -sv $R/bs_pcpi.sv; synth_xilinx -family xcup -top bs_pcpi -flatten; tee -o bs_pcpi_stat.txt stat" > bs_pcpi.log 2>&1
yosys -q -p "read_verilog $R/third_party/picorv32.v; chparam -set ENABLE_PCPI 1 -set COMPRESSED_ISA 0 -set ENABLE_IRQ 0 -set ENABLE_MUL 0 -set ENABLE_DIV 0 -set STACKADDR 65536 picorv32; synth_xilinx -family xcup -top picorv32 -flatten; tee -o picorv32_stat.txt stat" > picorv32.log 2>&1
for f in bs_pcpi picorv32; do echo "== $f"; grep -E "LUT[1-6]|FDCE|FDRE|FDPE|FDSE|RAM|CARRY8|Number of cells" ${f}_stat.txt; done
