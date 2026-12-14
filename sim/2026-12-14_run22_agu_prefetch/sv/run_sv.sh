#!/usr/bin/env bash
# Run 22 regression: AGU next-entry prefetch (rtl/bs_agu.sv parameter PF) in the Run-21 engine testbench.
# usage: bash run_sv.sh [perf|base|real|faults|all]   (results -> ../sv_results.txt, ../cycles.csv, ../attrib.csv)
#   perf  : the 3 real Run-8 cases x {nominal seeds 1-3, harsh seeds 1-3, ideal} x PF 0 / 1 / 2 (A/B/C, same seeds)
#   base  : 7 Run-8 cases + 4 relocated synthetic + 3 STREAM cases, seed 1, PF 1 (the adopted RTL)
#   real  : 48 real Qwen3-0.6B matrix runs + 3 relocated real, nominal, seed 7 (= Run 21), PF 1; Run 21 = PF 0 reference
#   faults: planted faults 1-10 with PF 1; each must FAIL somewhere
cd "$(dirname "$0")"; ROOT=$(cd ../../.. && pwd); R8=$ROOT/sim/2026-12-06_run8_golden_vectors/vectors
R12=$ROOT/sim/2026-12-08_run12_verif_kit; V=$ROOT/sim/2026-12-12_run20_rtl_replay/vectors; W=$ROOT/work/run20
B=${B:-/tmp/run22_sim}; mkdir -p $B; RES=../sv_results.txt; CSV=../cycles.csv; ATT=$(pwd)/../attrib.csv
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"; HARSH="+PAR=50 +PRV=60 +PRR=70 +LMIN=20 +LMAX=300"; IDEAL="+PAR=100 +PRV=100 +PRR=100 +LMIN=70 +LMAX=70"
for p in 0 1 2; do [ -x $B/tbe_pf$p ] || bash build.sh $B/tbe_pf$p "-Ptb_engine.PFP=$p"; done
run() { p=$1; shift; vvp -n $B/tbe_pf$p "$@" +CSV=$CSV +ATT=$ATT 2>/dev/null | grep -E '^tb_engine ' | tee -a $RES; }
what=${1:-all}
if [ $what = perf -o $what = all ]; then
  for c in real_L0_qkv_N30 real_L13_o_N35 real_L27_down_S25; do for p in 0 1 2; do
    for s in 1 2 3; do run $p +CASE=$R8/$c +EXP=$V/run8/$c +SEED=$s +PW=100 $NOM; run $p +CASE=$R8/$c +EXP=$V/run8/$c +SEED=$s +PW=100 $HARSH; done
    run $p +CASE=$R8/$c +EXP=$V/run8/$c +SEED=9 +PW=100 $IDEAL
  done; done
fi
if [ $what = base -o $what = all ]; then
  for c in $(ls $V/run8); do run 1 +CASE=$R8/$c +EXP=$V/run8/$c +SEED=1 +PW=50 $NOM; done
  for c in $(ls $V/shift); do run 1 +CASE=$V/shift/$c +SEED=1 +PW=50 $NOM; done
  for c in stream_syn stream_realK stream_long; do run 1 +STREAM=$R12/vectors/$c +SEED=1 +PAR=100 +PRV=100 +LMIN=40 +LMAX=160; done
fi
if [ $what = real -o $what = all ]; then
  { for c in $(ls $W/real); do echo $W/real/$c; done; for c in $(ls $W/real_shift); do echo $W/real_shift/$c; done; } > $B/real_list
  cat $B/real_list | xargs -P ${NJ:-1} -I{} sh -c "vvp -n $B/tbe_pf1 +CASE={} +SEED=7 +PW=50 $NOM +CSV=$CSV +ATT=$ATT 2>/dev/null | grep -E '^tb_engine '" | tee -a $RES
fi
if [ $what = faults -o $what = all ]; then
  for f in 1 2 3 4 5 6 7 8 9 10; do
    bash build.sh $B/tbe_f$f "-Ptb_engine.FAULT=$f"
    r=$( { for c in $(ls $V/shift); do vvp -n $B/tbe_f$f +CASE=$V/shift/$c +SEED=1 +PW=50 $NOM 2>/dev/null; done;
           vvp -n $B/tbe_f$f +CASE=$R8/real_L0_qkv_N30 +EXP=$V/run8/real_L0_qkv_N30 +SEED=1 +PW=50 $NOM 2>/dev/null;
           vvp -n $B/tbe_f$f +STREAM=$R12/vectors/stream_syn +SEED=1 2>/dev/null; } | grep -E '^tb_engine ' )
    n=$(echo "$r" | grep -c FAIL); echo "fault $f: $n of $(echo "$r" | grep -c '^tb_engine ') runs FAIL -> $([ $n -gt 0 ] && echo DETECTED || echo MISSED)" | tee -a $RES
  done
fi
