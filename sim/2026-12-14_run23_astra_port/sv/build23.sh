#!/usr/bin/env bash
# build tb_core23 (bs_core = bs_ctrl + bs_frontend + bs_planner + bs_engine):
#   bash build23.sh <out> [iverilog options, e.g. -DA23 or -Ptb_core23.FAULT_CTL=1] [rtl dir (default ../../../rtl)]
# The Astra-port RTL needs "-DA23 -DA23R" (ports sb_ready, rresp); the Run-22 RTL (failing-test-first step) builds without it.
# Run 33: add -DA33 (parameter SPY passed to bs_core; scratchpad bounds) for the Run-33 RTL.
cd "$(dirname "$0")"; R=${3:-../../../rtl}; R12=../../2026-12-08_run12_verif_kit/sv
iverilog -g2012 -I $R12 $2 -o $1 $R/bs_frontend.sv $R/bs_planner.sv $R/bs_dispatch.sv $R/bs_agu.sv $R/bs_router.sv \
  $R/bs_stream_merge.sv $R/bs_replay.sv $R/bs_lanes.sv $R/bs_reduce.sv $R/bs_engine.sv $R/bs_ctrl.sv $R/bs_gumbel.sv $R/bs_topk.sv $R/bs_refine.sv $R/bs_ywr.sv $R/bs_core.sv tb_core23.sv 2>&1 \
  | grep -v "sorry: constant selects"; exit ${PIPESTATUS[0]}
