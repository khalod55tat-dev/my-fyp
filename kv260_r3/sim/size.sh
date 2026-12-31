#!/usr/bin/env bash
# size.sh <rtl dir> <K>: Yosys estimate of bs_core (not Vivado). The lane adder is counted by hand:
# Check on R2: Yosys says 63,043 LUT / 20,877 FF / 43 BRAM18, Vivado 37,738 / 20,747 / 43, so its LUT count is 1.7x too high.
# 24 LUT + 24 FF if the tool folds the digit choice into the carry LUTs, 48 LUT if it does not.
set -u; O=$(mktemp -d); cp "$1"/*.sv "$O"; sed -i "s/module bs_core #(parameter integer K=1/module bs_core #(parameter integer K=$2/" "$O/bs_core.sv"
cd "$O"; sed -i '/^\/\/ One lane: old/,$d' bs_slice.sv
echo '(* blackbox *) module bs_addsel(input logic clk, input logic [23:0] old, input logic signed [16:0] m1, m3, input logic [1:0] code, output logic [23:0] sum); endmodule' >>bs_slice.sv
X="synth_xilinx -family xcup -top bs_core"
yosys -q -p "read_verilog -sv $(echo *.sv); $X -run :coarse; techmap -map +/cmp2lut.v -map +/cmp2lcu.v -D LUT_WIDTH=6; alumacc; opt; memory -nomap; opt_clean; $X -run map_memory:; tee -q -o stat stat" >log 2>&1 || { tail -5 log; exit 1; }
awk '/=== design hierarchy/{p=1} p&&/^ +[A-Za-z].* [0-9]+$/{a=$1;n=$2; if(a~/^LUT[1-6]$/)l+=n; if(a~/^FD/)f+=n; if(a~/^RAM32M$|^RAM64M$/)r+=4*n; if(a~/^RAM32M16$|^RAM64M8$/)r+=8*n; if(a~/^RAM(32|64)X1D/)r+=2*n; if(a~/^RAMB18/)b+=n; if(a~/^RAMB36/)b+=2*n; if(a~/^DSP/)d+=n; if(a~/bs_addsel/)q+=n}
END{printf "LUT %d to %d (logic %d, LUT RAM %d, %d lane adders)  FF %d  BRAM18 %d  DSP %d\n",l+r+24*q,l+r+48*q,l,r,q,f+24*q,b,d}' stat; rm -rf "$O"
