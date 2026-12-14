#!/usr/bin/env bash
# Run 22: Yosys 0.33 resource / logic-depth estimate (NOT Vivado; no placement or timing) of
#   bs_agu with PF = 0 / 1 / 2 (next-entry prefetch), bs_ctrl (block 7), bs_frontend (t_x output added), and
#   (optional, ~10 min) bs_lanes with the banked x / tier RAM (TOPS="... bs_lanes").
# Same recipe as Run 20 / 21: synth_xilinx -family xcup for counts; synth + abc -lut 6 + ltp for LUT levels.
# usage: cd sim/2026-12-14_run22_agu_prefetch/synth && bash synth.sh
set -u; RTL=${RTL:-../../../rtl}
one() { # top, suffix, chparam
  timeout 1500 yosys -q -p "read_verilog -sv $3; $4 synth_xilinx -family xcup -top $1 -flatten; tee -q -o $1$2_stat.txt stat" >/dev/null 2>&1
  timeout 1500 yosys -p "read_verilog -sv $3; $4 synth -flatten -top $1 -run begin:fine; opt -full; techmap; opt; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep "Longest" > $1$2_depth.txt
  echo "$1$2: $(cat $1$2_depth.txt) | $(grep -E 'LUT[1-6]? |FDRE|FDCE|FDPE|RAMB|RAM32|RAM64|DSP' $1$2_stat.txt | tr -s ' ' | tr '\n' ';')"
}
for pf in 0 1 2; do one bs_agu _pf$pf "$RTL/bs_agu.sv" "chparam -set PF $pf bs_agu;"; done
one bs_ctrl "" "$RTL/bs_ctrl.sv" ""
one bs_frontend "" "$RTL/bs_frontend.sv" ""
for t in ${TOPS:-}; do one $t "" "$RTL/bs_lanes.sv" ""; done
