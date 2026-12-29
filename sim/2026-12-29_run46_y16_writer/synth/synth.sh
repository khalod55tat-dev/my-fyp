#!/usr/bin/env bash
# Run 46: Yosys 0.33 estimate (NOT Vivado) of the fp16 Y writer (bs_ywr + bs_fp_mul / bs_fp_i2f / bs_fp_f2h from rtl/) and
# of bs_ctrl before (commit b948d57, Run 45) / after (Run 46). Recipe as Runs 41-43: synth_xilinx -family xcup -flatten
# (counts) + synth / abc -lut 6 / ltp -noff (LUT levels; the DSP products are inside the LUT-only recipe, so the
# multiplier depth is pessimistic there).
# usage: cd sim/2026-12-29_run46_y16_writer/synth && bash synth.sh   (-> synth_summary.txt)
set -u; ROOT=$(cd ../../.. && pwd); P=/tmp/run46_rtl45; mkdir -p $P
git -C $ROOT show b948d57:rtl/bs_ctrl.sv > $P/bs_ctrl.sv
one() {   # name top files...
  n=$1; t=$2; shift 2
  timeout 2400 yosys -q -p "read_verilog -sv $*; synth_xilinx -family xcup -top $t -flatten; tee -q -o ${n}_stat.txt stat" >/dev/null 2>&1
  timeout 2400 yosys -p "read_verilog -sv $*; synth -flatten -top $t -run begin:fine; opt -full; techmap; opt; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep "Longest" > ${n}_depth.txt
  L=$(grep -E '^ +LUT[1-6] ' ${n}_stat.txt | awk '{s+=$2} END {print s}'); F=$(grep -E '^ +FD[A-Z]+ ' ${n}_stat.txt | awk '{s+=$2} END {print s}')
  D=$(grep -E '^ +DSP48E2 ' ${n}_stat.txt | awk '{print $2}'); BR=$(grep -E '^ +RAMB(18|36)E2 ' ${n}_stat.txt | awk '{printf "%s %s ", $1, $2}')
  LR=$(grep -E '^ +RAM(32|64)M' ${n}_stat.txt | awk '{printf "%s %s ", $1, $2}')
  echo "$n: LUT $L FF $F DSP ${D:-0} $BR$LR| $(cat ${n}_depth.txt)"
}
: > synth_summary.txt
one bs_ywr bs_ywr $ROOT/rtl/bs_refine.sv $ROOT/rtl/bs_ywr.sv | tee -a synth_summary.txt
one bs_fp_f2h bs_fp_f2h $ROOT/rtl/bs_ywr.sv | tee -a synth_summary.txt
one bs_ctrl_run45 bs_ctrl $P/bs_ctrl.sv | tee -a synth_summary.txt
one bs_ctrl_run46 bs_ctrl $ROOT/rtl/bs_ctrl.sv | tee -a synth_summary.txt
