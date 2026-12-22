#!/usr/bin/env bash
# Run 33: scratchpad-bounds check (review finding 6), failing test first.
#   bash run_bounds.sh pre   -> Run-32 RTL (git show 328cb23:rtl/...), BAD 9 / 10 must FAIL (descriptor runs and wraps)
#   bash run_bounds.sh post  -> current RTL: BAD 9 / 10 / 11 PASS (rejected), FAULT_CTL 14 makes them FAIL, + regression
set -u; H=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd $H/../.. && pwd); T=$ROOT/sim/2026-12-14_run23_astra_port/sv
R8=$ROOT/sim/2026-12-06_run8_golden_vectors/vectors; R20=$ROOT/sim/2026-12-12_run20_rtl_replay/vectors
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"; B=${WORK:-/tmp/run33b}; mkdir -p $B
C1="+CASE=$R8/syn_m1_d256 +EXP=$R20/run8/syn_m1_d256 +SEED=3 $NOM"; C4="+CASE=$R8/real_L0_qkv_N30 +EXP=$R20/run8/real_L0_qkv_N30 +SEED=3 $NOM"
if [ "${1:-post}" = pre ]; then
  P=$B/rtl32; mkdir -p $P; for f in $(cd $ROOT/rtl && ls *.sv *.hex); do git -C $ROOT show 328cb23:rtl/$f > $P/$f; done
  bash $T/build23.sh $B/pre "-DA23 -DA23R" $P >/dev/null
  for b in 9 10; do vvp -n $B/pre $C1 +BAD=$b | grep '^tb_core23\|^BAD' | head -4 | sed "s/^/pre BAD $b: /"; done
  exit 0
fi
bash $T/build23.sh $B/post "-DA23 -DA23R -DA33" >/dev/null; bash $T/build23.sh $B/post8k "-DA23 -DA23R -DA33 -Ptb_core23.SPY=8192" >/dev/null
bash $T/build23.sh $B/post_f14 "-DA23 -DA23R -DA33 -Ptb_core23.FAULT_CTL=14" >/dev/null
for b in 9 10; do vvp -n $B/post $C1 +BAD=$b | grep '^tb_core23' | sed "s/^/post BAD $b: /"; vvp -n $B/post_f14 $C1 +BAD=$b | grep '^tb_core23' | sed "s/^/F14 BAD $b: /"; done
vvp -n $B/post8k $C1 +BAD=11 | grep '^tb_core23' | sed "s/^/post8k BAD 11: /"
vvp -n $B/post $C1 +BAD=11 | grep '^tb_core23' | sed "s/^/post(64k) BAD 11 (must run, y at 0x1E00 is legal in 64 Ki): /"
# positives at the edge: 4-tile qkv at y_dst 0 with SPY 8192 (chain y_dst 0x8000 would exceed 8 Ki -> single run)
vvp -n $B/post8k $C4 | grep '^tb_core23' | sed "s/^/post8k qkv 4 tiles: /"
vvp -n $B/post $C4 +CHAIN | grep '^tb_core23' | sed "s/^/post qkv chain: /"
