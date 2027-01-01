#!/usr/bin/env bash
# run.sh <cases> <obj dir>: every case in 3 read controls, 4 settings of bits 2:0 and 4 memories, each followed by the same job with reused weights -> regression.txt
cd "$(dirname "$0")"; W=$1 B=$2/bench; O=regression.txt; : > $O; rm -f $O.err; L=""; for n in $(cat $W/edge.list $W/real.list); do L="$L $n:reuse"; done; bad=0
for m in "LAT=30 BLAT=30" "LAT=0" "LAT=80 STALL=40 SEED=5" "LAT=30 BLAT=30 DDR=2.5 OFF=128"; do for mode in 7 5 1 0; do for c in 0 1 2; do
  n=$(env $m MODE=$mode CTL=$c $B $W $L 2>>$O.err | grep -c ',PASS$'); w=$(( $(echo $L | wc -w) * 2 )); echo "$m MODE=$mode CTL=$c: $n of $w runs bit-exact in depths, bytes and y" | tee -a $O; [ $n = $w ] || bad=1; done; done; done
[ -s $O.err ] && head $O.err || rm -f $O.err; exit $bad
