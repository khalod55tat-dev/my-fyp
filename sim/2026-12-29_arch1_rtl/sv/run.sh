#!/usr/bin/env bash
# run.sh [real]: build K = 1, 2, 4 benches, run the committed cases with friendly and hostile memory, then the planted faults.
# real: also the Qwen3-0.6B matrices in work/arch1/vec (python3 gen_vectors.py real first)
cd "$(dirname "$0")"; bad=0; n=0; T=sv_results.txt; : > ../$T
for k in 1 2 4; do bash build.sh k$k -GK=$k >/dev/null 2>&1 || exit 1; done; bash build.sh k4d -GK=4 -GLDSP=1 >/dev/null 2>&1 || exit 1
one() { b=$1; shift; o=$(./obj_$b/tb "$@" 2>&1 | grep '^tb_sf'); n=$((n+1)); echo "$o" >> ../$T; case "$o" in *PASS) ;; *) bad=$((bad+1)); echo "UNEXPECTED: $o";; esac; }
H="+PAR=40 +PRV=55 +LMIN=5 +LMAX=300 +PY=50"
for c in ../vectors/*/; do b=$(basename $c); b=${b%%_*}
  one $b +CASE=$c +TWICE; for s in 1 2 3; do one $b +CASE=$c +SEED=$s $H +TWICE; done; [ $b = k4 ] && one k4d +CASE=$c $H; done
if [ "${1:-}" = real ]; then for c in ../../../work/arch1/vec/*/; do one k4 +CASE=$c; one k4 +CASE=$c $H; done; fi
echo "positive: $n runs, $bad bad"; ff=0; fb=0
neg() { bash build.sh f -GK=4 "$1" >/dev/null 2>&1; hit=0; for c in ../vectors/k4*/; do ./obj_f/tb +CASE=$c +TWICE 2>&1 | grep -q '^tb_sf.*FAIL' && hit=$((hit+1)); done; ff=$((ff+1)); echo "fault $1: caught by $hit cases" | tee -a ../$T; [ $hit -gt 0 ] || fb=$((fb+1)); }
for i in 1 2 3 4 5; do neg -GFF=$i; done; for i in 1 2 3; do neg -GFP=$i; done; for i in 1 2 3 4 5 6; do neg -GFL=$i; done
echo "faults: $ff planted, $fb missed"; echo "positive $n bad $bad; faults $ff missed $fb" >> ../$T; [ $bad = 0 ] && [ $fb = 0 ]
