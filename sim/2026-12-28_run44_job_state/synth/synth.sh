#!/usr/bin/env bash
# Run 44: Yosys 0.33 estimate (NOT Vivado) of bs_dispatch ORD 1 (bs_core default), Run-43 RTL (d1c3625) vs Run-44 RTL
# (round robin cleared at start); same recipe as Runs 41 / 42. usage: bash synth.sh -> synth_summary.txt
set -u; ROOT=$(cd ../../.. && pwd); P=$ROOT/work/run44/synth43; mkdir -p $P
git -C $ROOT show d1c3625:rtl/bs_dispatch.sv > $P/bs_dispatch.sv
one() {  # <tag> <file>
  timeout 1800 yosys -q -p "read_verilog -sv $2; chparam -set ORD 1 bs_dispatch; synth_xilinx -family xcup -top bs_dispatch -flatten; tee -q -o $1_stat.txt stat" >/dev/null 2>&1
  timeout 1800 yosys -p "read_verilog -sv $2; chparam -set ORD 1 bs_dispatch; synth -flatten -top bs_dispatch -run begin:fine; opt -full; techmap; opt; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep "Longest" > $1_depth.txt
  L=$(grep -E '^ +LUT[1-6] ' $1_stat.txt | awk '{s+=$2} END {print s}'); F=$(grep -E '^ +FD[A-Z]+ ' $1_stat.txt | awk '{s+=$2} END {print s}')
  echo "$1: LUT $L FF $F | $(cat $1_depth.txt)"
}
: > synth_summary.txt
one bs_dispatch_ord1_run43 $P/bs_dispatch.sv | tee -a synth_summary.txt
one bs_dispatch_ord1_run44 $ROOT/rtl/bs_dispatch.sv | tee -a synth_summary.txt
