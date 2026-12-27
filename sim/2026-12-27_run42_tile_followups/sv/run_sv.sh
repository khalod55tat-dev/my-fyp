#!/usr/bin/env bash
# Run 42 regression: bs_core with the Run-42 dispatcher (tile strides computed once at start) in the Run-41 testbench,
# now with a cycle budget (+CYCMAX = 1.03 x the Run-41 cycles of the same case / seed / BFM, from cycle_budget.csv).
# usage: bash sv/run_sv.sh [pos|faults|all]   (results -> sv_results.txt, cycles.csv)
#   pos   : the 30 Run-41 runs (16 synthetic nominal seed 1 + 3 seed 2, 4 harsh, 7 real) with the budget; also
#           reports whether the cycle count equals Run 41 exactly
#   faults: FAULT 5 (N0/N1 tile stride halved), 16, 17, FAULT_CTL 15 on 4 cases each, with the budget: must FAIL
cd "$(dirname "$0")/.."; HERE=$(pwd); ROOT=$(cd ../.. && pwd); T41=$ROOT/sim/2026-12-26_run41_tile_height
B=${B:-/tmp/r42}; mkdir -p $B; RES=$HERE/sv_results.txt; CSV=$HERE/cycles.csv; SLACK=${SLACK:-1.03}
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"; HARSH="+PAR=40 +PRV=50 +PRR=95 +LMIN=100 +LMAX=400"
[ -x $B/tbc ] || bash $T41/sv/build.sh $B/tbc
bud() { awk -F, -v c=$1 -v s=$2 -v l=$3 -v sl=$SLACK '$1==c && $2==s && $3==l {printf "%d %d", int($6*sl), $6}' $HERE/cycle_budget.csv; }
run() {  # run <tb> <case dir> <seed> <bfm> [+CHAIN]
  local tb=$1 c=$2 s=$3 prof=$4; shift 4; local lm=40; [ "$prof" = HARSH ] && lm=100
  set -- $(bud $(basename $c) $s $lm) "$@"; local cm=$1 ref=$2; shift 2
  local p; [ "$prof" = HARSH ] && p=$HARSH || p=$NOM
  local o; o=$(cd $T41 && vvp -n $tb +CASE=$c +SEED=$s $p +CYCMAX=$cm +CSV=$CSV "$@" 2>/dev/null | grep -E '^tb_core41 ')
  local cy; cy=$(echo "$o" | sed -n 's/.*jobs [0-9]*: \([0-9]*\) cycles.*/\1/p')
  echo "$o | budget $cm (Run 41 $ref) $([ "$cy" = "$ref" ] && echo SAME || echo DIFF)"
}
what=${1:-all}
if [ $what = pos -o $what = all ]; then
  for c in $(ls $T41/vectors/syn); do run $B/tbc vectors/syn/$c 1 NOM +CHAIN; done | tee -a $RES
  for c in syn_m0_d256_hs0 syn_m0_d256_hs1 syn_m0_d256_hs2; do run $B/tbc vectors/syn/$c 2 NOM +CHAIN; done | tee -a $RES
  for c in $(ls $T41/vectors/syn | grep shift); do run $B/tbc vectors/syn/$c 7 HARSH +CHAIN; done | tee -a $RES
  for c in $(ls -d $ROOT/work/run41/real/* 2>/dev/null); do run $B/tbc $c 7 NOM; done | tee -a $RES
fi
if [ $what = faults -o $what = all ]; then
  for f in "-Ptb_core41.FAULT=5" "-Ptb_core41.FAULT=16" "-Ptb_core41.FAULT=17" "-Ptb_core41.FAULT_CTL=15"; do
    t=$B/tbc_$(echo $f | tr -dc 'A-Z0-9_='); [ -x $t ] || bash $T41/sv/build.sh $t "$f"
    r=$(for c in syn_m1_d512_hs1 syn_m1_d512_hs3 syn_m0_d256_hs2 syn_m3_d256_hs3; do run $t vectors/syn/$c 1 NOM +CHAIN; done)
    echo "$r" | sed "s/^/[$f] /" >> $B/faults_detail.txt
    n=$(echo "$r" | grep -c ' -> FAIL'); echo "fault $f: $n of 4 runs FAIL -> $([ $n -eq 4 ] && echo DETECTED || echo CHECK)" | tee -a $RES
  done
  cp $B/faults_detail.txt $HERE/fault_detail.txt
fi
