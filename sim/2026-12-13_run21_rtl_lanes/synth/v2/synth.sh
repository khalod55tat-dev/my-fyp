#!/usr/bin/env bash
# Run 21: Yosys 0.33 resource / logic-depth estimate of RTL blocks 5-6 (NOT Vivado; no placement or timing).
#  (1) synth_xilinx -family xcup  -> LUT / FF / CARRY / RAMB / RAM32M / DSP counts (UltraScale+ cell library)
#  (2) synth + abc -lut 6 + ltp   -> longest combinational path in 6-input LUT levels (FF to FF; memories kept as
#      cells, so async LUTRAM reads count as one level, like Vivado's distributed RAM)
# usage: cd sim/2026-12-13_run21_rtl_lanes/synth && bash synth.sh [suffix] [rtl_dir]
set -u; SUF=${1:-}; RTL=${2:-../../../rtl}
ALL="$RTL/bs_lanes.sv $RTL/bs_reduce.sv"
for top in ${TOPS:-bs_lanes bs_reduce}; do
  timeout 1500 yosys -q -p "read_verilog -sv $ALL; synth_xilinx -family xcup -top $top -flatten; tee -q -o ${top}${SUF}_stat.txt stat" >/dev/null 2>&1
  timeout 1500 yosys -p "read_verilog -sv $ALL; synth -flatten -top $top -run begin:fine; opt -full; techmap; opt; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep "Longest" > ${top}${SUF}_depth.txt
  echo "$top$SUF: $(cat ${top}${SUF}_depth.txt) | $(grep -E 'LUT[1-6]? |FDRE|FDCE|RAMB|RAM32|RAM64|DSP' ${top}${SUF}_stat.txt | tr -s ' ' | tr '\n' ';')"
done
