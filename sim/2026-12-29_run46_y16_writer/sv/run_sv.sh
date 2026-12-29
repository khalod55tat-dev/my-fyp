#!/usr/bin/env bash
# Run 46 regression: bs_core with the fp16 Y writer (tb_core46.sv, Run-12 randomised AXI BFM).
# usage: bash sv/run_sv.sh [syn|bp|harsh|real|yint|faults|cost|all]   (results -> sv_results.txt, cycles.csv)
#   syn   : 20 synthetic cases (M0 / M1 / M1 moved / M3 x hs 0..3 + 4 edge cases), Y16, 2-descriptor chain, nominal, seed 1
#   bp    : the M1 cases with scratchpad ready 70 % and 30 % (Y FIFO / credits under back-pressure), seed 3
#   harsh : the 4 moved-region cases, harsh BFM (ARREADY 40 %, RVALID 50 %, latency 100-400), seed 7
#   real  : 8 real Qwen3-0.6B cases (work/run46/real, gen_vectors.py real), Y16, one descriptor, nominal, seed 7
#   yint  : the 16 Run-41 synthetic cases in y_int mode (tb_core41) with the Run-45 RTL and with this RTL -> identical cycle lines
#   faults: bs_ywr FAULT 1..6 (FAULT_YW): each must FAIL on its target cases
#   cost  : Y16 vs y_int on the same cases with an ideal BFM (ARREADY / RVALID 100 %, latency 40): cycles added per job
cd "$(dirname "$0")/.."; HERE=$(pwd); ROOT=$(cd ../.. && pwd); B=${B:-/tmp/r46}; mkdir -p $B
RES=$HERE/sv_results.txt; CSV=$HERE/cycles.csv
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"; HARSH="+PAR=40 +PRV=50 +PRR=95 +LMIN=100 +LMAX=400"; IDEAL="+PAR=100 +PRV=100 +PRR=100 +LMIN=40 +LMAX=40"
[ -x $B/tbc ] || bash sv/build.sh $B/tbc
run() { vvp -n $B/tbc "$@" +CSV=$CSV 2>/dev/null | grep -E '^tb_core46 ' | tee -a $RES; }
what=${1:-all}
if [ $what = syn -o $what = all ]; then
  for c in $(ls vectors/syn); do run +CASE=vectors/syn/$c +SEED=1 $NOM +CHAIN +Y16; done
fi
if [ $what = bp -o $what = all ]; then
  for c in syn_m1_d512_hs0 syn_m1_d512_hs3_shift edge_sat edge_tiny; do for p in 70 30; do run +CASE=vectors/syn/$c +SEED=3 $NOM +CHAIN +Y16 +SBR=$p; done; done
fi
if [ $what = harsh -o $what = all ]; then
  for c in $(ls vectors/syn | grep shift); do run +CASE=vectors/syn/$c +SEED=7 $HARSH +CHAIN +Y16; done
fi
if [ $what = real -o $what = all ]; then
  ls -d $ROOT/work/run46/real/* | xargs -P ${NJ:-2} -I{} sh -c "vvp -n $B/tbc +CASE={} +SEED=7 $NOM +Y16 +CSV=$CSV 2>/dev/null | grep -E '^tb_core46 '" | tee -a $RES
fi
if [ $what = yint -o $what = all ]; then
  # y_int path unchanged: tb_core41 on the 16 Run-41 synthetic cases with the Run-45 RTL (git worktree of b948d57) and with
  # this RTL; cycle lines must be identical (Run 41's own sv_results.txt predates the Run-44 round-robin change)
  T41=$ROOT/sim/2026-12-26_run41_tile_height; W=$B/wt45
  [ -d $W ] || git -C $ROOT worktree add -f $W b948d57 >/dev/null 2>&1
  [ -x $B/tbc41_old ] || (cd $W/sim/2026-12-26_run41_tile_height && bash sv/build.sh $B/tbc41_old)
  [ -x $B/tbc41 ] || bash $T41/sv/build.sh $B/tbc41
  for v in old new; do t=$B/tbc41_$v; [ $v = new ] && t=$B/tbc41
    for c in $(ls $T41/vectors/syn); do vvp -n $t +CASE=$T41/vectors/syn/$c +SEED=1 $NOM +CHAIN 2>/dev/null | grep -E '^tb_core41 '; done | sort > $B/yint_$v.txt; done
  n=$(wc -l < $B/yint_new.txt); d=$(comm -3 $B/yint_old.txt $B/yint_new.txt | wc -l)
  echo "yint: $n Run-41 synthetic runs (y_int path), $(grep -c PASS $B/yint_new.txt) PASS with the Run-46 RTL, cycle lines different from the Run-45 RTL: $d" | tee -a $RES
fi
if [ $what = faults -o $what = all ]; then
  for f in "1:syn_m1_d512_hs0 syn_m0_d256_hs3" "2:edge_sat" "3:edge_sub edge_tiny edge_ssub" "4:syn_m1_d512_hs1 syn_m3_d256_hs2" "5:syn_m1_d512_hs1 syn_m0_d256_hs3" "6:syn_m1_d512_hs0 syn_m3_d256_hs1"; do
    n=${f%%:*}; cs=${f#*:}; t=$B/tbc_yw$n; [ -x $t ] || bash sv/build.sh $t "-Ptb_core46.FAULT_YW=$n"
    r=$(for c in $cs; do vvp -n $t +CASE=vectors/syn/$c +SEED=1 $NOM +CHAIN +Y16 2>/dev/null | grep -E '^tb_core46 '; done)
    k=$(echo "$r" | grep -c FAIL); m=$(echo "$r" | grep -c '^tb_core46 ')
    echo "fault FAULT_YW=$n: $k of $m runs FAIL -> $([ $k -eq $m ] && echo DETECTED || echo CHECK)" | tee -a $RES
  done
fi
if [ $what = cost -o $what = all ]; then
  for c in syn_m0_d256_hs0 syn_m1_d512_hs0 syn_m1_d512_hs3 syn_m3_d256_hs2 $(ls -d $ROOT/work/run46/real/* 2>/dev/null | grep -v gu); do
    cc=$c; [ -d $c ] || cc=vectors/syn/$c
    a=$(vvp -n $B/tbc +CASE=$cc +SEED=1 $IDEAL +Y16 2>/dev/null | grep -E '^tb_core46 ' | sed -E 's/.*: ([0-9]+) cycles.*/\1/')
    b=$(vvp -n $B/tbc +CASE=$cc +SEED=1 $IDEAL 2>/dev/null | grep -E '^tb_core46 ' | sed -E 's/.*: ([0-9]+) cycles.*/\1/')
    echo "cost $(basename $cc) y16 $a yint $b" | tee -a $RES
  done
fi
