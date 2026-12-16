#!/usr/bin/env bash
# Run 26 regression: dispatch order (rtl/bs_dispatch.sv ORD) in the Run-22 engine testbench (PF 0).
# usage: bash run_sv.sh [real|perf|base|faults]   (results -> ../sv_results.txt, ../cycles.csv, ../attrib.csv)
#   real  : 36 real Qwen3-0.6B matrix runs (N3.0 / N3.5 / S2.5), nominal BFM, seed 7, ORD 0 and ORD 1 (same seed: A/B)
#   perf  : 3 real Run-8 cases x {nominal seeds 1-3, harsh seeds 1-3, ideal} x ORD 0 / 1
#   base  : 7 Run-8 cases + 4 relocated synthetic + 3 STREAM cases, seed 1, ORD 1
#   faults: planted faults 1-11 with ORD 1 (11 = scanner ignores the taken mask); each must FAIL somewhere
cd "$(dirname "$0")"; ROOT=$(cd ../../.. && pwd); R8=$ROOT/sim/2026-12-06_run8_golden_vectors/vectors
R12=$ROOT/sim/2026-12-08_run12_verif_kit; V=$ROOT/sim/2026-12-12_run20_rtl_replay/vectors; W=$ROOT/work/run20
B=${B:-/tmp/r26}; mkdir -p $B; RES=$(pwd)/../sv_results.txt; CSV=$(pwd)/../cycles.csv; ATT=$(pwd)/../attrib.csv
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"; HARSH="+PAR=50 +PRV=60 +PRR=70 +LMIN=20 +LMAX=300"; IDEAL="+PAR=100 +PRV=100 +PRR=100 +LMIN=70 +LMAX=70"
for o in 0 1; do [ -x $B/tbe_o$o ] || bash build.sh $B/tbe_o$o "-Ptb_engine.ORDP=$o"; done
run() { o=$1; shift; vvp -n $B/tbe_o$o "$@" +CSV=$CSV +ATT=$ATT 2>/dev/null | grep -E '^tb_engine ' | tee -a $RES; }
what=${1:-real}
if [ $what = real ]; then
  # 36 real runs (layers 0/13/27 x 4 groups x N3.0 / N3.5 / S2.5) x ORD 0 and 1. D4 (dense, equal-size units) is left out to
  # save Icarus time; the layer-0 D4 ORD-0 rows in cycles.csv come from a first, aborted pass over all 48.
  { for o in 0 1; do for c in $(ls $W/real | grep -v D4); do echo "$o $W/real/$c"; done; done; } > $B/real_list
  cat $B/real_list | xargs -P ${NJ:-2} -L1 sh -c "vvp -n $B/tbe_o\$0 +CASE=\$1 +SEED=7 +PW=50 $NOM +CSV=$CSV +ATT=$ATT 2>/dev/null | grep -E '^tb_engine '" | tee -a $RES
fi
if [ $what = perf ]; then
  for c in real_L0_qkv_N30 real_L13_o_N35 real_L27_down_S25; do for o in 0 1; do
    for s in 1 2 3; do run $o +CASE=$R8/$c +EXP=$V/run8/$c +SEED=$s +PW=100 $NOM; run $o +CASE=$R8/$c +EXP=$V/run8/$c +SEED=$s +PW=100 $HARSH; done
    run $o +CASE=$R8/$c +EXP=$V/run8/$c +SEED=9 +PW=100 $IDEAL
  done; done
fi
if [ $what = base ]; then
  for c in $(ls $V/run8); do run 1 +CASE=$R8/$c +EXP=$V/run8/$c +SEED=1 +PW=50 $NOM; done
  for c in $(ls $V/shift); do run 1 +CASE=$V/shift/$c +SEED=1 +PW=50 $NOM; done
  for c in stream_syn stream_realK stream_long; do run 1 +STREAM=$R12/vectors/$c +SEED=1 +PAR=100 +PRV=100 +LMIN=40 +LMAX=160; done
fi
if [ $what = faults ]; then
  for f in 1 2 3 4 5 6 7 8 9 10 11; do
    bash build.sh $B/tbe_f$f "-Ptb_engine.FAULT=$f -Ptb_engine.ORDP=1"
    r=$( { for c in $(ls $V/shift); do vvp -n $B/tbe_f$f +CASE=$V/shift/$c +SEED=1 +PW=50 $NOM 2>/dev/null; done;
           vvp -n $B/tbe_f$f +CASE=$R8/real_L0_qkv_N30 +EXP=$V/run8/real_L0_qkv_N30 +SEED=1 +PW=50 $NOM 2>/dev/null;
           vvp -n $B/tbe_f$f +STREAM=$R12/vectors/stream_syn +SEED=1 2>/dev/null; } | grep -E '^tb_engine ' )
    n=$(echo "$r" | grep -c FAIL); echo "fault $f: $n of $(echo "$r" | grep -c '^tb_engine ') runs FAIL -> $([ $n -gt 0 ] && echo DETECTED || echo MISSED)" | tee -a $RES
  done
fi
