#!/usr/bin/env bash
# Board-layer regression (Verilator 5). usage: run.sh [quick]   results -> results.txt, exit 1 on any failure
# quick (CI, about 3 min with the builds): one seed. Full: 4 seeds and 20 M random descriptors.
set -u
D=$(cd "$(dirname "$0")" && pwd); R=$D/../..; M=${1:-full}; O=$D/results.txt; : > "$O"
V8=$R/sim/2026-12-06_run8_golden_vectors/vectors; V32=$R/sim/2026-12-22_run32_refine_core/vectors
for t in dcheck shell kv260; do bash "$D/build.sh" $t > "$D/build_$t.log" 2>&1 || { grep -E '^%Error|error:' "$D/build_$t.log" | head; exit 1; }; done
cd "$R/rtl"                                     # bs_gumbel_rom.hex is read from here
N=${V8}/real_L0_qkv_N30; G=$V32/syn_rf_g16; CASES="$V8/syn_m1_d256 $V8/syn_m3_d256 $V8/syn_worst_d512 $N $V8/real_L13_o_N35 $V8/real_L27_down_S25 $V32/syn_rf_k64 $G $V32/syn_rf_k256 $V32/syn_rf_g128"
V41=$R/sim/2026-12-26_run41_tile_height/vectors/syn                       # Run 43: tile height h < 1 024 (w6[27:26])
CASES="$CASES $V41/syn_m1_d512_hs1_shift $V41/syn_m0_d256_hs3 $V41/syn_m3_d256_hs2 $V41/syn_m1_d512_hs3_shift"
fail=0; run() { "$@" 2>&1 | sed "s#$R/##g" | tee -a "$O"; [ "${PIPESTATUS[0]}" = 0 ] || { fail=1; echo "FAILED: $*" | tee -a "$O"; }; }
SEEDS=1; T=1000000; [ "$M" = quick ] || { SEEDS="1 2 3 4"; T=5000000; }
for s in $SEEDS; do export SEED=$s; echo "## seed $s" | tee -a "$O"
  run "$D/obj_dcheck/dcheck" $T $s
  run "$D/obj_shell/bench" cases $CASES; run "$D/obj_shell/bench" probe; run "$D/obj_shell/bench" faults $N $G
  run "$D/obj_kv260/bench" cases $N $G; run "$D/obj_kv260/bench" probe
done
echo "## planted RTL faults (every one must be caught)" | tee -a "$O"
for i in 1 2 3 4 5 6 7 8 9; do run "$D/obj_shell/bench" inj $i $N $G; done
run "$D/obj_shell/bench" inj 10 $V41/syn_m1_d512_hs1 $G                       # Run 43: descriptor check ignores hs
echo "## cycle budget (Run 44: exact, 1.00 x cycles_ref_ci.txt, SEED 1; the job sequence no longer matters)" | tee -a "$O"
BC="$V41/syn_m0_d256_hs2 $V41/syn_m0_d256_hs3 $V41/syn_m3_d256_hs3 $V41/syn_m1_d512_hs3"
SEED=1 CYCTOL=1.0 CYCREF=$D/cycles_ref_ci.txt run "$D/obj_shell/bench" cases $BC
echo "board shell: $([ $fail = 0 ] && echo PASS || echo FAIL)" | tee -a "$O"; exit $fail
