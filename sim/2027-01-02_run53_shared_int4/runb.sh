#!/usr/bin/env bash
# second batch: points near the quality of INT4, after the first results
cd "$(dirname "$0")"; export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 TAG=b
while pgrep -f answers53.py >/dev/null; do sleep 3; done
python3 quality53.py 0 s2:3.4 s4:3.7 o4:3.7 y4:3.0 > q0b.log 2>&1 & python3 quality53.py 1 s2:3.4 s4:3.7 o4:3.7 y4:3.0 > q1b.log 2>&1 & wait
