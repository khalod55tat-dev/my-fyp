#!/usr/bin/env bash
# Run 43: Yosys 0.33 estimate (NOT Vivado) of bs_dcheck, Run-42 RTL (commit 86d4fa5) vs Run-43 RTL (tile height hs).
# Recipe as Runs 41/42: synth_xilinx -family xcup -flatten (counts) + synth / abc -lut 6 / ltp (LUT levels).
# usage: cd sim/2026-12-27_run43_board_hs/synth && bash synth.sh   (-> synth_summary.txt)
set -u; ROOT=$(cd ../../.. && pwd); P=/tmp/run43_rtl42; mkdir -p $P
git -C $ROOT show 86d4fa5:rtl/board/bs_dcheck.sv > $P/bs_dcheck.sv
one() {
  timeout 1800 yosys -q -p "read_verilog -sv $2; synth_xilinx -family xcup -top bs_dcheck -flatten; tee -q -o $1_stat.txt stat" >/dev/null 2>&1
  timeout 1800 yosys -p "read_verilog -sv $2; synth -flatten -top bs_dcheck -run begin:fine; opt -full; techmap; opt; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep "Longest" > $1_depth.txt
  L=$(grep -E '^ +LUT[1-6] ' $1_stat.txt | awk '{s+=$2} END {print s}'); F=$(grep -E '^ +FD[A-Z]+ ' $1_stat.txt | awk '{s+=$2} END {print s}')
  echo "$1: LUT $L FF $F | $(cat $1_depth.txt)"
}
: > synth_summary.txt
one bs_dcheck_run42 $P/bs_dcheck.sv | tee -a synth_summary.txt
one bs_dcheck_run43 $ROOT/rtl/board/bs_dcheck.sv | tee -a synth_summary.txt
