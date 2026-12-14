#!/usr/bin/env bash
# Run 22 regression of rtl/bs_core.sv (control FSM + descriptor fetch + front-end + planner + engine) with tb_core.sv.
# usage: bash run_core.sh [base|real|faults|all]   (results -> ../core_results.txt, ../core_cycles.csv)
#   base  : 7 Run-8 cases with a 2-descriptor chain (+CHAIN), 4 relocated synthetic cases (+CHAIN), 3 STREAM cases; seed 1
#   real  : 48 real Qwen3-0.6B matrix runs + 3 relocated real (work/run20), one descriptor each, nominal BFM, seed 7
#   faults: FAULT_CTL 1 (x RAM address stuck), 2 (y address without the tile offset), 3 (chain ignored); must FAIL
cd "$(dirname "$0")"; ROOT=$(cd ../../.. && pwd); R8=$ROOT/sim/2026-12-06_run8_golden_vectors/vectors
R12=$ROOT/sim/2026-12-08_run12_verif_kit; V=$ROOT/sim/2026-12-12_run20_rtl_replay/vectors; W=$ROOT/work/run20
B=${B:-/tmp/run22_core}; mkdir -p $B; RES=../core_results.txt; CSV=$(pwd)/../core_cycles.csv
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"
[ -x $B/tbc ] || bash build_core.sh $B/tbc
run() { vvp -n $B/tbc "$@" +CSV=$CSV 2>/dev/null | grep -E '^tb_core ' | tee -a $RES; }
what=${1:-all}
if [ $what = base -o $what = all ]; then
  for c in $(ls $V/run8); do run +CASE=$R8/$c +EXP=$V/run8/$c +SEED=1 $NOM +CHAIN; done
  for c in $(ls $V/shift); do run +CASE=$V/shift/$c +SEED=1 $NOM +CHAIN; done
  for c in stream_syn stream_realK stream_long; do run +STREAM=$R12/vectors/$c +SEED=1 +PAR=100 +PRV=100 +LMIN=40 +LMAX=160; done
fi
if [ $what = real -o $what = all ]; then
  { for c in $(ls $W/real); do echo $W/real/$c; done; for c in $(ls $W/real_shift); do echo $W/real_shift/$c; done; } > $B/real_list
  cat $B/real_list | xargs -P ${NJ:-1} -I{} sh -c "vvp -n $B/tbc +CASE={} +SEED=7 $NOM +CSV=$CSV 2>/dev/null | grep -E '^tb_core '" | tee -a $RES
fi
if [ $what = faults -o $what = all ]; then
  for f in 1 2 3; do
    bash build_core.sh $B/tbc_c$f "-Ptb_core.FAULT_CTL=$f"
    r=$( { vvp -n $B/tbc_c$f +CASE=$R8/real_L0_qkv_N30 +EXP=$V/run8/real_L0_qkv_N30 +SEED=1 $NOM +CHAIN 2>/dev/null;
           vvp -n $B/tbc_c$f +CASE=$R8/syn_m1_d256 +EXP=$V/run8/syn_m1_d256 +SEED=1 $NOM +CHAIN 2>/dev/null; } | grep -E '^tb_core ' )
    n=$(echo "$r" | grep -c FAIL); echo "core fault $f: $n of $(echo "$r" | grep -c '^tb_core ') runs FAIL -> $([ $n -gt 0 ] && echo DETECTED || echo MISSED)" | tee -a $RES
  done
fi
