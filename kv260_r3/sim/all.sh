#!/usr/bin/env bash
# all.sh <case dir> <obj prefix>: every case at K=1,2,4, fixed and dynamic map; prints failures and a count
C=$1 O=$2; for k in 1 2 4; do case $k in 1) L="$C/board.list $C/k1.list $C/shapes.list"; E=_K1;; 2) L="$C/k2.list"; E=_K2;; 4) L="$C/k4.list"; E="_K[34]";; esac
 for d in 0 1; do J="$(cat $L) $(grep "$E" $C/edge.list)"; n=$(echo $J | wc -w); g=$(DYN=$d ${O}k$k/bench $C $J 2>&1 | tee /tmp/all.$k.$d | grep -c "PASS$"); echo "K=$k dyn=$d: $g of $n pass"; grep -v PASS /tmp/all.$k.$d; done; done; true
