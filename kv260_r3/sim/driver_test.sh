#!/usr/bin/env bash
# driver_test.sh <obj dir of build.sh r3 K> <K> <case dir> cases...
set -euo pipefail; H=$(cd "$(dirname "$0")" && pwd); O=$1 K=$2; shift 2; VR=$(grep -m1 "^VERILATOR_ROOT" "$O/Vbs_core.mk" | sed 's/.*= *//')
gcc -O2 -DSIM -c "$H/../host/bs_r3.c" -o "$O/host.o"
g++ -std=c++17 -O2 -DR3 -DLANES=$K -I"$O" -I"$VR/include" -I"$VR/include/vltstd" -I"$H" "$H/driver_test.cpp" "$O/host.o" "$O/Vbs_core__ALL.a" "$O/verilated.o" "$O/verilated_threads.o" -o "$O/driver_test" -lpthread
"$O/driver_test" "$@"
