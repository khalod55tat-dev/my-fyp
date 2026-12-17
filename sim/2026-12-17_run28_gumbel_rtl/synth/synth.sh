#!/usr/bin/env bash
# Run 28: Yosys 0.33 resource / logic-depth estimate (NOT Vivado) of the Gumbel noise unit (rtl/bs_gumbel.sv).
# Same recipe as Runs 20-27. usage: cd sim/2026-12-17_run28_gumbel_rtl/synth && bash synth.sh
set -u; RTL=$(cd ${RTL:-../../../rtl} && pwd); ROM="\"$RTL/bs_gumbel_rom.hex\""
one() { # top, suffix, chparam
  timeout 1500 yosys -q -p "read_verilog -sv $RTL/bs_gumbel.sv; $3 synth_xilinx -family xcup -top $1 -flatten; tee -q -o $1$2_stat.txt stat" >$1$2_synth.log 2>&1
  timeout 1500 yosys -p "read_verilog -sv $RTL/bs_gumbel.sv; $3 synth -flatten -top $1 -run begin:fine; opt -full; memory_map; opt; techmap; opt; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep "Longest" > $1$2_depth.txt
  echo "$1$2: $(cat $1$2_depth.txt) | $(grep -E 'LUT[1-6]? |FDRE|FDCE|FDPE|FDSE|SRL|RAMB|RAM32|RAM64|DSP|CARRY|Number of cells' $1$2_stat.txt | tr -s ' ' | tr '\n' ';')"
}
{ one bs_gumbel "" "chparam -set ROM_FILE $ROM bs_gumbel;"
  one bs_gnu_lane _carry0 "chparam -set ROM_FILE $ROM -set CARRY 0 bs_gnu_lane;"
  one bs_gnu_ks "" ""; } | tee synth_summary.txt
