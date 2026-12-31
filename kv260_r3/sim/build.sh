#!/usr/bin/env bash
# build.sh r2 <K> <R2 rtl dir> <obj dir>   board version, with state probes when K=1
# build.sh r3 <K> <obj dir>                fast version (PROBE=1: internal signals for TRACE=; RTL=<dir>: another RTL copy)
set -euo pipefail; cd "$(dirname "$0")"; W=$1 K=$2
V=$(command -v verilator || command -v verilator-cli)
if [ "$W" = r2 ]; then F=$(ls "$3"/*.sv); O=$4; X="-CFLAGS -DR2_PROBE --public-flat-rw"; [ "$K" = 1 ] || X=""; else F=$(ls "${RTL:-../rtl}"/*.sv); O=$3; X="-CFLAGS -DR3"; [ -z "${PROBE:-}" ] || X="$X -CFLAGS -DR3_PROBE --public-flat-rw"; fi
"$V" --cc -O3 --x-assign fast --x-initial fast -Wno-fatal --top-module bs_core -GK="$K" --Mdir "$O" -CFLAGS "-std=c++17 -O2 -DLANES=$K" $X $F --exe "$PWD/bench.cpp" -o bench >"$O.log" 2>&1 || { tail -30 "$O.log"; exit 1; }
make -s -C "$O" -f Vbs_core.mk -j2 bench >>"$O.log" 2>&1 || { grep -m20 -i "error" "$O.log"; exit 1; }
