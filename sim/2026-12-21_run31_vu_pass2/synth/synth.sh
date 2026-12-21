#!/usr/bin/env bash
# Run 31: Yosys 0.33 resource / logic-depth estimate (NOT Vivado) of the LM-head pass-2 refine unit (rtl/bs_refine.sv,
# block 11, with its Gumbel lane from rtl/bs_gumbel.sv). Same recipe as Runs 20-30.
# usage: cd sim/2026-12-21_run31_vu_pass2/synth && bash synth.sh
set -u; RTL=$(cd ${RTL:-../../../rtl} && pwd); ROM="\"$RTL/bs_gumbel_rom.hex\""
SRC="$RTL/bs_gumbel.sv $RTL/bs_refine.sv"
one() { # top, suffix, chparam
  # the SAT-based 'share' pass runs out of memory (> 5 GB) on the fp32 functions of stage B, so it is skipped:
  # synth_xilinx up to map_dsp, the coarse section without share, then synth_xilinx from map_memory (Run 31 note)
  X="synth_xilinx -family xcup -top $1 -flatten"
  timeout 2400 yosys -q -p "read_verilog -sv $SRC; $3 $X -run :coarse; techmap -map +/cmp2lut.v -map +/cmp2lcu.v -D LUT_WIDTH=6; alumacc; opt; memory -nomap; opt_clean; $X -run map_memory:; tee -q -o $1$2_stat.txt stat" >$1$2_synth.log 2>&1
  timeout 2400 yosys -p "read_verilog -sv $SRC; $3 synth -flatten -noshare -top $1 -run begin:fine; opt -full; memory_map; opt; techmap; opt; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep "Longest" > $1$2_depth.txt
  echo "$1$2: $(cat $1$2_depth.txt) | $(grep -E 'LUT[1-6]? |FDRE|FDCE|FDPE|FDSE|SRL|RAMB|RAM32|RAM64|DSP|CARRY|Number of cells' $1$2_stat.txt | tr -s ' ' | tr '\n' ';')"
}
{ one bs_refine "" "chparam -set ROM_FILE $ROM bs_refine;"; } | tee synth_summary.txt
