#!/usr/bin/env bash
# Run 23 step 1 ("failing test first"): the new tests against the Run-22 RTL (snapshot in work/run23/rtl_run22).
# usage: bash run_pre.sh   -> ../pre_results.txt
cd "$(dirname "$0")"; ROOT=$(cd ../../.. && pwd); B=${B:-/tmp/run23}; mkdir -p $B
R8=$ROOT/sim/2026-12-06_run8_golden_vectors/vectors; R20=$ROOT/sim/2026-12-12_run20_rtl_replay/vectors
W=$ROOT/work/run23/vectors; V=$(pwd)/../vectors; RES=../pre_results.txt; : > $RES
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"
mkdir -p $ROOT/work/run23/rtl_run22; git -C $ROOT show 04316ab:rtl/bs_core.sv > /dev/null 2>&1 && \
  for f in $(git -C $ROOT ls-tree --name-only 04316ab rtl/ | grep '\.sv$'); do git -C $ROOT show 04316ab:$f > $ROOT/work/run23/rtl_run22/$(basename $f); done
bash build23.sh $B/old "" $ROOT/work/run23/rtl_run22
run() { tag=$1; shift; r=$(timeout ${TMO:-3000} vvp -n $B/old "$@" 2>/dev/null | grep -E '^tb_core23 |TIMEOUT|exp|written|flag|irq|JOBS|BAD|RERR' | tail -4 | tr '\n' ' ');
        echo "PRE $tag: ${r:-killed by timeout} " | tee -a $RES; }
run "1 maxplan (2 tiles)" +CASE=$W/maxplan_d4096 +SEED=3 $NOM
run "1 maxplan_t1" +CASE=$W/maxplan_d4096_t1 +SEED=3 $NOM
run "2 empty_m0" +CASE=$V/empty_m0 +SEED=3 $NOM
run "2 empty_m1_2t" +CASE=$V/empty_m1_2t +SEED=3 $NOM
run "4 y_ready 30%" +CASE=$R8/syn_m1_d256 +EXP=$R20/run8/syn_m1_d256 +SEED=3 $NOM +YBP=30
for b in 1 2 3 4 5 6 7; do run "6 bad desc $b" +CASE=$R8/syn_m1_d256 +EXP=$R20/run8/syn_m1_d256 +SEED=3 $NOM +BAD=$b; done
run "6 bad desc 8" +CASE=$R20/shift/syn_m0_th2_promo +SEED=3 $NOM +BAD=8
run "6 rresp" +CASE=$R8/syn_m1_d256 +EXP=$R20/run8/syn_m1_d256 +SEED=3 $NOM +RERR=1 +RERRID=5 +CHAIN
