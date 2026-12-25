#!/usr/bin/env bash
# Run 38 E1: placement sweep on the RTL (bs_core behind the board shell, Verilator 5, nominal DDR model).
# Host side = LINK_BPC / LINK_LAT on every weight read; memory side = LINK_BPC 0 (the link only carries x, y, descriptor:
# added analytically in analyse.py). Every job is still checked bit-exact against the golden result words.
# usage (repo root): bash sim/2026-12-25_run38_nm_placement/rtl_sweep.sh [quick]   -> rtl_sweep.txt
set -u
D=$(cd "$(dirname "$0")" && pwd); R=$D/../..; B=$R/sim/2026-12-24_board_shell
[ -x "$B/obj_shell/bench" ] || bash "$B/build.sh" shell
V8=$R/sim/2026-12-06_run8_golden_vectors/vectors
CASES="$V8/real_L0_qkv_N30 $V8/real_L13_o_N35 $V8/real_L27_down_S25 $V8/syn_m1_d256 $V8/syn_m3_d256 $V8/syn_worst_d512"
RATES="0 4 8 12 16 24 32 40 48 56 64 96"; LATS="0 50 125 250 500"; SEEDS="1 2"
[ "${1:-}" = quick ] && { RATES="0 16 64"; LATS="0 125"; SEEDS=1; }
O=$D/rtl_sweep.txt; : > "$O"; cd "$R/rtl"
for s in $SEEDS; do for l in $LATS; do for r in $RATES; do
  [ "$r" = 0 ] && [ "$l" != 0 ] && continue
  SEED=$s LINK_BPC=$r LINK_LAT=$l "$B/obj_shell/bench" place $CASES | sed "s/^/seed $s /" >> "$O"
done; done; done
grep -c PASS "$O"; grep -c "FAIL" "$O"
