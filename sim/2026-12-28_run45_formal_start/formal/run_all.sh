#!/usr/bin/env bash
# run_all.sh [jobs...] : every ns_*.sby (or the ones named), 2 in parallel -> results.txt (appended)
cd $(dirname $0)
JOBS=${@:-$(ls ns_*.sby)}
printf "%s\n" $JOBS | xargs -P 2 -I{} ./fvrun.sh {} | tee -a results.txt
