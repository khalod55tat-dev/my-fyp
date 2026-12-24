#!/usr/bin/env bash
# run_cmp.sh <tree> <tag> : Run-36 before/after set for rtl/bs_refine.sv on the RTL of <tree> (repo root of the current
# RTL, or a worktree of 253b1d9 = Run-35 RTL). Vectors always come from this repo. One line per run, prefixed <tag>,
# appended to ../cmp_results.txt.
#   tb_refine (Run 31, block 11 alone): syn 11 cases x 3 seeds, stress 11 x 2 (harsh BFM + result ready 50 %, paced list
#     with gaps + result ready 70 %), perf (ideal ports, list period 1..25, OUT 4) for k512 / g128, rerr 2, faults 1..9 x 4
#   tb_head2 (Run 32, both passes in bs_core): 4 synthetic cases x 5 BFM settings
set -u; T=$(cd "$1" && pwd); TAG=$2; H=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$H/../../.." && pwd)
OUT=$H/../cmp_results.txt; B=$(mktemp -d)
V31=$ROOT/sim/2026-12-21_run31_vu_pass2; V32=$ROOT/sim/2026-12-22_run32_refine_core/vectors
r31() { local r; r=$(vvp -n "$@" 2>&1 | grep -E "^tb_refine|TIMEOUT" | tail -1); echo "$TAG $r" | tee -a $OUT; }
r32() { local r; r=$(vvp -n "$@" 2>&1 | grep -E "^tb_head2|TIMEOUT" | tail -1); echo "$TAG $r" | tee -a $OUT; }
bash $T/sim/2026-12-21_run31_vu_pass2/sv/build.sh $B/tbr >/dev/null
bash $T/sim/2026-12-21_run31_vu_pass2/sv/build.sh $B/tbr_o4 -Ptb_refine.OUTP=4 >/dev/null
cd $V31
SYN="vectors/syn_k512 vectors/syn_k64 vectors/syn_k5 vectors/syn_k1 vectors/syn_ties vectors/syn_zero_x vectors/syn_maxy vectors/syn_subS vectors/syn_g128 vectors/syn_g512 vectors/syn_g7"
for c in $SYN; do for s in 1 2 3; do r31 $B/tbr +CASE=$c +SEED=$s; done; done
for c in $SYN; do
  r31 $B/tbr +CASE=$c +SEED=7 +PAR=40 +PRV=50 +LMIN=100 +LMAX=400 +ZR=50
  r31 $B/tbr +CASE=$c +SEED=8 +RLP=10 +RLG=30 +ZR=70
done
for c in vectors/syn_k512 vectors/syn_g128; do
  r31 $B/tbr +CASE=$c +SEED=1 +PAR=100 +PRV=100 +LMIN=40 +LMAX=40
  for p in 1 5 10 16 20 25; do r31 $B/tbr +CASE=$c +SEED=1 +RLP=$p; done
  r31 $B/tbr_o4 +CASE=$c +SEED=1 +OUT=4
done
for p in 0 3; do r31 $B/tbr +CASE=vectors/syn_k64 +SEED=1 +RERR=$p +RERRID=17; done
for f in 1 2 3 4 5 6 7 8 9; do
  bash $T/sim/2026-12-21_run31_vu_pass2/sv/build.sh $B/tbr_f$f -Ptb_refine.FAULT=$f >/dev/null
  for c in vectors/syn_k64 vectors/syn_ties vectors/syn_subS vectors/syn_g128; do r31 $B/tbr_f$f +CASE=$c +SEED=1; done
done
bash $T/sim/2026-12-22_run32_refine_core/sv/build.sh $B/tbh2 >/dev/null
for c in syn_rf_k64 syn_rf_g16 syn_rf_k256 syn_rf_g128; do
  for s in 3 5; do r32 $B/tbh2 +CASE=$V32/$c +SEED=$s; done
  r32 $B/tbh2 +CASE=$V32/$c +SEED=7 +PAR=30 +PRV=40 +LMIN=100 +LMAX=400 +SBR=40
  r32 $B/tbh2 +CASE=$V32/$c +SEED=9 +PAR=100 +PRV=100 +LMIN=40 +LMAX=40
  r32 $B/tbh2 +CASE=$V32/$c +SEED=11 +SBR=70
done
rm -rf $B
