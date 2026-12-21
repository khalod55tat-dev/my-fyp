#!/usr/bin/env bash
# run_sv.sh syn|stress|faults|rerr|real|perf : Run-31 regressions of rtl/bs_refine.sv (results appended to ../sv_results.txt,
# per-run rows to ../cycles.csv). Run from anywhere; real cases are in work/run31 (gen_vectors.py real).
set -e; H=$(cd "$(dirname "$0")" && pwd); R=$(cd "$H/../../.." && pwd); D=$(dirname "$H"); B=${TMPDIR:-/tmp}/r31_build
mkdir -p $B; cd $D
[ -f $B/tb.vvp ] || $H/build.sh $B/tb.vvp
run() { vvp $B/tb.vvp "$@" +CSV=$D/cycles.csv 2>&1 | grep "^tb_refine\|^word\|^pick\|^port\|TIMEOUT\|^result\|^BFM" | tee -a $D/sv_results.txt; }
SYN="vectors/syn_k512 vectors/syn_k64 vectors/syn_k5 vectors/syn_k1 vectors/syn_ties vectors/syn_zero_x vectors/syn_maxy vectors/syn_subS vectors/syn_g128 vectors/syn_g512 vectors/syn_g7"
case "$1" in
  syn)    for c in $SYN; do for s in 1 2 3; do run +CASE=$c +SEED=$s; done; done ;;
  stress) for c in $SYN; do
            run +CASE=$c +SEED=7 +PAR=40 +PRV=50 +LMIN=100 +LMAX=400 +ZR=50            # harsh BFM + result back-pressure
            run +CASE=$c +SEED=8 +RLP=10 +RLG=30 +ZR=70                                 # tracker-paced list with gaps
          done ;;
  perf)   for c in vectors/syn_k512 vectors/syn_g128; do
            run +CASE=$c +SEED=1 +PAR=100 +PRV=100 +LMIN=40 +LMAX=40                    # ideal ports
            for p in 1 5 10 16 20 25; do run +CASE=$c +SEED=1 +RLP=$p; done             # list period sweep (nominal BFM)
            [ -f $B/tb_o4.vvp ] || $H/build.sh $B/tb_o4.vvp -Ptb_refine.OUTP=4
            vvp $B/tb_o4.vvp +CASE=$c +SEED=1 +OUT=4 +CSV=$D/cycles.csv 2>&1 | grep "^tb_refine" | sed 's/^tb_refine /tb_refine OUT4 /' | tee -a $D/sv_results.txt
          done ;;
  faults) for f in 1 2 3 4 5 6 7 8 9; do
            [ -f $B/tb_f$f.vvp ] || $H/build.sh $B/tb_f$f.vvp -Ptb_refine.FAULT=$f
            for c in vectors/syn_k64 vectors/syn_ties vectors/syn_subS vectors/syn_g128; do
              vvp $B/tb_f$f.vvp +CASE=$c +SEED=1 +CSV=$D/cycles.csv 2>&1 | grep "^tb_refine" | tee -a $D/sv_results.txt; done; done ;;
  rerr)   for p in 0 3; do vvp $B/tb.vvp +CASE=vectors/syn_k64 +SEED=1 +RERR=$p +RERRID=17 2>&1 | grep "^tb_refine" | tee -a $D/sv_results.txt; done ;;
  real)   for c in $R/work/run31/real_*; do for s in 1 7; do
            if [ $s = 7 ]; then run +CASE=$c +SEED=7 +PAR=40 +PRV=50 +LMIN=100 +LMAX=400 +ZR=50 +RLP=10;
            else run +CASE=$c +SEED=1; fi; done; done ;;
  *) echo "usage: run_sv.sh syn|stress|perf|faults|rerr|real"; exit 1 ;;
esac
