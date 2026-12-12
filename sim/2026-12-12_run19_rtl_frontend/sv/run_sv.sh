#!/usr/bin/env bash
# Run 19: RTL front-end + planner regression (Icarus Verilog 12). usage: cd sim/2026-12-12_run19_rtl_frontend/sv && bash run_sv.sh [real]
# 'real' adds the 1 792-case real-activation sweep (needs work/run19/vectors_real from gen_vectors.py; ~30 min).
set -u; R=../../../rtl; B=$(mktemp -d); OUT=../sv_results.txt; : > $OUT
iverilog -g2012 -o $B/tb $R/bs_frontend.sv $R/bs_planner.sv tb_fe_plan.sv 2>/dev/null || exit 2
for f in 1 2 3; do
  iverilog -g2012 -Ptb_fe_plan.FAULT_FE=$f -o $B/fe$f $R/bs_frontend.sv $R/bs_planner.sv tb_fe_plan.sv 2>/dev/null
  iverilog -g2012 -Ptb_fe_plan.FAULT_PL=$f -o $B/pl$f $R/bs_frontend.sv $R/bs_planner.sv tb_fe_plan.sv 2>/dev/null
done
run() { echo "$1 $(vvp -n ${@:2} | grep '^tb_fe_plan:')" | tee -a $OUT; }
for s in run8 suite real_mini; do for bp in 0 30; do run "POS $s BP$bp" $B/tb +SET=../vectors/$s +BP=$bp +SEED=$((bp+1)) +CSV=../cycles_${s}_bp${bp}.csv; done; done
for f in 1 2 3; do run "NEG FAULT_FE=$f" $B/fe$f +SET=../vectors/suite; run "NEG FAULT_PL=$f" $B/pl$f +SET=../vectors/suite; done
if [ "${1:-}" = real ]; then                                   # two halves in parallel (2 CPUs), then merged
  V=../../../work/run19/vectors_real
  for bp in 0 30; do
    vvp -n $B/tb +SET=$V +BP=$bp +SEED=7 +FIRST=0 +LAST=896 +CSV=$B/a.csv > $B/a.log &
    vvp -n $B/tb +SET=$V +BP=$bp +SEED=7 +FIRST=896 +LAST=1792 +CSV=$B/b.csv > $B/b.log; wait
    (cat $B/a.csv; tail -n +2 $B/b.csv) > ../cycles_real_bp${bp}.csv
    for h in a b; do echo "POS real[$h] BP$bp $(grep '^tb_fe_plan:' $B/$h.log)" | tee -a $OUT; done
  done
fi
rm -rf $B
