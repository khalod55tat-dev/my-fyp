#!/usr/bin/env bash
# build.sh <out.vvp> [-P...]: Icarus build of tb_topk_rtl + rtl/bs_topk.sv
set -e; out=$1; shift; H=$(cd "$(dirname "$0")" && pwd)
iverilog -g2012 -o "$out" "$@" "$H/tb_topk_rtl.sv" "$H/../../../rtl/bs_topk.sv" 2>&1 | grep -v "sorry: constant selects" || true
