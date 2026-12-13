#!/usr/bin/env bash
# Run 21 regression for rtl/bs_engine.sv (RTL blocks 3-6: replay + lanes + drain + reduce) with tb_engine.sv.
# usage: bash run_sv.sh [base|real|perf|faults|all]     (results -> ../sv_results.txt, ../cycles.csv)
#   base  : the 7 Run-8 cases + 4 relocated synthetic cases (Run 20 vectors) + 3 Run-12 STREAM cases, 3 seeds, nominal
#   real  : 48 real Qwen3-0.6B matrix runs (work/run20/real) + 3 real relocated (work/run20/real_shift), nominal, seed 7
#   perf  : the 3 real Run-8 cases: nominal / harsh seeds 1-3, ideal, OUT = 4 (as Run 12 / Run 20)
#   faults: planted RTL faults 1-10 (1-6 replay side from Run 20, 7-9 lanes / drain, 10 reduce); each must FAIL somewhere
cd "$(dirname "$0")"; ROOT=$(cd ../../.. && pwd); R8=$ROOT/sim/2026-12-06_run8_golden_vectors/vectors
R12=$ROOT/sim/2026-12-08_run12_verif_kit; V=$ROOT/sim/2026-12-12_run20_rtl_replay/vectors; W=$ROOT/work/run20
B=${B:-/tmp/run21_sim}; mkdir -p $B; RES=../sv_results.txt; CSV=../cycles.csv
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"; HARSH="+PAR=50 +PRV=60 +PRR=70 +LMIN=20 +LMAX=300"; IDEAL="+PAR=100 +PRV=100 +PRR=100 +LMIN=70 +LMAX=70"
[ -x $B/tbe ] || bash build.sh $B/tbe
run() { vvp -n $B/tbe "$@" +CSV=$CSV 2>/dev/null | grep -E '^tb_engine ' | tee -a $RES; }
what=${1:-all}
if [ $what = base -o $what = all ]; then
  for s in 1 2 3; do
    for c in $(ls $V/run8); do run +CASE=$R8/$c +EXP=$V/run8/$c +SEED=$s +PW=50 $NOM; done
    for c in $(ls $V/shift); do run +CASE=$V/shift/$c +SEED=$s +PW=50 $NOM; done
    for c in stream_syn stream_realK stream_long; do run +STREAM=$R12/vectors/$c +SEED=$s +PAR=100 +PRV=100 +LMIN=40 +LMAX=160; done
  done
fi
if [ $what = real -o $what = all ]; then
  ls $W/real $W/real_shift >/dev/null || { echo "run sim/2026-12-12_run20_rtl_replay/gen_vectors.py real first"; exit 1; }
  { for c in $(ls $W/real); do echo $W/real/$c; done; for c in $(ls $W/real_shift); do echo $W/real_shift/$c; done; } > $B/real_list
  cat $B/real_list | xargs -P ${NJ:-2} -I{} sh -c "vvp -n $B/tbe +CASE={} +SEED=7 +PW=50 $NOM +CSV=$CSV 2>/dev/null | grep -E '^tb_engine '" | tee -a $RES
fi
if [ $what = perf -o $what = all ]; then
  bash build.sh $B/tbe_o4 "-Ptb_engine.OUTP=4"
  for c in real_L0_qkv_N30 real_L13_o_N35 real_L27_down_S25; do
    for s in 1 2 3; do run +CASE=$R8/$c +EXP=$V/run8/$c +SEED=$s +PW=100 $NOM; run +CASE=$R8/$c +EXP=$V/run8/$c +SEED=$s +PW=100 $HARSH; done
    run +CASE=$R8/$c +EXP=$V/run8/$c +SEED=9 +PW=100 $IDEAL
    vvp -n $B/tbe_o4 +CASE=$R8/$c +EXP=$V/run8/$c +SEED=9 +PW=100 $NOM +OUT=4 +CSV=$CSV 2>/dev/null | grep -E '^tb_engine ' | tee -a $RES
  done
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
