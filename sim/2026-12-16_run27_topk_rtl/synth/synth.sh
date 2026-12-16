#!/usr/bin/env bash
# Run 27: Yosys 0.33 resource / logic-depth estimate (NOT Vivado) of bs_topk at LK = 9 (K <= 512) and LK = 7 (K <= 128).
# Same recipe as Runs 20-26. usage: cd sim/2026-12-16_run27_topk_rtl/synth && bash synth.sh
set -u; RTL=${RTL:-../../../rtl}
one() { # top, suffix, files, chparam
  timeout 1500 yosys -q -p "read_verilog -sv $3; $4 synth_xilinx -family xcup -top $1 -flatten; tee -q -o $1$2_stat.txt stat" >/dev/null 2>&1
  timeout 1500 yosys -p "read_verilog -sv $3; $4 synth -flatten -top $1 -run begin:fine; opt -full; memory_map; opt; techmap; opt; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep "Longest" > $1$2_depth.txt
  echo "$1$2: $(cat $1$2_depth.txt) | $(grep -E 'LUT[1-6]? |FDRE|FDCE|FDPE|FDSE|RAMB|RAM32|RAM64|DSP|CARRY|Number of cells' $1$2_stat.txt | tr -s ' ' | tr '\n' ';')"
}
for lk in 9 7; do one bs_topk _lk$lk "$RTL/bs_topk.sv" "chparam -set LK $lk bs_topk;"; done | tee synth_summary.txt
