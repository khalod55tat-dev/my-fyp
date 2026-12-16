#!/usr/bin/env bash
# Run 26: Yosys 0.33 resource / logic-depth estimate (NOT Vivado) of bs_dispatch with ORD = 0 (plan order) and
# ORD = 1 (largest unit first: beats per unit, taken mask, serial scanner). Same recipe as Runs 20-25.
# usage: cd sim/2026-12-16_run26_matrix_tail/synth && bash synth.sh
set -u; RTL=${RTL:-../../../rtl}
one() { # top, suffix, files, chparam
  timeout 1500 yosys -q -p "read_verilog -sv $3; $4 synth_xilinx -family xcup -top $1 -flatten; tee -q -o $1$2_stat.txt stat" >/dev/null 2>&1
  timeout 1500 yosys -p "read_verilog -sv $3; $4 synth -flatten -top $1 -run begin:fine; opt -full; techmap; opt; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep "Longest" > $1$2_depth.txt
  echo "$1$2: $(cat $1$2_depth.txt) | $(grep -E 'LUT[1-6]? |FDRE|FDCE|FDPE|RAMB|RAM32|RAM64|DSP|Number of cells' $1$2_stat.txt | tr -s ' ' | tr '\n' ';')"
}
for o in 0 1; do one bs_dispatch _ord$o "$RTL/bs_dispatch.sv" "chparam -set ORD $o bs_dispatch;"; done | tee synth_summary.txt
