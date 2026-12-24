#!/usr/bin/env bash
# Run 37: per-module Yosys breakdown of bs_vu_norm (hierarchy kept). usage: bash hier.sh  -> hier_stat.txt
set -u; H=$(cd "$(dirname "$0")" && pwd); RTL=$(cd $H/../../../rtl && pwd); cd $H
timeout 3000 yosys -q -p "read_verilog -sv $RTL/bs_gumbel.sv $RTL/bs_refine.sv $RTL/bs_vu_norm.sv; synth_xilinx -family xcup -top bs_vu_norm; tee -q -o hier_stat.txt stat" > hier.log 2>&1
grep -E "^=== |LUT[1-6] |MUXF|RAM32|FDRE|DSP48" hier_stat.txt
