#!/usr/bin/env bash
# Run 33: Yosys 0.33 estimate (NOT Vivado) of the adopted one-adder lane and of bs_ctrl with the scratchpad bounds check.
#   Same recipes as Run 21 (lanes) and Run 22/29/32 (bs_ctrl): synth_xilinx -family xcup -flatten (counts) and
#   synth + abc -lut 6 + ltp (LUT levels). Run-32 versions (commit 328cb23) are synthesised in the same recipe.
# usage: cd sim/2026-12-22_run33_review_fixes/synth && bash synth.sh
set -u; ROOT=$(cd ../../.. && pwd); P=/tmp/run33_rtl32; mkdir -p $P
for f in bs_lanes.sv bs_ctrl.sv; do git -C $ROOT show 328cb23:rtl/$f > $P/$f; done
one() {  # <tag> <file> <top>
  timeout 1800 yosys -q -p "read_verilog -sv $2; synth_xilinx -family xcup -top $3 -flatten; tee -q -o $1_stat.txt stat" >/dev/null 2>&1
  timeout 1800 yosys -p "read_verilog -sv $2; synth -flatten -top $3 -run begin:fine; opt -full; techmap; opt; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep "Longest" > $1_depth.txt
  echo "$1: $(cat $1_depth.txt) | $(grep -E 'LUT[1-6]? |FDRE|FDCE|FDPE|RAMB|RAM32|RAM64|DSP|CARRY' $1_stat.txt | tr -s ' ' | tr '\n' ';')"
}
case ${1:-all} in
  lanes) one bs_lanes_run33 $ROOT/rtl/bs_lanes.sv bs_lanes; one bs_lanes_run32 $P/bs_lanes.sv bs_lanes ;;
  ctrl)  one bs_ctrl_run33 $ROOT/rtl/bs_ctrl.sv bs_ctrl; one bs_ctrl_run32 $P/bs_ctrl.sv bs_ctrl ;;
  *) bash $0 ctrl; bash $0 lanes ;;
esac
