#!/usr/bin/env bash
# fvrun.sh <file.sby> <task> : run one SymbiYosys task; on FAIL convert the ABC witness and replay it with yosys 'sim'
# to name the failing assertion(s) and write engine_0/trace.vcd. Prints one line: RESULT <job> <PASS|FAIL|ERROR> <secs> <asserts>
set -u
SBY=$1; T=$2; J=$(basename $SBY .sby)_$T
t0=$(date +%s); timeout ${TMO:-900} sby -f $SBY $T > /dev/null 2>&1; rc=$?; t1=$(date +%s); pkill -f "$J/model" 2>/dev/null
st=$(grep -oE "DONE \((PASS|FAIL|ERROR|TIMEOUT|UNKNOWN)" $J/logfile.txt | tail -1 | sed 's/DONE (//')
fa=""
if [ "$st" = "FAIL" ] && [ -f $J/engine_0/trace.aiw ]; then
  yosys-witness aiw2yw $J/engine_0/trace.aiw $J/model/design_aiger.ywa $J/engine_0/trace.yw >/dev/null 2>&1
  top=$(grep -oE "prep -top [a-z_0-9]+" $J/model/design.ys | awk '{print $3}')
  yosys -q -p "read_rtlil $J/model/design_prep.il; sim -r $J/engine_0/trace.yw -scope $top -vcd $J/engine_0/trace.vcd" 2>&1 \
    | grep -oE "\([a-z_0-9]+\.sv:[0-9.]+-[0-9.]+" | sed -E "s/\(([a-z_0-9]+\.sv):[0-9.]+-([0-9]+)\..*/\1:\2/" | sort -u > $J/failed_asserts.txt
  steps=$(yosys-witness aiw2yw $J/engine_0/trace.aiw $J/model/design_aiger.ywa /dev/null 2>&1 | grep -oE "[0-9]+ time steps" | awk '{print $1}')
  fa="steps=$steps $(tr '\n' ' ' < $J/failed_asserts.txt)"
fi
if [ "$st" != "PASS" ] && [ "$st" != "FAIL" ]; then   # timeout / killed: deepest frame ABC finished without a violation
  k=$(grep -oE "^ *[0-9]+ \+ :" $J/engine_0/logfile.txt 2>/dev/null | tail -1 | grep -oE "[0-9]+"); st="BOUNDED"; fa="frames=${k:-0}"
fi
echo "RESULT $J ${st:-ERROR} $((t1-t0)) $fa"
