#!/usr/bin/env bash
# Run 42: Yosys 0.33 estimate (NOT Vivado) of bs_dispatch, Run-41 RTL (commit c48081a) vs Run-42 RTL (tile strides set
# once at start), ORD 0 (block default) and ORD 1 (bs_core default), same recipe as Run 41:
# synth_xilinx -family xcup -flatten (counts) + synth / abc -lut 6 / ltp (LUT levels).
# usage: cd sim/2026-12-27_run42_tile_followups/synth && bash synth.sh    (results -> synth_summary.txt)
set -u; ROOT=$(cd ../../.. && pwd); P=/tmp/run42_rtl41; mkdir -p $P
git -C $ROOT show c48081a:rtl/bs_dispatch.sv > $P/bs_dispatch.sv
one() {  # <tag> <file> <ORD>
  timeout 1800 yosys -q -p "read_verilog -sv $2; chparam -set ORD $3 bs_dispatch; synth_xilinx -family xcup -top bs_dispatch -flatten; tee -q -o $1_stat.txt stat" >/dev/null 2>&1
  timeout 1800 yosys -p "read_verilog -sv $2; chparam -set ORD $3 bs_dispatch; synth -flatten -top bs_dispatch -run begin:fine; opt -full; techmap; opt; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep "Longest" > $1_depth.txt
  L=$(grep -E '^ +LUT[1-6] ' $1_stat.txt | awk '{s+=$2} END {print s}'); F=$(grep -E '^ +FD[A-Z]+ ' $1_stat.txt | awk '{s+=$2} END {print s}')
  echo "$1: LUT $L FF $F | $(cat $1_depth.txt)"
}
: > synth_summary.txt
for o in 0 1; do
  one bs_dispatch_ord${o}_run41 $P/bs_dispatch.sv $o | tee -a synth_summary.txt
  one bs_dispatch_ord${o}_run42 $ROOT/rtl/bs_dispatch.sv $o | tee -a synth_summary.txt
done
