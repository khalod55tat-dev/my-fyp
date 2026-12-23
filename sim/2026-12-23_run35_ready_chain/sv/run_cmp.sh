#!/usr/bin/env bash
# run_cmp.sh <tree> <tag> : runs the Run-35 comparison set on the RTL of <tree> (repo root of either the current RTL or a
# worktree of commit 3629fed = Run-34 RTL) and appends one line per run, prefixed with <tag>, to ../cmp_results.txt.
#   tb_head2 (Run 32, one-descriptor LM head): 4 synthetic cases x 5 BFM settings (as Run 32 run_sv.sh syn)
#   tb_core23 (Run 23 bs_core): 2 synthetic matrices x scratchpad ready 100 / 70 / 30 % (+YBP), 2-descriptor chain
#   tb_head (Run 29, pass 1 only): 4 synthetic heads, seed 3 nominal and port-B ready 40 %
#   tb_gumbel_rtl (Run 28 chain, reduce stream -> bs_gumbel -> bs_topk): 2 cases x tracker result ready 100 / 60 / 20 %
set -u; T=$(cd "$1" && pwd); TAG=$2; H=$(cd "$(dirname "$0")" && pwd); OUT=$H/../cmp_results.txt
B=$(mktemp -d); R12=$T/sim/2026-12-08_run12_verif_kit/sv; R8=$T/sim/2026-12-06_run8_golden_vectors; R20=$T/sim/2026-12-12_run20_rtl_replay
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"
run() { local r; r=$(vvp -n "$@" 2>&1 | grep -E "^tb_[a-z0-9_]+[ :]|^(PASS|FAIL)|TIMEOUT" | grep -v "finish called" | tail -1); echo "$TAG $r" | tee -a $OUT; }
# tb_head2
V32=$T/sim/2026-12-22_run32_refine_core/vectors
bash $T/sim/2026-12-22_run32_refine_core/sv/build.sh $B/tbh2 >/dev/null
for c in syn_rf_k64 syn_rf_g16 syn_rf_k256 syn_rf_g128; do
  for s in 3 5; do run $B/tbh2 +CASE=$V32/$c +SEED=$s; done
  run $B/tbh2 +CASE=$V32/$c +SEED=7 +PAR=30 +PRV=40 +LMIN=100 +LMAX=400 +SBR=40
  run $B/tbh2 +CASE=$V32/$c +SEED=9 +PAR=100 +PRV=100 +LMIN=40 +LMAX=40
  run $B/tbh2 +CASE=$V32/$c +SEED=11 +SBR=70
done
# tb_core23
cd $T/sim/2026-12-14_run23_astra_port/sv && bash build23.sh $B/tbc23 "-DA23 -DA23R -DA33" >/dev/null 2>&1
for y in 0 30 70; do
  run $B/tbc23 +CASE=$R8/vectors/syn_m1_d256 +EXP=$R20/vectors/run8/syn_m1_d256 +SEED=3 $NOM +YBP=$y +CHAIN
  run $B/tbc23 +CASE=$R20/vectors/shift/syn_worst_d512 +SEED=3 $NOM +YBP=$y
done
# tb_head (Run 29)
V29=$T/sim/2026-12-17_run29_head_core/vectors
bash $T/sim/2026-12-17_run29_head_core/sv/build.sh $B/tbh >/dev/null 2>&1
for c in syn_s2_k64 syn_s2_g16 syn_n3_k128 syn_n3_g32; do run $B/tbh +CASE=$V29/$c +SEED=3; run $B/tbh +CASE=$V29/$c +SEED=3 +SBR=40; done
# tb_gumbel_rtl (Run 28)
cd $T/sim/2026-12-17_run28_gumbel_rtl/sv && bash build.sh chain $B/tgc >/dev/null 2>&1
for o in 100 60 20; do
  run $B/tgc +CASE=../vectors/syn_g_sat +LK=6 +NROWS=4096 +GAP=20 +ORDY=$o +TAG=g_sat_o$o
  run $B/tgc +CASE=../vectors/syn_g_rand +LK=9 +NROWS=20000 +ORDY=$o +TAG=g_rand_o$o
done
rm -rf $B
