#!/usr/bin/env bash
# replay.sh <job dir> : re-simulate an ABC counterexample and list the failing assertions (file:last line of the assert)
J=$1; top=$(grep -oE "prep -top [a-z_0-9]+" $J/model/design.ys | awk '{print $3}')
yosys-witness aiw2yw $J/engine_0/trace.aiw $J/model/design_aiger.ywa $J/engine_0/trace.yw >/dev/null 2>&1
yosys -q -p "read_rtlil $J/model/design_prep.il; sim -r $J/engine_0/trace.yw -scope $top -vcd $J/engine_0/trace.vcd" 2>&1 \
  | grep -oE "\([a-z_0-9]+\.sv:[0-9.]+-[0-9.]+" | sed -E 's/\(([a-z_0-9]+\.sv):[0-9.]+-([0-9]+)\..*/\1:\2/' | sort -u | tee $J/failed_asserts.txt
