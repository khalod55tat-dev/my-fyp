#!/usr/bin/env bash
# run_sv.sh <syn|stress|real|faults|ci> -> appends result lines to ../sv_results.txt (and ../cycles.csv via analyse.py)
# syn    : 7 synthetic cases + the Run-12 / Run-14 tracker vectors, back-to-back stream, ready 100 %
# stress : the same with random valid gaps 30 %, result ready 40 %, 3 seeds, o_base 100
# real   : work/run27/real_* (gen_vectors.py real), tile period from case.json (S2.0 4 418, N3.0 6 443 cycles)
# faults : planted faults 1-7, each on 4 cases (must FAIL or hang -> timeout counts as detected)
set -u; H=$(cd "$(dirname "$0")" && pwd); R=$(cd "$H/../../.." && pwd); V=$H/../vectors; W=$R/work/run27; B=${TMPDIR:-/tmp}/r27b; mkdir -p $B
OUT=$H/../sv_results.txt; MODE=$1
bash $H/build.sh $B/tb.vvp -Ptb_topk_rtl.LK=9
one() { # vvp, case dir, tag, extra args
  local d=$2; local lk=$(python3 -c "import json;print(json.load(open('$d/case.json'))['log2K'])")
  local nr=$(python3 -c "import json;print(json.load(open('$d/case.json'))['n_rows'])")
  local line; line=$(timeout ${TO:-600} vvp -n $1 +CASE=$d +LK=$lk +NROWS=$nr +TAG=$3 ${@:4} | grep -E "^(PASS|FAIL)")
  [ -z "$line" ] && line="FAIL $3 TIMEOUT ${@:4}"; echo "$line" | tee -a $OUT
}
SYN="syn_rand512 syn_asc512 syn_asc128 syn_desc128 syn_equal64 syn_ext2 syn_ext16 syn_few512"
OLD="$R/sim/2026-12-08_run12_verif_kit/vectors/topk_real $R/sim/2026-12-08_run12_verif_kit/vectors/topk_ties $R/sim/2026-12-09_run14_gumbel_blkagu/vectors/topk_gumbel_real"
oldcase() { # Run-12/14 dirs have expected.json (rows, log2K); make a case.json next to a copy
  local n=$(basename $1); mkdir -p $B/old/$n; cp $1/y.hex $1/topk.hex $B/old/$n/
  python3 -c "import json;e=json.load(open('$1/expected.json'));json.dump(dict(n_rows=e.get('rows',151936),log2K=e['log2K']),open('$B/old/$n/case.json','w'))"
  echo $B/old/$n; }
case $MODE in
  syn)    for c in $SYN; do one $B/tb.vvp $V/$c $c; done
          for o in $OLD; do d=$(oldcase $o); one $B/tb.vvp $d $(basename $o) +PERIOD=0; done ;;
  stress) for s in 1 2 3; do for c in $SYN; do one $B/tb.vvp $V/$c ${c}_s$s +GAP=30 +ORDY=40 +SEED=$s +OBASE=100; done
          d=$(oldcase $R/sim/2026-12-08_run12_verif_kit/vectors/topk_ties); one $B/tb.vvp $d topk_ties_s$s +GAP=30 +ORDY=40 +SEED=$s +OBASE=100; done ;;
  real)   for d in $W/real_*; do p=$(python3 -c "import json;print(json.load(open('$d/case.json'))['PERIOD'])")
            one $B/tb.vvp $d $(basename $d) +PERIOD=$p; done ;;
  realbb) for d in $W/real_*K512; do one $B/tb.vvp $d $(basename $d)_bb +PERIOD=0; done ;;
  faults) for F in 1 2 3 4 5 6 7; do bash $H/build.sh $B/f$F.vvp -Ptb_topk_rtl.LK=9 -Ptb_topk_rtl.FAULT=$F
            for c in syn_equal64 syn_rand512 syn_asc128 syn_ext16; do TO=120 one $B/f$F.vvp $V/$c F${F}_$c; done; done ;;
  ci)     for c in syn_equal64 syn_ext16 syn_rand512; do one $B/tb.vvp $V/$c $c +GAP=20 +ORDY=60; done ;;
esac
