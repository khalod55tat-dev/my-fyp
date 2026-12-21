#!/usr/bin/env bash
# build.sh <out.vvp> [-P... / -D...]: Icarus build of tb_refine (rtl/bs_refine.sv, block 11, + bs_gnu_ks / bs_gnu_lane
# from rtl/bs_gumbel.sv) on the Run-12 AXI BFM.
set -e; out=$1; shift; H=$(cd "$(dirname "$0")" && pwd); R=$(cd "$H/../../.." && pwd)
R12=$R/sim/2026-12-08_run12_verif_kit/sv
iverilog -g2012 -s tb_refine -I $R12 -Ptb_refine.ROMF="\"$R/rtl/bs_gumbel_rom.hex\"" -o "$out" "$@" \
  $R/rtl/bs_gumbel.sv $R/rtl/bs_refine.sv "$H/tb_refine.sv" 2>&1 | grep -v "sorry: constant selects" || true
