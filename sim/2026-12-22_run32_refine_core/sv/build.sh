#!/usr/bin/env bash
# build.sh <out.vvp> [-P... / -D...]: Icarus build of tb_head2 (rtl/bs_core.sv with the Run-32 two-pass LM head:
# bs_ctrl + bs_frontend + bs_planner + bs_engine + bs_gumbel + bs_topk + bs_refine) on the Run-12 AXI BFM.
set -e; out=$1; shift; H=$(cd "$(dirname "$0")" && pwd); R=$(cd "$H/../../.." && pwd)
R12=$R/sim/2026-12-08_run12_verif_kit/sv
iverilog -g2012 -s tb_head2 -I $R12 -Ptb_head2.ROMF="\"$R/rtl/bs_gumbel_rom.hex\"" -o "$out" "$@" \
  $R/rtl/bs_frontend.sv $R/rtl/bs_planner.sv $R/rtl/bs_dispatch.sv $R/rtl/bs_agu.sv $R/rtl/bs_router.sv \
  $R/rtl/bs_stream_merge.sv $R/rtl/bs_replay.sv $R/rtl/bs_lanes.sv $R/rtl/bs_reduce.sv $R/rtl/bs_engine.sv \
  $R/rtl/bs_ctrl.sv $R/rtl/bs_gumbel.sv $R/rtl/bs_topk.sv $R/rtl/bs_refine.sv $R/rtl/bs_ywr.sv $R/rtl/bs_core.sv "$H/tb_head2.sv" 2>&1 | grep -v "sorry: constant selects" || true
