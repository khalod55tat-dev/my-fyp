#!/usr/bin/env bash
# build.sh <name> [-GK=4 -GLDSP=1 -GFL=2 ...]: Verilator binary obj_<name>/tb   (SIM=iverilog: Icarus, <name>.vvp, options as -Ptb_sf.K=4)
set -eu; cd "$(dirname "$0")"; R=../../../rtl; N=$1; shift
F="$R/sf/bsf_frontend.sv $R/sf/bsf_planner.sv $R/sf/bsf_fixplan.sv $R/sf/bsf_lanes.sv $R/sf/bsf_engine.sv $R/bs_replay.sv $R/bs_dispatch.sv $R/bs_agu.sv $R/bs_router.sv $R/bs_stream_merge.sv $R/bs_reduce.sv tb_sf.sv"
if [ "${SIM:-}" = iverilog ]; then iverilog -g2012 -s tb_sf "$@" -o "$N.vvp" $F 2>&1 | { grep -v "sorry: constant selects" || true; }; exit; fi
V=$(command -v verilator || command -v verilator-cli); "$V" --binary --timing --quiet -j 2 -O3 --x-assign fast --x-initial fast -Wno-fatal -Wno-WIDTHTRUNC -Wno-WIDTHEXPAND --top-module tb_sf "$@" -Mdir "obj_$N" -o tb $F
