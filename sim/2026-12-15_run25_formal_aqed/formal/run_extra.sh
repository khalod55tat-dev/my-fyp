#!/usr/bin/env bash
# run_extra.sh : the two follow-up jobs added after the first pass (AGU with bases < 2^20, planner at G = 16)
cd "$(dirname "$0")"; ./fvrun.sh fv_agu.sby main20 >> results.txt; ./fvrun.sh fv_planner.sby sac16 >> results.txt
