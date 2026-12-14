#!/usr/bin/env bash
# Run 23 step 3: regression of the RTL after the Astra port (rtl/, built with -DA23 -DA23R).
# usage: bash run_post.sh [new|base|real|hold|all]   -> ../post_results.txt, ../post_cycles.csv
#   new  : every 'failing-first' test of run_pre.sh, now expected to PASS (+ RERR on 3 read ids, YBP 70)
#   base : 7 Run-8 + 4 relocated cases with a 2-descriptor chain, 3 STREAM cases; scratchpad ready 100 % and 70 %
#   real : 48 + 3 real Qwen3-0.6B matrix runs (work/run20, rebuilt by the Run-20 gen_vectors.py real), nominal BFM,
#          seed 7 (same as Run 22 -> cycle comparison); layer-13 N3.0 subset (4 matrices) also with YBP 30
#   hold : tb_planner_hold on the 7 Run-8 cases, HOLD 0 / 1 / 100
cd "$(dirname "$0")"; ROOT=$(cd ../../.. && pwd); B=${B:-/tmp/run23}; mkdir -p $B
R8=$ROOT/sim/2026-12-06_run8_golden_vectors/vectors; R20=$ROOT/sim/2026-12-12_run20_rtl_replay/vectors
R12=$ROOT/sim/2026-12-08_run12_verif_kit/vectors; W=$ROOT/work/run23/vectors; WR=$ROOT/work/run20; V=$(pwd)/../vectors
RES=../post_results.txt; CSV=$(pwd)/../post_cycles.csv
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"
[ -x $B/new ] || bash build23.sh $B/new "-DA23 -DA23R"
run() { tag=$1; shift; r=$(vvp -n $B/new "$@" +CSV=$CSV 2>/dev/null | grep -E '^tb_core23 |TIMEOUT|exp|written|flag|irq|JOBS|BAD|RERR' | tail -3 | tr '\n' ' ');
        echo "POST $tag: $r" | tee -a $RES; }
what=${1:-all}
if [ $what = new -o $what = all ]; then
  [ -d $W/maxplan_d4096 ] || python3 $ROOT/sim/2026-12-14_run23_astra_port/gen_vectors.py
  run "1 maxplan (2 tiles)" +CASE=$W/maxplan_d4096 +SEED=3 $NOM
  run "1 maxplan_t1" +CASE=$W/maxplan_d4096_t1 +SEED=3 $NOM
  run "1 maxplan (2 tiles) harsh" +CASE=$W/maxplan_d4096 +SEED=5 +PAR=50 +PRV=60 +PRR=70 +LMIN=20 +LMAX=300 +YBP=30
  run "2 empty_m0" +CASE=$V/empty_m0 +SEED=3 $NOM
  run "2 empty_m1_2t" +CASE=$V/empty_m1_2t +SEED=3 $NOM
  run "2 empty_m1_2t chain" +CASE=$V/empty_m1_2t +SEED=3 $NOM +CHAIN
  for y in 30 70; do run "4 y_ready $y%" +CASE=$R8/syn_m1_d256 +EXP=$R20/run8/syn_m1_d256 +SEED=3 $NOM +YBP=$y +CHAIN; done
  for b in 1 2 3 4 5 6 7; do run "6 bad desc $b" +CASE=$R8/syn_m1_d256 +EXP=$R20/run8/syn_m1_d256 +SEED=3 $NOM +BAD=$b; done
  run "6 bad desc 8" +CASE=$R20/shift/syn_m0_th2_promo +SEED=3 $NOM +BAD=8
  for id in 0 5 60; do run "6 rresp id $id" +CASE=$R8/syn_m1_d256 +EXP=$R20/run8/syn_m1_d256 +SEED=3 $NOM +RERR=1 +RERRID=$id +CHAIN; done
fi
if [ $what = base -o $what = all ]; then
  for y in 0 30; do
    for c in $(ls $R20/run8); do run "base y$y" +CASE=$R8/$c +EXP=$R20/run8/$c +SEED=1 $NOM +CHAIN +YBP=$y; done
    for c in $(ls $R20/shift); do run "base y$y" +CASE=$R20/shift/$c +SEED=1 $NOM +CHAIN +YBP=$y; done
  done
  for c in stream_syn stream_realK stream_long; do run "stream" +STREAM=$R12/$c +SEED=1 +PAR=100 +PRV=100 +LMIN=40 +LMAX=160; done
fi
if [ $what = real -o $what = all ]; then
  { for c in $(ls $WR/real); do echo "+CASE=$WR/real/$c"; done; for c in $(ls $WR/real_shift); do echo "+CASE=$WR/real_shift/$c"; done;
    for c in $(ls $WR/real | grep '^en\.13\..*N3\.0'); do echo "+CASE=$WR/real/$c +YBP=30"; done; } > $B/real_list
  cat $B/real_list | xargs -P ${NJ:-2} -I{} sh -c "vvp -n $B/new {} +SEED=7 $NOM +CSV=$CSV 2>/dev/null | grep -E '^tb_core23 ' | sed 's/^/POST real: /'" | tee -a $RES
fi
if [ $what = hold -o $what = all ]; then
  iverilog -g2012 -o $B/ph $ROOT/rtl/bs_planner.sv tb_planner_hold.sv
  for c in $(ls $R20/run8); do for h in 0 1 100; do vvp -n $B/ph +CASE=$R8/$c +HOLD=$h | grep -E '^tb_planner_hold ' | sed 's/^/POST hold: /' | tee -a $RES; done; done
fi
