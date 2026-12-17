#!/usr/bin/env bash
# build.sh <lane|chain> <out.vvp> [-P...]: Icarus builds of the Run-28 testbenches
#   lane : tb_gnu_lane  + rtl/bs_gumbel.sv               (one noise lane + key schedule, per-row fields)
#   chain: tb_gumbel_rtl + rtl/bs_gumbel.sv + rtl/bs_topk.sv (reduce stream -> noise unit -> tracker)
set -e; what=$1; out=$2; shift 2; H=$(cd "$(dirname "$0")" && pwd); R=$(cd "$H/../../.." && pwd)
ROM="\"$R/rtl/bs_gumbel_rom.hex\""
if [ "$what" = lane ]; then
  iverilog -g2012 -s tb_gnu_lane -Ptb_gnu_lane.ROMF=$ROM -o "$out" "$@" "$H/tb_gnu_lane.sv" "$R/rtl/bs_gumbel.sv" 2>&1 | grep -v "sorry: constant selects" || true
else
  iverilog -g2012 -s tb_gumbel_rtl -Ptb_gumbel_rtl.ROMF=$ROM -o "$out" "$@" "$H/tb_gumbel_rtl.sv" "$R/rtl/bs_gumbel.sv" "$R/rtl/bs_topk.sv" 2>&1 | grep -v "sorry: constant selects" || true
fi
