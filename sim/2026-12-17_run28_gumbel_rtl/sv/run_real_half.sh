#!/usr/bin/env bash
# run_real_half.sh <0|1>: half of the real cases (alternate dirs), for 2 parallel Icarus jobs; same lines as run_sv.sh real
set -u; H=$(cd "$(dirname "$0")" && pwd); R=$(cd "$H/../../.." && pwd); W=$R/work/run28; B=${TMPDIR:-/tmp}/r28h$1; mkdir -p $B
bash $H/build.sh chain $B/chain.vvp; i=0
for d in $W/real_*; do
  if [ $((i % 2)) -eq $1 ]; then
    lk=$(python3 -c "import json;print(json.load(open('$d/case.json'))['log2K'])"); nr=$(python3 -c "import json;print(json.load(open('$d/case.json'))['n_rows'])")
    line=$(timeout 3000 vvp -n $B/chain.vvp +CASE=$d +LK=$lk +NROWS=$nr +TAG=$(basename $d) +PERIOD=4418 | grep -E "^(PASS|FAIL)")
    [ -z "$line" ] && line="FAIL $(basename $d) TIMEOUT"; echo "$line"
  fi; i=$((i + 1))
done
