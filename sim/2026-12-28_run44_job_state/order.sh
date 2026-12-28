#!/usr/bin/env bash
# Run 44 E1: is a job's cycle count independent of the jobs before it?  For each bench variant (variants.sh) and SEED 1 / 2,
# run the 23 synthetic cases (16 Run-41 tile-height cases, 3 Run-8, 4 Run-32 LM heads) x fast / nominal / harsh as
#   fwd   one bench process, cases in list order        rev   one process, reversed order
#   alone one process per case (the case's 3 jobs only)  rst   fwd with a hardware reset before every job (RESETJOB=1)
# with CYCOUT (per-job memory streams). Output: order/<v>_s<seed>_<seq>.txt ("<case> <timing> <cycles>").
set -u
D=$(cd "$(dirname "$0")" && pwd); R=$D/../..; B=$R/sim/2026-12-24_board_shell; O=$D/order; mkdir -p $O
V41=$R/sim/2026-12-26_run41_tile_height/vectors/syn; V8=$R/sim/2026-12-06_run8_golden_vectors/vectors; V32=$R/sim/2026-12-22_run32_refine_core/vectors
CASES="$(ls -d $V41/syn_*) $V8/syn_m1_d256 $V8/syn_m3_d256 $V8/syn_worst_d512 $V32/syn_rf_k64 $V32/syn_rf_g16 $V32/syn_rf_k256 $V32/syn_rf_g128"
REV=$(for c in $CASES; do echo $c; done | tac)
cd $R/rtl
for v in ${VARIANTS:-0 D P 2}; do X=$B/obj_shell_v$v/bench; for s in 1 2; do export SEED=$s
  CYCOUT=$O/v${v}_s${s}_fwd.txt $X cases $CASES | tail -1
  CYCOUT=$O/v${v}_s${s}_rev.txt $X cases $REV | tail -1
  [ $v = 0 ] && RESETJOB=1 CYCOUT=$O/v${v}_s${s}_rst.txt $X cases $CASES | tail -1
  : > $O/v${v}_s${s}_alone.txt; for c in $CASES; do CYCOUT=$O/tmp.txt $X cases $c > /dev/null || echo "FAIL alone $c"; cat $O/tmp.txt >> $O/v${v}_s${s}_alone.txt; done
done; done; rm -f $O/tmp.txt
