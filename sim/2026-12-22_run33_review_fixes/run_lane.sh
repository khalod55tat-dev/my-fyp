#!/usr/bin/env bash
# Run 33: regression of the adopted one-adder lane (rtl/bs_lanes.sv) against the Run-32 lane (commit 328cb23).
#   engine : Run-21 tb_engine, base (7 Run-8 + 4 relocated + 3 STREAM cases, seed 1, nominal) and perf (3 real Run-8
#            cases x nominal / harsh / ideal), old and new RTL; lane faults 7-9 on the new RTL (each must FAIL)
#   core   : Run-23 tb_core23 (bs_core) on the 3 real Run-8 cases with a 2-descriptor chain, old and new RTL
#   fuzz   : 40 random bs_core cases (review fuzz_core.py, new seeds 100-139) on the new RTL
# usage: bash run_lane.sh [engine|core|fuzz|all]   -> lane_results.txt (one line per run: tag rtl ... -> PASS/FAIL)
set -u; H=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd $H/../.. && pwd); B=${WORK:-/tmp/run33l}; mkdir -p $B/rtl32/third_party
R8=$ROOT/sim/2026-12-06_run8_golden_vectors/vectors; R12=$ROOT/sim/2026-12-08_run12_verif_kit; V=$ROOT/sim/2026-12-12_run20_rtl_replay/vectors
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"; HARSH="+PAR=50 +PRV=60 +PRR=70 +LMIN=20 +LMAX=300"; IDEAL="+PAR=100 +PRV=100 +PRR=100 +LMIN=70 +LMAX=70"
RES=$H/lane_results.txt
for f in $(cd $ROOT/rtl && ls *.sv *.hex); do git -C $ROOT show 328cb23:rtl/$f > $B/rtl32/$f; done
cp $ROOT/rtl/third_party/picorv32.v $B/rtl32/third_party/
E=$ROOT/sim/2026-12-13_run21_rtl_lanes/sv
beng() { (cd $E && iverilog -g2012 -I ../../2026-12-08_run12_verif_kit/sv $3 -o $1 $2/bs_dispatch.sv $2/bs_agu.sv $2/bs_router.sv \
  $2/bs_stream_merge.sv $2/bs_replay.sv $2/bs_lanes.sv $2/bs_reduce.sv $2/bs_engine.sv tb_engine.sv 2>&1 | grep -v "sorry: constant selects"); }
re() { local tag=$1; shift; vvp -n "$@" 2>/dev/null | grep -E '^tb_engine ' | sed "s/^/$tag /" | tee -a $RES; }
w=${1:-all}
if [ $w = engine -o $w = all ]; then
  beng $B/e_new $ROOT/rtl ""; beng $B/e_old $B/rtl32 ""
  for v in old new; do
    for c in $(ls $V/run8); do re "base $v" $B/e_$v +CASE=$R8/$c +EXP=$V/run8/$c +SEED=1 +PW=50 $NOM; done
    for c in $(ls $V/shift); do re "base $v" $B/e_$v +CASE=$V/shift/$c +SEED=1 +PW=50 $NOM; done
    for c in stream_syn stream_realK stream_long; do re "base $v" $B/e_$v +STREAM=$R12/vectors/$c +SEED=1 +PAR=100 +PRV=100 +LMIN=40 +LMAX=160; done
    for c in real_L0_qkv_N30 real_L13_o_N35 real_L27_down_S25; do
      re "perf $v nominal" $B/e_$v +CASE=$R8/$c +EXP=$V/run8/$c +SEED=1 +PW=100 $NOM
      re "perf $v harsh" $B/e_$v +CASE=$R8/$c +EXP=$V/run8/$c +SEED=1 +PW=100 $HARSH
      re "perf $v ideal" $B/e_$v +CASE=$R8/$c +EXP=$V/run8/$c +SEED=9 +PW=100 $IDEAL
    done
  done
  for f in 7 8 9; do beng $B/e_f$f $ROOT/rtl "-Ptb_engine.FAULT=$f"
    for c in syn_worst_d512 syn_m1_d256; do re "fault$f new" $B/e_f$f +CASE=$V/shift/$c +SEED=3 +PW=50 $NOM; done; done
fi
if [ $w = core -o $w = all ]; then
  T=$ROOT/sim/2026-12-14_run23_astra_port/sv
  bash $T/build23.sh $B/c_new "-DA23 -DA23R -DA33" >/dev/null; bash $T/build23.sh $B/c_old "-DA23 -DA23R" $B/rtl32 >/dev/null
  for v in old new; do for c in real_L0_qkv_N30 real_L13_o_N35 real_L27_down_S25; do
    vvp -n $B/c_$v +CASE=$R8/$c +EXP=$V/run8/$c +SEED=3 $NOM +YBP=20 +CHAIN 2>/dev/null | grep '^tb_core23 ' | sed "s/^/core $v /" | tee -a $RES; done; done
fi
if [ $w = fuzz -o $w = all ]; then
  T=$ROOT/sim/2026-12-14_run23_astra_port/sv; [ -x $B/c_new ] || bash $T/build23.sh $B/c_new "-DA23 -DA23R -DA33" >/dev/null
  cp $B/c_new $B/core_run33; FUZZ_OUT=$H/fuzz_results.txt python3 $H/fuzz_core.py $B/core_run33 ${NF:-40} 100
fi
