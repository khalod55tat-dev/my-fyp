#!/usr/bin/env bash
# build the Run-26 tb_engine: bash build.sh <out> [iverilog -P options, e.g. "-Ptb_engine.ORDP=1"]
cd "$(dirname "$0")"; R=../../../rtl; R12=../../2026-12-08_run12_verif_kit/sv
iverilog -g2012 -I $R12 $2 -o $1 $R/bs_dispatch.sv $R/bs_agu.sv $R/bs_router.sv $R/bs_stream_merge.sv $R/bs_replay.sv \
  $R/bs_lanes.sv $R/bs_reduce.sv $R/bs_engine.sv tb_engine.sv 2>&1 | grep -v "sorry: constant selects"
