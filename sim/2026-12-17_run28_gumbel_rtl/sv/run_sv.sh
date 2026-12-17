#!/usr/bin/env bash
# run_sv.sh <lane|syn|stress|real|faults|ci> -> appends result lines to ../sv_results.txt
# lane   : tb_gnu_lane on the Run-14 vectors: 1 024 Speck vectors, gnu_real (16 384 real rows), gnu_edge (4 096 rows)
#          with no stall and with 30 % stall / 20 % bubbles (3 seeds)
# syn    : tb_gumbel_rtl on vectors/syn_* and r14_gnu_real, back-to-back stream, result ready 100 %
# stress : the same with valid gaps 30 %, tracker result ready 40 %, 3 seeds
# real   : work/run28/real_* (gen_vectors.py real), tile period 4 418 cycles (S2.0)
# faults : bs_gumbel FAULT 1-7: lane test (1-5) and chain test (6-7, and 1-5 on two chain cases); must FAIL
# ci     : short profile for scripts/ci_sv.sh
set -u; H=$(cd "$(dirname "$0")" && pwd); R=$(cd "$H/../../.." && pwd); V=$H/../vectors; W=$R/work/run28; B=${TMPDIR:-/tmp}/r28b; mkdir -p $B
V14=$R/sim/2026-12-09_run14_gumbel_blkagu/vectors
OUT=${OUT:-$H/../sv_results.txt}; MODE=$1
lane() { local line; line=$(timeout ${TO:-600} vvp -n $1 ${@:3} | grep -E "^tb_gnu_lane: " | tr '\n' ' ')
  [ -z "$line" ] && line="tb_gnu_lane: TIMEOUT FAIL"; echo "LANE $2 $line" | tee -a $OUT; }
one() { # vvp, case dir, tag, extra args
  local d=$2; local lk=$(python3 -c "import json;print(json.load(open('$d/case.json'))['log2K'])")
  local nr=$(python3 -c "import json;print(json.load(open('$d/case.json'))['n_rows'])")
  local line; line=$(timeout ${TO:-900} vvp -n $1 +CASE=$d +LK=$lk +NROWS=$nr +TAG=$3 ${@:4} | grep -E "^(PASS|FAIL)")
  [ -z "$line" ] && line="FAIL $3 TIMEOUT ${@:4}"; echo "$line" | tee -a $OUT
}
SYN="syn_g_rand syn_g_sat syn_g_gsh0 syn_g_bypass r14_gnu_real"
case $MODE in
  lane)   bash $H/build.sh lane $B/lane.vvp
          lane $B/lane.vvp speck +SPECK=$V14/gnu_speck/speck.hex
          lane $B/lane.vvp real_s0 +CASE=$V14/gnu_real; lane $B/lane.vvp edge_s0 +CASE=$V14/gnu_edge
          for s in 1 2 3; do lane $B/lane.vvp real_stall_s$s +CASE=$V14/gnu_real +STALL=30 +GAP=20 +SEED=$s
                             lane $B/lane.vvp edge_stall_s$s +CASE=$V14/gnu_edge +STALL=30 +GAP=20 +SEED=$s; done ;;
  syn)    bash $H/build.sh chain $B/chain.vvp
          for c in $SYN; do one $B/chain.vvp $V/$c $c; done ;;
  stress) bash $H/build.sh chain $B/chain.vvp
          for s in 1 2 3; do for c in $SYN; do one $B/chain.vvp $V/$c ${c}_s$s +GAP=30 +ORDY=40 +SEED=$s; done; done ;;
  real)   bash $H/build.sh chain $B/chain.vvp
          for d in $W/real_*; do one $B/chain.vvp $d $(basename $d) +PERIOD=4418; done ;;
  faults) for F in 1 2 3 4 5; do bash $H/build.sh lane $B/lf$F.vvp -Ptb_gnu_lane.FAULT=$F
            TO=120 lane $B/lf$F.vvp F${F}_speck +SPECK=$V14/gnu_speck/speck.hex; TO=120 lane $B/lf$F.vvp F${F}_edge +CASE=$V14/gnu_edge; done
          for F in 1 2 3 4 5 6 7; do bash $H/build.sh chain $B/cf$F.vvp -Ptb_gumbel_rtl.FAULT=$F
            for c in syn_g_sat r14_gnu_real; do TO=300 one $B/cf$F.vvp $V/$c F${F}_$c +ORDY=60; done; done ;;
  ci)     bash $H/build.sh lane $B/lane.vvp; bash $H/build.sh chain $B/chain.vvp
          lane $B/lane.vvp speck_edge +SPECK=$V14/gnu_speck/speck.hex +CASE=$V14/gnu_edge +STALL=30 +GAP=20
          for c in syn_g_sat syn_g_gsh0; do one $B/chain.vvp $V/$c $c +GAP=20 +ORDY=60; done ;;
esac
