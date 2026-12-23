#!/usr/bin/env bash
# run_faults.sh : Run-35 planted faults on the current RTL -> ../fault_results.txt
#   bs_reduce FAULT 15 (queue reservation ignores the read in R2) through tb_core23 (bs_core): must FAIL with scratchpad
#     back-pressure (+YBP 30 / 70) and PASS without (+YBP 0: the fault needs a stalled consumer)
#   bs_gumbel FAULT 7 (credit check off: y_ready = 1, the output FIFO overflows) through tb_gumbel_rtl: must FAIL when the
#     tracker stalls (+ORDY 60 / 20), (ORDY 100: the tracker still stalls during heap inserts)
set -u; H=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$H/../../.." && pwd); OUT=$H/../fault_results.txt; : > $OUT; B=$(mktemp -d)
R8=$ROOT/sim/2026-12-06_run8_golden_vectors; R20=$ROOT/sim/2026-12-12_run20_rtl_replay; NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"
run() { local t=$1; shift; local r; r=$(vvp -n "$@" 2>&1 | grep -E "^tb_[a-z0-9_]+[ :]|^(PASS|FAIL)|TIMEOUT" | grep -v "finish called" | tail -1); echo "$t | $r" | tee -a $OUT; }
cd $ROOT/sim/2026-12-14_run23_astra_port/sv && bash build23.sh $B/f15 "-DA23 -DA23R -DA33 -Ptb_core23.FAULT=15" >/dev/null 2>&1
for y in 0 30 70; do
  run "reduce F15 YBP $y" $B/f15 +CASE=$R8/vectors/syn_m1_d256 +EXP=$R20/vectors/run8/syn_m1_d256 +SEED=3 $NOM +YBP=$y +CHAIN
  run "reduce F15 YBP $y" $B/f15 +CASE=$R20/vectors/shift/syn_worst_d512 +SEED=3 $NOM +YBP=$y
done
cd $ROOT/sim/2026-12-17_run28_gumbel_rtl/sv && bash build.sh chain $B/g7 -Ptb_gumbel_rtl.FAULT=7 >/dev/null 2>&1
for o in 100 60 20; do
  run "gumbel F7 ORDY $o" $B/g7 +CASE=../vectors/syn_g_sat +LK=6 +NROWS=4096 +GAP=20 +ORDY=$o +TAG=F7_sat_o$o
  run "gumbel F7 ORDY $o" $B/g7 +CASE=../vectors/syn_g_rand +LK=9 +NROWS=20000 +ORDY=$o +TAG=F7_rand_o$o
done
rm -rf $B
