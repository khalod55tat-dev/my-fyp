#!/usr/bin/env bash
# Run 19: Yosys 0.33 resource / logic-depth estimate of the RTL blocks (NOT Vivado; no placement or timing).
#  (1) synth_xilinx -family xcup  -> LUT / FF / CARRY / MUXF counts (UltraScale+ cell library)
#  (2) synth + abc -lut 6 + ltp   -> longest combinational path in 6-input LUT levels (FF to FF)
# usage: cd sim/2026-12-12_run19_rtl_frontend/synth && bash synth.sh [suffix] [rtl_dir]
set -u; SUF=${1:-}; RTL=${2:-../../../rtl}
for top in bs_frontend bs_planner; do
  yosys -q -p "read_verilog -sv $RTL/$top.sv; synth_xilinx -family xcup -top $top -flatten; tee -q -o ${top}${SUF}_stat.txt stat" >/dev/null 2>&1
  yosys -p "read_verilog -sv $RTL/$top.sv; synth -flatten -top $top; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep "Longest" > ${top}${SUF}_depth.txt
  echo "$top$SUF: $(cat ${top}${SUF}_depth.txt)"
done
