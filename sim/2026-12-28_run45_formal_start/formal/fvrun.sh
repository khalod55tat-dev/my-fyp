#!/usr/bin/env bash
# fvrun.sh <file.sby> : run one SymbiYosys job (no tasks); on FAIL convert the ABC witness and replay it with yosys 'sim'
# to name the failing assertion(s) (ns_<output>) and write engine_0/trace.vcd. Prints: RESULT <job> <PASS|FAIL|BOUNDED|ERROR> <secs> <info>
# (adapted from sim/2026-12-15_run25_formal_aqed/formal/fvrun.sh)
set -u
SBY=$1; J=$(basename $SBY .sby)
t0=$(date +%s); timeout ${TMO:-960} sby -f $SBY > /dev/null 2>&1; t1=$(date +%s); pkill -f "$J/model" 2>/dev/null
st=$(grep -oE "DONE \((PASS|FAIL|ERROR|TIMEOUT|UNKNOWN)" $J/logfile.txt 2>/dev/null | tail -1 | sed 's/DONE (//')
fa=""
if [ "$st" = "FAIL" ] && [ -f $J/engine_0/trace.aiw ]; then
  yosys-witness aiw2yw $J/engine_0/trace.aiw $J/model/design_aiger.ywa $J/engine_0/trace.yw >/dev/null 2>&1
  top=$(grep -oE "prep -top [a-z_0-9]+" $J/model/design.ys | awk '{print $3}')
  yosys -q -p "read_rtlil $J/model/design_prep.il; sim -r $J/engine_0/trace.yw -scope $top -vcd $J/engine_0/trace.vcd" > $J/sim_replay.log 2>&1
  grep -oE "ns_[a-z_0-9]+" $J/sim_replay.log | sort -u > $J/failed_asserts.txt
  steps=$(yosys-witness aiw2yw $J/engine_0/trace.aiw $J/model/design_aiger.ywa /dev/null 2>&1 | grep -oE "[0-9]+ time steps" | awk '{print $1}')
  fa="steps=$steps $(tr '\n' ' ' < $J/failed_asserts.txt)"
fi
if [ "$st" != "PASS" ] && [ "$st" != "FAIL" ]; then
  k=$(grep -oE "^ *[0-9]+ \+ :" $J/engine_0/logfile.txt 2>/dev/null | tail -1 | grep -oE "[0-9]+"); st="BOUNDED"; fa="frames=${k:-0}"
fi
echo "RESULT $J ${st:-ERROR} $((t1-t0)) $fa"
