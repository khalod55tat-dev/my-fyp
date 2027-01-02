#!/usr/bin/env bash
# build.sh <name> [-GK=4 -GFR=12 -GFS=1 ...]: Verilator binary obj_<name>/tb
set -eu; cd "$(dirname "$0")"; R=../../../rtl; N=$1; shift
F="$R/sf/bsf_frontend.sv $R/sf/bsf_planner.sv $R/sf/bsf_fixplan.sv $R/sf/bsf_lanes.sv $R/sf/bsf_engine.sv $R/sf/bsf_tilesel.sv $R/sf/bsf_head.sv $R/bs_replay.sv $R/bs_dispatch.sv $R/bs_agu.sv $R/bs_router.sv $R/bs_stream_merge.sv $R/bs_reduce.sv tb_head48.sv"
V=$(command -v verilator || command -v verilator-cli); "$V" --binary --timing --quiet -j 2 -O3 --x-assign fast --x-initial fast -Wno-fatal -Wno-WIDTHTRUNC -Wno-WIDTHEXPAND --top-module tb_head48 "$@" -Mdir "obj_$N" -o tb $F
