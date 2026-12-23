#!/usr/bin/env bash
# synth.sh <rtl dir> <tag> : Yosys 0.33 estimates [est, not Vivado] for the Run-35 ready-chain changes.
#   1) bs_reduce, bs_gumbel alone: synth_xilinx -family xcup (LUT / FF / LUTRAM / SRL), abc -lut 6 + ltp -noff depth
#   2) generic flattened synth of bs_gumbel: count of flip-flops with a clock enable ($_DFFE_*) = load of the stall net
#   3) chain_top (reduce -> gumbel -> topk): ltp -noff (longest combinational path in LUT6 levels across the blocks)
set -e; R=$(cd "$1" && pwd); TAG=$2; H=$(cd "$(dirname "$0")" && pwd); O=$H/$TAG; mkdir -p $O; cd $O
cp $R/bs_gumbel_rom.hex . 2>/dev/null || true
for m in bs_reduce bs_gumbel; do
  yosys -q -p "read_verilog -sv $R/$m.sv; synth_xilinx -family xcup -top $m -flatten; tee -o ${m}_stat.txt stat" > /dev/null 2>&1 || echo "$m xilinx failed"
  yosys -q -p "read_verilog -sv $R/$m.sv; synth -top $m -flatten; abc -lut 6; opt_clean; tee -o ${m}_depth.txt ltp -noff" > /dev/null 2>&1 || echo "$m depth failed"
done
yosys -q -p "read_verilog -sv $R/bs_gumbel.sv; synth -top bs_gumbel -flatten; tee -o bs_gumbel_generic.txt stat" > /dev/null 2>&1
yosys -q -p "read_verilog -sv $R/bs_reduce.sv $R/bs_gumbel.sv $R/bs_topk.sv $H/chain_top.sv; synth -top chain_top -flatten; abc -lut 6; opt_clean; tee -o chain_depth.txt ltp -noff" > /dev/null 2>&1 || echo "chain depth failed"
echo "synth $TAG done"
