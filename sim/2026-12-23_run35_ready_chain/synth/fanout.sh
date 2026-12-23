#!/usr/bin/env bash
# fanout.sh <rtl dir> <tag> : generic flattened Yosys synth of bs_gumbel (memories kept as $mem, i.e. not expanded to
# flip-flops), JSON netlist, then fanout.py counts the clock-enable loads per net -> <tag>/enable_fanout.json [est].
set -e; R=$(cd "$1" && pwd); H=$(cd "$(dirname "$0")" && pwd); O=$H/$2; mkdir -p $O; cd $O
yosys -q -p "read_verilog -sv $R/bs_gumbel.sv; synth -top bs_gumbel -flatten -run begin:fine; opt -full; techmap; opt -fast; write_json gumbel.json" >/dev/null 2>&1
python3 $H/fanout.py gumbel.json > enable_fanout.json; rm -f gumbel.json; cat enable_fanout.json
