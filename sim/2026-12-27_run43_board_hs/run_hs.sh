#!/usr/bin/env bash
# Run 43: tile height hs through the KV260 board layer (Verilator bench of sim/2026-12-24_board_shell).
# usage: run_hs.sh ref|budget|f17|f16|inj|base|dcheck   (from anywhere; writes into this folder)
#   ref     all Run-41 cases (16 synthetic + 7 real, needs work/run41/real) x fast / nominal / harsh, SEED 1, writes cycles_ref.txt
#   budget  same jobs with CYCREF=cycles_ref.txt (1.03 x), on the unchanged RTL (must PASS) and on FAULT 17 (must FAIL)
#   base    the 10 board-shell cases (h 1 024): cycle lines must equal the 24-Dec results.txt (seed 1)
set -u
D=$(cd "$(dirname "$0")" && pwd); R=$D/../..; B=$R/sim/2026-12-24_board_shell; M=${1:-ref}
S41=$R/sim/2026-12-26_run41_tile_height/vectors/syn; W41=$R/work/run41/real
SYN=$(ls -d $S41/syn_*); REAL=$(ls -d $W41/* 2>/dev/null)
cd "$R/rtl"
export SEED=${SEED:-1}
case $M in
  ref)    CYCOUT=$D/cycles_ref.txt "$B/obj_shell/bench" cases $SYN $REAL | sed "s#$R/##g" | tee $D/hs_cases.txt ;;
  budget) CYCREF=$D/cycles_ref.txt "$B/obj_shell/bench" cases $SYN $REAL | sed "s#$R/##g" | tee $D/budget_ok.txt
          CYCREF=$D/cycles_ref.txt "$B/obj_shell_f17_bs_lanes/bench" cases $SYN $REAL | sed "s#$R/##g" | tee $D/budget_f17.txt ;;
  f16)    "$B/obj_shell_f16_bs_router/bench" cases $SYN $REAL | sed "s#$R/##g" | tee $D/fault16.txt ;;
  inj)    for c in $S41/syn_m1_d512_hs1 $S41/syn_m0_d256_hs3 $W41/en.13.o.t1.N3.0.hs3; do
            "$B/obj_shell/bench" inj 10 $c $R/sim/2026-12-22_run32_refine_core/vectors/syn_rf_g16 | sed "s#$R/##g"; done | tee $D/inj10.txt ;;
  base)   V8=$R/sim/2026-12-06_run8_golden_vectors/vectors; V32=$R/sim/2026-12-22_run32_refine_core/vectors
          "$B/obj_shell/bench" cases $V8/syn_m1_d256 $V8/syn_m3_d256 $V8/syn_worst_d512 $V8/real_L0_qkv_N30 $V8/real_L13_o_N35 $V8/real_L27_down_S25 \
            $V32/syn_rf_k64 $V32/syn_rf_g16 $V32/syn_rf_k256 $V32/syn_rf_g128 | sed "s#$R/##g" | tee $D/base_seed1.txt ;;
  faults) N=$R/sim/2026-12-06_run8_golden_vectors/vectors/real_L0_qkv_N30; G=$R/sim/2026-12-22_run32_refine_core/vectors/syn_rf_g16
          "$B/obj_shell/bench" faults $N $G | sed "s#$R/##g" | tail -3 | tee $D/faults.txt ;;
  dcheck) "$B/obj_dcheck/dcheck" 20000000 1 | tee $D/dcheck.txt; NOHS=1 "$B/obj_dcheck/dcheck" 1000000 1 | tee -a $D/dcheck.txt ;;
esac
