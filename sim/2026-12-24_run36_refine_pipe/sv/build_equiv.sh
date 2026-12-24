#!/usr/bin/env bash
# build_equiv.sh <out.vvp> [<modules.svh>]: Icarus build of tb_fp_equiv. The pipelined operators are taken from
# rtl/bs_refine.sv (default) or from the given file (development copy).
set -e; out=$1; H=$(cd "$(dirname "$0")" && pwd); R=$(cd "$H/../../.." && pwd); src=${2:-$R/rtl/bs_refine.sv}
iverilog -g2012 -s tb_fp_equiv -I $H -o "$out" "$src" "$H/tb_fp_equiv.sv" 2>&1 | grep -v "sorry: constant selects" || true
