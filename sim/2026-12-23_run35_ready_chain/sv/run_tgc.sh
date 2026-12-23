#!/usr/bin/env bash
# run_tgc.sh <tree> <tag> : Run-28 chain testbench (reduce stream -> bs_gumbel -> bs_topk) on the RTL of <tree>, full
# result lines (latency, tracker stalls, input stalls, exposed cycles) -> ../tgc_results.txt
set -u; T=$(cd "$1" && pwd); TAG=$2; H=$(cd "$(dirname "$0")" && pwd); OUT=$H/../tgc_results.txt; B=$(mktemp -d)
cd $T/sim/2026-12-17_run28_gumbel_rtl/sv && bash build.sh chain $B/tgc >/dev/null 2>&1
for o in 100 60 20; do for g in 0 30; do
  echo "$TAG $(vvp -n $B/tgc +CASE=../vectors/syn_g_sat +LK=6 +NROWS=4096 +GAP=$g +ORDY=$o +TAG=g_sat_o${o}_g$g | grep -E '^(PASS|FAIL) ')" | tee -a $OUT
  echo "$TAG $(vvp -n $B/tgc +CASE=../vectors/syn_g_rand +LK=9 +NROWS=20000 +GAP=$g +ORDY=$o +TAG=g_rand_o${o}_g$g | grep -E '^(PASS|FAIL) ')" | tee -a $OUT
done; done
rm -rf $B
