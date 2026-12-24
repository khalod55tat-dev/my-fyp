#!/usr/bin/env bash
# Run 37: Yosys 0.33 resource / LUT-level estimate (NOT Vivado) of rtl/bs_vu_norm.sv, same recipe as Runs 31-36.
# usage (repo root): bash sim/2026-12-24_run37_vu_rmsnorm/synth/synth.sh
set -u; H=$(cd "$(dirname "$0")" && pwd); RTL=$(cd $H/../../../rtl && pwd); cd $H
SRC="$RTL/bs_gumbel.sv $RTL/bs_refine.sv $RTL/bs_vu_norm.sv"; T=bs_vu_norm
X="synth_xilinx -family xcup -top $T -flatten"
timeout 3000 yosys -q -p "read_verilog -sv $SRC; $X -run :coarse; techmap -map +/cmp2lut.v -map +/cmp2lcu.v -D LUT_WIDTH=6; alumacc; opt; memory -nomap; opt_clean; $X -run map_memory:; tee -q -o ${T}_stat.txt stat" > ${T}_synth.log 2>&1
# depth: generic LUT6 netlist with the 24 x 24 products replaced by free inputs (they are DSP48E2 cascades in Vivado)
sed 's/p1 <= {1.b1, a\[22:0\]} \* {1.b1, b\[22:0\]};/p1 <= {a[23:0], b[23:0]};/' $RTL/bs_refine.sv > nomul_refine.sv
timeout 3000 yosys -p "read_verilog -sv $RTL/bs_gumbel.sv $H/nomul_refine.sv $RTL/bs_vu_norm.sv; synth -flatten -noshare -top $T -run begin:fine; opt -full; memory_map; opt; techmap; opt; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep "Longest" > ${T}_depth.txt
echo "$T: $(cat ${T}_depth.txt) | $(grep -E 'LUT[1-6]? |FDRE|FDCE|FDPE|FDSE|SRL|RAMB|RAM32|RAM64|DSP|CARRY|MUXF|Number of cells' ${T}_stat.txt | tr -s ' ' | tr '\n' ';')" | tee synth_summary.txt
rm -f nomul_refine.sv
