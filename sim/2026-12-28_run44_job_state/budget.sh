#!/usr/bin/env bash
# Run 44 E2: exact cycle budget (CYCTOL = 1.0) with the fixed RTL (rtl/, dispatcher round robin restarts every job).
#   ref     Run-43 job set (16 synthetic + 7 real Run-41 cases, needs work/run41/real) x fast / nominal / harsh, SEED 1 -> cycles_ref44.txt
#   exact   the same jobs: in list order, in reversed order, and the CI subset (4 cases) alone, each against cycles_ref44.txt
#           at 1.00 x on the unchanged RTL (must PASS), then FAULT 17 (drain always 256 addresses) at 1.00 x (must FAIL only where h < 1 024)
set -u
D=$(cd "$(dirname "$0")" && pwd); R=$D/../..; B=$R/sim/2026-12-24_board_shell; M=${1:-ref}
S41=$R/sim/2026-12-26_run41_tile_height/vectors/syn; W41=$R/work/run41/real
SYN=$(ls -d $S41/syn_*); REAL=$(ls -d $W41/*); ALL="$SYN $REAL"; REV=$(for c in $ALL; do echo $c; done | tac)
CI="$S41/syn_m0_d256_hs2 $S41/syn_m0_d256_hs3 $S41/syn_m3_d256_hs3 $S41/syn_m1_d512_hs3"
cd $R/rtl; export SEED=1
case $M in
  ref)   CYCOUT=$D/cycles_ref44.txt $B/obj_shell/bench cases $ALL | sed "s#$R/##g" > $D/ref44_cases.txt; tail -1 $D/ref44_cases.txt ;;
  exact) export CYCREF=$D/cycles_ref44.txt CYCTOL=1.0
         $B/obj_shell/bench cases $ALL | sed "s#$R/##g" > $D/exact_ok_fwd.txt; tail -2 $D/exact_ok_fwd.txt
         $B/obj_shell/bench cases $REV | sed "s#$R/##g" > $D/exact_ok_rev.txt; tail -2 $D/exact_ok_rev.txt
         $B/obj_shell/bench cases $CI  | sed "s#$R/##g" > $D/exact_ok_ci.txt;  tail -2 $D/exact_ok_ci.txt
         $B/obj_shell_f17_bs_lanes/bench cases $ALL | sed "s#$R/##g" > $D/exact_f17_fwd.txt; tail -2 $D/exact_f17_fwd.txt
         $B/obj_shell_f17_bs_lanes/bench cases $REV | sed "s#$R/##g" > $D/exact_f17_rev.txt; tail -2 $D/exact_f17_rev.txt ;;
esac
