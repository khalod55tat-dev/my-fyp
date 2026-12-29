#!/usr/bin/env bash
# build tb_soc_refine: bash build.sh <out> [iverilog options, e.g. "-Ptb_soc_refine.FAULT_CSR=5 -Ptb_soc_refine.MAXW=16777216"] [rtl dir]
cd "$(dirname "$0")"; R=${3:-../../../rtl}; R12=../../2026-12-08_run12_verif_kit/sv
iverilog -g2012 -s tb_soc_refine -I $R12 $2 -o $1 $R/third_party/picorv32.v $R/bs_pcpi.sv $R/bs_frontend.sv $R/bs_planner.sv \
  $R/bs_dispatch.sv $R/bs_agu.sv $R/bs_router.sv $R/bs_stream_merge.sv $R/bs_replay.sv $R/bs_lanes.sv $R/bs_reduce.sv \
  $R/bs_engine.sv $R/bs_ctrl.sv $R/bs_gumbel.sv $R/bs_topk.sv $R/bs_refine.sv $R/bs_ywr.sv $R/bs_core.sv $R/bs_soc.sv tb_soc_refine.sv 2>&1 | grep -v "sorry: constant selects"; exit ${PIPESTATUS[0]}
