#!/usr/bin/env bash
# Run 41: Yosys 0.33 estimate (NOT Vivado) of the blocks that gained the tile-height input hs, Run-40 RTL (commit 23bb7f1)
# vs Run-41 RTL in the same recipe: synth_xilinx -family xcup -flatten (counts) + synth / abc -lut 6 / ltp (LUT levels).
# usage: cd sim/2026-12-26_run41_tile_height/synth && bash synth.sh    (results -> synth_summary.txt)
set -u; ROOT=$(cd ../../.. && pwd); P=/tmp/run41_rtl40; mkdir -p $P
for f in bs_router.sv bs_agu.sv bs_dispatch.sv bs_reduce.sv bs_lanes.sv bs_ctrl.sv; do git -C $ROOT show 23bb7f1:rtl/$f > $P/$f; done
one() {  # <tag> <file> <top>
  timeout 1800 yosys -q -p "read_verilog -sv $2; synth_xilinx -family xcup -top $3 -flatten; tee -q -o $1_stat.txt stat" >/dev/null 2>&1
  timeout 1800 yosys -p "read_verilog -sv $2; synth -flatten -top $3 -run begin:fine; opt -full; techmap; opt; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep "Longest" > $1_depth.txt
  L=$(grep -E '^ +LUT[1-6] ' $1_stat.txt | awk '{s+=$2} END {print s}'); F=$(grep -E '^ +FD[A-Z]+ ' $1_stat.txt | awk '{s+=$2} END {print s}')
  echo "$1: LUT $L FF $F | $(cat $1_depth.txt)"
}
: > synth_summary.txt
for b in bs_router bs_agu bs_dispatch bs_reduce bs_ctrl bs_lanes; do
  one ${b}_run40 $P/$b.sv $b | tee -a synth_summary.txt; one ${b}_run41 $ROOT/rtl/$b.sv $b | tee -a synth_summary.txt
done
