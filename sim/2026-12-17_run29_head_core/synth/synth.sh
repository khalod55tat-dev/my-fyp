#!/usr/bin/env bash
# Run 29: Yosys 0.33 resource / logic-depth estimate (NOT Vivado) of bs_ctrl with the head fields + checks (vs Run 22/23)
# and of the LM-head path wrapper (bs_gumbel + bs_topk as built inside bs_core). Same recipe as Runs 20-28.
set -u; RTL=${RTL:-../../../rtl}
one() { # top, suffix, files, chparam
  timeout 1500 yosys -q -p "read_verilog -sv $3; $4 synth_xilinx -family xcup -top $1 -flatten; tee -q -o $1$2_stat.txt stat" >/dev/null 2>&1
  timeout 1500 yosys -p "read_verilog -sv $3; $4 synth -flatten -top $1 -run begin:fine; opt -full; techmap; opt; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep "Longest" > $1$2_depth.txt
  echo "$1$2: $(cat $1$2_depth.txt) | $(grep -E 'LUT[1-6]? |FDRE|FDCE|FDPE|RAMB|RAM32|RAM64|DSP' $1$2_stat.txt | tr -s ' ' | tr '\n' ';')"
}
one bs_ctrl "" "$RTL/bs_ctrl.sv" ""
git -C $RTL/.. show b186fe8:rtl/bs_ctrl.sv > /tmp/bs_ctrl_r28.sv 2>/dev/null && one bs_ctrl _r28 "/tmp/bs_ctrl_r28.sv" ""
