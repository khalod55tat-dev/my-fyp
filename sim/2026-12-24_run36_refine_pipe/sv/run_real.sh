#!/usr/bin/env bash
# run_real.sh <case> : one real Qwen3-0.6B LM head (work/run32/<case>, from the Run-32 gen_vectors.py real) through tb_head2
# with the current RTL (Run 36), tb defaults (seed 7, nominal BFM), MAXW 2^24; appends the result line to ../real_results.txt.
# Build once first: bash sim/2026-12-22_run32_refine_core/sv/build.sh work/run36/tbh2_big -Ptb_head2.MAXW=16777216
set -u; H=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$H/../../.." && pwd); c=$1; d=$ROOT/work/run32/$c
img=$(python3 -c "import json;print(json.load(open('$d/case.json'))['ddr'])")
r=$(stdbuf -oL vvp -n $ROOT/work/run36/tbh2_big +CASE=$d +DDR=$ROOT/$img +SEED=7 2>&1 | grep -E "^tb_head2|TIMEOUT" | tail -1)
echo "$c | $r" | tee -a $H/../real_results.txt
