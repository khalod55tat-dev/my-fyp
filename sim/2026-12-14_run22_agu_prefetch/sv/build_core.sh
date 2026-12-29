#!/usr/bin/env bash
# build tb_core (bs_core = bs_ctrl + bs_frontend + bs_planner + bs_engine): bash build_core.sh <out> [iverilog -P options]
cd "$(dirname "$0")"; R=../../../rtl; R12=../../2026-12-08_run12_verif_kit/sv
iverilog -g2012 -I $R12 $2 -o $1 $R/bs_frontend.sv $R/bs_planner.sv $R/bs_dispatch.sv $R/bs_agu.sv $R/bs_router.sv \
  $R/bs_stream_merge.sv $R/bs_replay.sv $R/bs_lanes.sv $R/bs_reduce.sv $R/bs_engine.sv $R/bs_ctrl.sv $R/bs_gumbel.sv $R/bs_topk.sv $R/bs_refine.sv $R/bs_ywr.sv $R/bs_core.sv tb_core.sv 2>&1 | grep -v "sorry: constant selects"
