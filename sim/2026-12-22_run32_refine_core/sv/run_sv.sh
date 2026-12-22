#!/usr/bin/env bash
# run_sv.sh <set> : Run-32 regression of the two-pass LM head in one descriptor (rtl/bs_core.sv, refine_en) with tb_head2.sv
#   syn    : 4 synthetic cases x seeds 3 / 5 (nominal BFM), harsh BFM + port-B ready 40 %, ideal BFM, port-B ready 70 %
#   bad    : 4 invalid refine descriptors / CSRs (must be rejected)
#   p2err  : SLVERR on a pass-2 read (err, irq, JOBS 1, no hang, no token word)
#   faults : FAULT_CTL 9..13 (must FAIL)
#   real   : real Qwen3-0.6B cases in work/run32 (MAXW 2^24; ~20-25 min each; run 2 jobs in parallel)
set -u; H=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$H/../../.." && pwd); V=$H/../vectors; B=$ROOT/work/run32/bin; mkdir -p $B
OUT=$H/../sv_results.txt; CSV=$H/../cycles.csv
log() { echo "$1" | tee -a $OUT; }
run() { local r; r=$(vvp -n "$@" 2>&1 | grep -E "^tb_head2|TIMEOUT" | tail -1); log "$r"; }
case $1 in
  syn)
    bash $H/build.sh $B/tbh2
    for c in syn_rf_k64 syn_rf_g16 syn_rf_k256 syn_rf_g128; do
      for s in 3 5; do run $B/tbh2 +CASE=$V/$c +SEED=$s +CSV=$CSV; done
      run $B/tbh2 +CASE=$V/$c +SEED=7 +PAR=30 +PRV=40 +LMIN=100 +LMAX=400 +SBR=40 +CSV=$CSV
      run $B/tbh2 +CASE=$V/$c +SEED=9 +PAR=100 +PRV=100 +LMIN=40 +LMAX=40 +CSV=$CSV
      run $B/tbh2 +CASE=$V/$c +SEED=11 +SBR=70 +CSV=$CSV
    done ;;
  bad)
    bash $H/build.sh $B/tbh2
    for b in 10 11 12 13; do run $B/tbh2 +CASE=$V/syn_rf_g16 +BAD=$b; done ;;
  p2err)
    bash $H/build.sh $B/tbh2
    run $B/tbh2 +CASE=$V/syn_rf_k64 +SEED=3 +P2ERR; run $B/tbh2 +CASE=$V/syn_rf_g16 +SEED=5 +P2ERR ;;
  faults)
    for f in 9 10 11 12 13; do bash $H/build.sh $B/tbh2_f$f -Ptb_head2.FAULT_CTL=$f; done
    run $B/tbh2_f9 +CASE=$V/syn_rf_k64 +SEED=3;   run $B/tbh2_f10 +CASE=$V/syn_rf_k64 +SEED=3
    run $B/tbh2_f11 +CASE=$V/syn_rf_k256 +SEED=3 +LIMIT=200000; run $B/tbh2_f12 +CASE=$V/syn_rf_g16 +SEED=3
    run $B/tbh2_f12 +CASE=$V/syn_rf_g128 +SEED=3; run $B/tbh2_f13 +CASE=$V/syn_rf_k64 +SEED=3 ;;
  real)
    [ -n "${NOBUILD:-}" ] || bash $H/build.sh $B/tbh2_big -Ptb_head2.MAXW=16777216
    shift; for c in "$@"; do
      d=$ROOT/work/run32/$c; img=$(python3 -c "import json;print(json.load(open('$d/case.json'))['ddr'])")
      run $B/tbh2_big +CASE=$d +DDR=$ROOT/$img +SEED=7 +CSV=$CSV
    done ;;
esac
