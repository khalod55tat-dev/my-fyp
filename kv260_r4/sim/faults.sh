#!/usr/bin/env bash
# faults.sh <cases> <work dir>: bugs planted in the read controls; each must be found in at least one control -> faults.txt
cd "$(dirname "$0")"; W=$1 T=$2; : > faults.txt; miss=0
t() { rm -rf $T/f; mkdir -p $T/f; cp ../rtl/*.sv $T/f/; f=$T/f/$2; cp $f $f.o; sed -i "$3" $f; cmp -s $f $f.o && { echo "$1: pattern not found"; miss=1; return; }; rm $f.o; RTL=$T/f bash build.sh r3 1 $T/fo || { miss=1; return; }; h=""
  for c in 0 1 2; do LAT=30 MODE=7 CTL=$c $T/fo/bench $W edge05_K1:reuse edge20_K1:reuse edge06_K1 down0_27:reuse qkv0_4 >/dev/null 2>&1 || h="$h $c"; done; echo "$1: found in control$h" | tee -a faults.txt; [ -n "$h" ] || { miss=1; echo "  MISSED" | tee -a faults.txt; }; }
t "extra planes are computed too" bs_slice.sv 's/> {1.b0, s2_p} ? s2_q/> 3'"'"'d0 ? s2_q/'
t "control 1 ignored" bs_slice.sv "s/(ctl\[0\] ? 3'd0 :/(1'b0 ? 3'd0 :/"
t "control 2 skips empty columns" bs_slice.sv "s/need1\[c\] = ctl\[1\];/need1[c] = 0;/"
t "control 2 skips empty groups" bs_core.sv 's/any=ctl\[1\];/any=0;/'
t "control bits swapped" bs_core.sv "s/2'd0 : wd\[4:3\];/2'd0 : {wd[3],wd[4]};/"
exit $miss
