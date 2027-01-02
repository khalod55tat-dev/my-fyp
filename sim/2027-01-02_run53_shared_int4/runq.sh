#!/usr/bin/env bash
# runs both halves of the quality study as soon as the codes are there (one thread each)
cd "$(dirname "$0")"; export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1; V="i4 d4 d3 s4:3.0 s4:3.4 s4:4.0 m4:3.4 s2:3.0 x4:3.0 x4:2.6 w4:3.0 x2:2.6 x1:2.6 y4:3.4"
while [ ! -f ../../work/run53/13.down.npz ]; do sleep 2; done; sleep 3; python3 quality53.py 0 $V > q0.log 2>&1 &
while [ ! -f ../../work/run53/27.down.npz ]; do sleep 2; done; sleep 3; python3 quality53.py 1 $V > q1.log 2>&1 &
wait
