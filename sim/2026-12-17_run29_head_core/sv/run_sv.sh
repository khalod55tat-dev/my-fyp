#!/usr/bin/env bash
# run_sv.sh <set> : Run-29 regression of the LM-head path in rtl/bs_core.sv with tb_head.sv
#   syn    : 4 synthetic cases x seeds 3 / 5 (nominal BFM), harsh BFM + port-B ready 40 %, +PREWAIT
#   bad    : 9 invalid head descriptors (must be rejected)
#   faults : FAULT_CTL 4..8 on the cases that expose them (must FAIL)
#   real   : the real Qwen3-0.6B head cases in work/run29 (MAXW 2^24: the N3.0 image is 157 MB; ~10-20 min each; 2 jobs in parallel)
set -u; H=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$H/../../.." && pwd); V=$H/../vectors; B=$ROOT/work/run29/bin; mkdir -p $B
OUT=$H/../sv_results.txt; CSV=$H/../cycles.csv
log() { echo "$1" | tee -a $OUT; }
run() { local r; r=$(vvp -n "$@" 2>&1 | grep -E "^tb_head|TIMEOUT" | tail -1); log "$r"; }
case $1 in
  syn)
    bash $H/build.sh $B/tbh
    for c in syn_s2_k64 syn_s2_g16 syn_n3_k128 syn_n3_g32; do
      for s in 3 5; do run $B/tbh +CASE=$V/$c +SEED=$s +CSV=$CSV; done
      run $B/tbh +CASE=$V/$c +SEED=7 +PAR=30 +PRV=40 +LMIN=100 +LMAX=400 +SBR=40 +CSV=$CSV
      run $B/tbh +CASE=$V/$c +SEED=9 +SBR=70 +PREWAIT +CSV=$CSV
    done ;;
  bad)
    bash $H/build.sh $B/tbh
    for b in 1 2 3 4 5 6 7 8 9; do run $B/tbh +CASE=$V/syn_s2_g16 +BAD=$b; done ;;
  faults)
    for f in 4 5 6 7 8; do bash $H/build.sh $B/tbh_f$f -Ptb_head.FAULT_CTL=$f; done
    run $B/tbh_f4 +CASE=$V/syn_s2_g16 +SEED=3; run $B/tbh_f4 +CASE=$V/syn_n3_g32 +SEED=3
    run $B/tbh_f5 +CASE=$V/syn_s2_k64 +SEED=3; run $B/tbh_f5 +CASE=$V/syn_n3_g32 +SEED=3
    run $B/tbh_f6 +CASE=$V/syn_s2_k64 +SEED=3; run $B/tbh_f6 +CASE=$V/syn_n3_k128 +SEED=3
    run $B/tbh_f7 +CASE=$V/syn_s2_g16 +SEED=3; run $B/tbh_f7 +CASE=$V/syn_n3_g32 +SEED=3
    run $B/tbh_f8 +CASE=$V/syn_s2_k64 +SEED=3; run $B/tbh_f8 +CASE=$V/syn_s2_g16 +SEED=3 ;;
  real)
    bash $H/build.sh $B/tbh_big -Ptb_head.MAXW=16777216
    shift; for c in "$@"; do
      d=$ROOT/work/run29/$c; img=$(python3 -c "import json;print(json.load(open('$d/case.json'))['ddr'])")
      run $B/tbh_big +CASE=$d +DDR=$ROOT/$img +SEED=7 +CSV=$CSV
    done ;;
esac
