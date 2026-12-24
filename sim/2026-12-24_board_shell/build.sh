#!/usr/bin/env bash
# Build the board-layer benches with Verilator 5.  usage: build.sh shell|kv260|dcheck|bypass -> obj_<name>/<binary>
# bypass = shell with the bus guards replaced by wires, only to measure what the guards cost
set -eu
D=$(cd "$(dirname "$0")" && pwd); R=$D/../..; T=${1:-shell}
V=$(command -v verilator || command -v verilator-cli) || { echo "Verilator 5 not found: python3 -m pip install verilator-cli==5.54.0"; exit 2; }
OPT="--cc --exe --build --quiet -j ${JOBS:-2} -O3 --x-assign fast --x-initial fast --timescale 1ns/1ps -Wno-fatal -Wno-SYNCASYNCNET"
if [ "$T" = dcheck ]; then
  "$V" $OPT --top-module dcheck_top -Mdir "$D/obj_dcheck" -CFLAGS -O2 -o dcheck "$D/sv/bench_dcheck.sv" "$R/rtl/board/bs_dcheck.sv" "$D/cpp/dcheck.cpp"
else
  B=$T; G=$R/rtl/board/bs_guard.sv; [ "$T" = bypass ] && { B=shell; G=$D/sv/guard_bypass.sv; }
  "$V" $OPT --top-module bench_top -Mdir "$D/obj_$T" -CFLAGS "-O2 -I$R/sw" -o bench \
    "$D/sv/bench_$B.sv" "$R"/rtl/board/bs_kv260.v "$G" $(ls "$R"/rtl/board/*.sv | grep -v bs_guard) $(ls "$R"/rtl/*.sv | grep -v 'bs_soc\|bs_pcpi') "$D/cpp/bench.cpp"
fi
