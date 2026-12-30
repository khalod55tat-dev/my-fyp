#!/usr/bin/env bash
# Verilator lint of the board top (bs_kv260), the RISC-V system (bs_soc) and the shared-fetch engine (rtl/sf, bsf_engine and the LM head bsf_head). Any warning is an error.
# Switched off: style warnings only (unused signals / parameters, hidden names, blocking = in helper code).
# PicoRV32 is third-party code and is not linted.   usage (repo root): bash scripts/lint.sh
set -u
cd "$(dirname "$0")/.."
V=$(command -v verilator || command -v verilator-cli) || { echo "Verilator 5 not found: python3 -m pip install verilator==5.54.0"; exit 2; }
OPT="--lint-only -Wall -Wno-UNUSEDSIGNAL -Wno-UNUSEDPARAM -Wno-PINCONNECTEMPTY -Wno-DECLFILENAME -Wno-VARHIDDEN -Wno-GENUNNAMED -Wno-BLKSEQ -Wno-fatal"
CORE=$(ls rtl/bs_*.sv | grep -v 'bs_soc\|bs_pcpi'); bad=0
for t in bs_kv260 bs_soc; do
  if [ $t = bs_kv260 ]; then F="rtl/board/bs_kv260.v $(ls rtl/board/*.sv) $CORE"; X=""; else F="$CORE rtl/bs_pcpi.sv rtl/bs_soc.sv rtl/third_party/picorv32.v"; X="-Wno-SYNCASYNCNET"; fi
  o=$("$V" $OPT $X --top-module $t $F 2>&1); n=$(echo "$o" | grep '^%\(Warning\|Error\)' | grep -vc 'third_party/')
  echo "lint $t: $n warnings"; [ "$n" = 0 ] || { echo "$o" | grep '^%' | grep -v third_party | head -20; bad=1; }
done
for t in bsf_engine bsf_head; do
  o=$("$V" $OPT -Wno-SYNCASYNCNET --top-module $t rtl/sf/*.sv $CORE 2>&1); n=$(echo "$o" | grep -c '^%\(Warning\|Error\)')
  echo "lint $t: $n warnings"; [ "$n" = 0 ] || { echo "$o" | grep '^%' | head -20; bad=1; }
done
exit $bad
