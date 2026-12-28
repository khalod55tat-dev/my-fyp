#!/usr/bin/env bash
# Build the board-layer benches with Verilator 5.  usage: build.sh shell|kv260|dcheck|bypass -> obj_<name>/<binary>
# bypass = shell with the bus guards replaced by wires, only to measure what the guards cost
# Run 43: shell_f<N>_<block> = shell with planted RTL fault N of rtl/<block>.sv switched on in a copy of rtl/ (bs_shell does
# not pass FAULT parameters down), e.g. shell_f17_bs_lanes (drain always 256 addresses), shell_f16_bs_router (hs ignored)
# Run 44: RTLDIR=<dir> build.sh shell_v<name> builds obj_shell_v<name> from the core RTL in <dir> (board RTL from rtl/board)
set -eu
D=$(cd "$(dirname "$0")" && pwd); R=$D/../..; T=${1:-shell}
V=$(command -v verilator || command -v verilator-cli) || { echo "Verilator 5 not found: python3 -m pip install verilator==5.54.0"; exit 2; }
OPT="--cc --exe --build --quiet -j ${JOBS:-2} -O3 --x-assign fast --x-initial fast --timescale 1ns/1ps -Wno-fatal -Wno-SYNCASYNCNET"
if [ "$T" = dcheck ]; then
  "$V" $OPT --top-module dcheck_top -Mdir "$D/obj_dcheck" -CFLAGS -O2 -o dcheck "$D/sv/bench_dcheck.sv" "$R/rtl/board/bs_dcheck.sv" "$D/cpp/dcheck.cpp"
else
  B=$T; G=$R/rtl/board/bs_guard.sv; RT=${RTLDIR:-$R/rtl}; [ "$T" = bypass ] && { B=shell; G=$D/sv/guard_bypass.sv; }
  case "$T" in shell_v*) B=shell;; esac                       # Run 44: shell_v<name> = shell built from RTLDIR (a copy of rtl/)
  case "$T" in shell_f*)                                     # Run 43: planted fault in a private copy of rtl/
    N=${T#shell_f}; BLK=${N#*_}; N=${N%%_*}; B=shell; RT=$D/obj_$T/rtl; mkdir -p "$RT"; cp "$R"/rtl/*.sv "$RT"/
    grep -q "(FAULT == $N)" "$RT/$BLK.sv" || { echo "no (FAULT == $N) in $BLK.sv"; exit 2; }
    sed -i "s/(FAULT == $N)/(1'b1)/g" "$RT/$BLK.sv";;
  esac
  "$V" $OPT --top-module bench_top -Mdir "$D/obj_$T" -CFLAGS "-O2 -I$R/sw" -o bench \
    "$D/sv/bench_$B.sv" "$R"/rtl/board/bs_kv260.v "$G" $(ls "$R"/rtl/board/*.sv | grep -v bs_guard) $(ls "$RT"/*.sv | grep -v 'bs_soc\|bs_pcpi') "$D/cpp/bench.cpp"
fi
