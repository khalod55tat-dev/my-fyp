#!/usr/bin/env bash
# run_all.sh : every Run-25 formal job, 2 in parallel (2 CPUs); results -> results.txt (one RESULT line per job)
cd "$(dirname "$0")"
JOBS="fv_planner.sby:f1 fv_planner.sby:f2 fv_planner.sby:f3 fv_planner.sby:bp_pre fv_dispatch.sby:pre fv_dispatch.sby:f5
fv_agu.sby:f1 fv_agu.sby:f2 fv_agu.sby:f3 fv_planner.sby:sac fv_dispatch.sby:main fv_agu.sby:main fv_planner.sby:bp fv_planner.sby:fc"
echo "$JOBS" | tr ' ' '\n' | grep . | xargs -P 2 -I{} bash -c 'j={}; ./fvrun.sh ${j%%:*} ${j##*:}' | tee results.txt
