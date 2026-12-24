#!/usr/bin/env bash
# Run 36: Yosys 0.33 resource / LUT-level estimate (NOT Vivado) of rtl/bs_refine.sv (block 11) before / after the
# stage-B pipelining, plus the three fp32 operators alone. Same recipe as Run 31 (share pass skipped).
# usage: bash synth.sh <rtl dir> <tag> [ops]
set -u; RTL=$(cd $1 && pwd); TAG=$2; H=$(cd "$(dirname "$0")" && pwd); mkdir -p $H/$TAG; cd $H/$TAG
ROM="\"$RTL/bs_gumbel_rom.hex\""; SRC="$RTL/bs_gumbel.sv $RTL/bs_refine.sv"
one() { # top, chparam
  X="synth_xilinx -family xcup -top $1 -flatten"
  timeout 3000 yosys -q -p "read_verilog -sv $SRC; $2 $X -run :coarse; techmap -map +/cmp2lut.v -map +/cmp2lcu.v -D LUT_WIDTH=6; alumacc; opt; memory -nomap; opt_clean; $X -run map_memory:; tee -q -o $1_stat.txt stat" >$1_synth.log 2>&1
  timeout 3000 yosys -p "read_verilog -sv $SRC; $2 synth -flatten -noshare -top $1 -run begin:fine; opt -full; memory_map; opt; techmap; opt; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep "Longest" > $1_depth.txt
  # depth: generic LUT6 netlist (multipliers built from LUTs, as Runs 19-35; in the Xilinx netlist they are DSP48E2)
  echo "$TAG $1: $(cat $1_depth.txt) | $(grep -E 'LUT[1-6]? |FDRE|FDCE|FDPE|FDSE|SRL|RAMB|RAM32|RAM64|DSP|CARRY|Number of cells' $1_stat.txt | tr -s ' ' | tr '\n' ';')"
}
if [ "${3:-}" = ops ]; then
  { one bs_fp_mul ""; one bs_fp_i2f ""; one bs_fp_add "";
    # M2 + M3 alone: the 24 x 24 product replaced by a free 48-b input (it is a DSP48E2 cascade in the Xilinx netlist)
    sed 's/p1 <= {1.b1, a\[22:0\]} \* {1.b1, b\[22:0\]};/p1 <= {a[23:0], b[23:0]};/' $RTL/bs_refine.sv > nomul.sv
    SRC="$RTL/bs_gumbel.sv $H/$TAG/nomul.sv"; one bs_fp_mul "" | sed 's/bs_fp_mul:/bs_fp_mul(no-product):/'; } | tee -a $H/synth_summary.txt
else
  one bs_refine "chparam -set ROM_FILE $ROM bs_refine;" | tee -a $H/synth_summary.txt
fi
