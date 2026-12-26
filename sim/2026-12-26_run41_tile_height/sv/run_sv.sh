#!/usr/bin/env bash
# Run 41 regression: rtl/bs_core.sv with the tile height h (tb_core41.sv, Run-12 randomised AXI BFM).
# usage: bash sv/run_sv.sh [syn|harsh|real|faults|same|all]   (results -> sv_results.txt, cycles.csv)
#   syn   : 16 synthetic cases (M0 / M1 / M1 shifted / M3 x hs 0..3), 2-descriptor chain, nominal BFM, seed 1 (SEEDS="1 2" for more)
#   harsh : the 4 M1 shifted cases, harsh BFM (ARREADY 40 %, RVALID 50 %, latency 100-400), seed 7
#   real  : 7 real Qwen3-0.6B cases (work/run41/real, from gen_vectors.py real), one descriptor, nominal, seed 7
#   faults: FAULT 16 (router ignores hs), 17 (drain always 256 addresses), FAULT_CTL 15 (y tile stride 1 024): must FAIL
#   same  : h = 1024 unchanged: Run-22 tb_core on the Run-20 base cases with the Run-40 RTL (git worktree of HEAD~)
#           and with this RTL; cycle lines must be identical
cd "$(dirname "$0")/.."; HERE=$(pwd); ROOT=$(cd ../.. && pwd); B=${B:-/tmp/r41}; mkdir -p $B
RES=$HERE/sv_results.txt; CSV=$HERE/cycles.csv
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"; HARSH="+PAR=40 +PRV=50 +PRR=95 +LMIN=100 +LMAX=400"
[ -x $B/tbc ] || bash sv/build.sh $B/tbc
run() { vvp -n $B/tbc "$@" +CSV=$CSV 2>/dev/null | grep -E '^tb_core41 ' | tee -a $RES; }
what=${1:-all}
if [ $what = syn -o $what = all ]; then
  for s in ${SEEDS:-1}; do for c in $(ls vectors/syn); do run +CASE=vectors/syn/$c +SEED=$s $NOM +CHAIN; done; done
fi
if [ $what = harsh -o $what = all ]; then
  for c in $(ls vectors/syn | grep shift); do run +CASE=vectors/syn/$c +SEED=7 $HARSH +CHAIN; done
fi
if [ $what = real -o $what = all ]; then
  ls -d $ROOT/work/run41/real/* | xargs -P ${NJ:-2} -I{} sh -c "vvp -n $B/tbc +CASE={} +SEED=7 $NOM +CSV=$CSV 2>/dev/null | grep -E '^tb_core41 '" | tee -a $RES
fi
if [ $what = faults -o $what = all ]; then
  for f in "-Ptb_core41.FAULT=16" "-Ptb_core41.FAULT=17" "-Ptb_core41.FAULT_CTL=15"; do
    t=$B/tbc_$(echo $f | tr -dc 'A-Z0-9_='); bash sv/build.sh $t "$f"
    r=$( for c in syn_m1_d512_hs0 syn_m1_d512_hs1 syn_m1_d512_hs3 syn_m0_d256_hs2; do vvp -n $t +CASE=vectors/syn/$c +SEED=1 $NOM 2>/dev/null; done | grep -E '^tb_core41 ' )
    n=$(echo "$r" | grep -c FAIL); echo "fault $f: $n of $(echo "$r" | grep -c '^tb_core41 ') runs FAIL (hs 0 case must PASS) -> $(echo "$r" | grep hs0 | grep -q PASS && [ $n -ge 3 ] && echo DETECTED || echo CHECK)" | tee -a $RES
  done
fi
if [ $what = same -o $what = all ]; then
  W=$B/wt40; [ -d $W ] || git -C $ROOT worktree add -f $W HEAD >/dev/null 2>&1
  T22=$ROOT/sim/2026-12-14_run22_agu_prefetch/sv
  [ -x $B/tbc22_old ] || (cd $W/sim/2026-12-14_run22_agu_prefetch/sv && bash build_core.sh $B/tbc22_old)
  [ -x $B/tbc22_new ] || (cd $T22 && bash build_core.sh $B/tbc22_new)
  V=$ROOT/sim/2026-12-12_run20_rtl_replay/vectors; R8=$ROOT/sim/2026-12-06_run8_golden_vectors/vectors
  for c in $(ls $V/run8); do for v in old new; do
    echo "$v $(vvp -n $B/tbc22_$v +CASE=$R8/$c +EXP=$V/run8/$c +SEED=1 $NOM +CHAIN 2>/dev/null | grep -E '^tb_core ')"; done; done > $B/same.txt
  for c in $([ -n "$SHIFT" ] && ls $V/shift); do for v in old new; do
    echo "$v $(vvp -n $B/tbc22_$v +CASE=$V/shift/$c +SEED=3 $HARSH +CHAIN 2>/dev/null | grep -E '^tb_core ')"; done; done >> $B/same.txt
  cp $B/same.txt $HERE/same_h1024.txt
  python3 - $B/same.txt <<'PY' | tee -a $RES
import sys
L=[l.split(" ",1) for l in open(sys.argv[1]).read().splitlines()]
old=[b for a,b in L if a=="old"]; new=[b for a,b in L if a=="new"]
same=sum(o==n for o,n in zip(old,new)); ps=sum("PASS" in n for n in new)
print(f"same h=1024: {same} of {len(new)} cycle lines identical old/new RTL, {ps} PASS on the new RTL")
PY
fi
