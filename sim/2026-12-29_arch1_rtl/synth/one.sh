#!/usr/bin/env bash
# one.sh <top> <tag> [chparam settings]: LUT / FF / RAM / DSP / depth of one rtl/sf block, same Yosys 0.33 recipe as Run 36 [est, not Vivado]
# The select-and-add cell bsf_muxadd is mapped by hand (muxadd_xcup.v, one LUT5 per bit). NODEPTH=1: no depth run.
# bsf_add2 (two 24-b adds meant for one DSP48E2 in TWO24 mode) is a black box here and counted as ADD2.
set -u; H=$(cd "$(dirname "$0")" && pwd); R=$H/../../../rtl; T=$1; G=$2; C=${3:-}; O=$(mktemp -d)
sed '/^\/\/ old + digit/,$d' $R/sf/bsf_lanes.sv > $O/lanes.sv; echo '(* blackbox *) module bsf_add2 (input logic [47:0] a, b, input logic [1:0] ci, output logic [47:0] s); endmodule' >> $O/lanes.sv
S="$R/sf/bsf_frontend.sv $R/sf/bsf_planner.sv $R/sf/bsf_fixplan.sv $O/lanes.sv $R/sf/bsf_engine.sv $R/sf/bsf_tilesel.sv $R/sf/bsf_head.sv $R/bs_replay.sv $R/bs_dispatch.sv $R/bs_agu.sv $R/bs_router.sv $R/bs_stream_merge.sv $R/bs_reduce.sv $R/bs_lanes.sv $R/bs_frontend.sv $R/bs_planner.sv"
P=$(echo "$C" | sed "s/-set/-chparam/g"); X="synth_xilinx -family xcup -top $T -flatten"
yosys -q -p "read_verilog -sv $S $H/muxadd_xcup.v; hierarchy -top $T $P; $X -run :coarse; techmap -map +/cmp2lut.v -map +/cmp2lcu.v -D LUT_WIDTH=6; alumacc; opt; memory -nomap; opt_clean; $X -run map_memory:; tee -q -o $O/stat stat" > $O/log 2>&1 || tail -3 $O/log
D=-; [ -n "${NODEPTH:-}" ] || D=$(BEHF=$O/b.sv; sed -n '/^module bsf_muxadd/,/^endmodule/p' $R/sf/bsf_lanes.sv > $BEHF; yosys -p "read_verilog -sv $S $BEHF; hierarchy -top $T $P; synth -flatten -noshare -top $T -run begin:fine; opt -full; memory_map; opt; techmap; opt; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep -o 'length=[0-9]*' | tail -1)
awk -v t="$G" -v d="$D" '/^   .* [0-9]+$/{a=$1;n=$2; if(a~/^LUT[1-6]$/)l+=n; if(a~/^FD/)f+=n; if(a~/^RAM32|^RAM64/)r+=n; if(a~/^RAMB18/)b+=n; if(a~/^RAMB36/)b+=2*n; if(a~/^DSP/)p+=n; if(a~/bsf_add2/)q+=n} END{printf "%-34s LUT %6d  FF %6d  LUTRAM cells %5d  BRAM18 %4d  DSP %3d  ADD2 %4d  depth %s\n",t,l,f,r,b,p,q,d}' $O/stat
rm -rf $O
