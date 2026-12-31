#!/usr/bin/env bash
# faults.sh <case dir> <work dir>: break the RTL in one place at a time; the tests must notice every one
C=$1 W=$2; export MAXC=300000 FIRST=1; H=$(cd "$(dirname "$0")" && pwd); miss=0; n=0
try(){ rm -f "$W"/m/rtl/*; mkdir -p "$W/m/rtl" "$W/m/sim"; cp "$H"/../rtl/*.sv "$W/m/rtl"; cp "$H/bench.cpp" "$H/build.sh" "$W/m/sim"
 sed -i "$2" "$W/m/rtl/$1"; cmp -s "$W/m/rtl/$1" "$H/../rtl/$1" && { echo "NOT APPLIED $1 $2"; miss=$((miss+1)); return; }
 bash "$W/m/sim/build.sh" r3 1 "$W/m/obj" >/dev/null 2>&1 || { echo "does not build: $2"; return; }; n=$((n+1))
 J="plainD4_x2_base plain27_x2_map plain33_x1_map $(grep _K1 $C/edge.list)"
 if LAT=20 STALL=20 "$W/m/obj/bench" "$C" $J >/dev/null 2>&1 && OFF=3968 AWSLOW=40 "$W/m/obj/bench" "$C" $J >/dev/null 2>&1 && CTL=1 "$W/m/obj/bench" "$C" plain27_x2_map edge05_K1 edge11_K1 >/dev/null 2>&1 && CTL=2 "$W/m/obj/bench" "$C" plain27_x2_map edge05_K1 edge11_K1 >/dev/null 2>&1; then echo "MISSED: $1 $2"; miss=$((miss+1)); fi; }
try bs_select.sv "s/left > 14'(pre4\[c\])/left >= 14'(pre4[c])/"
try bs_select.sv "s/14'd4147/14'd4148/"
try bs_select.sv "s/b == thr + 5'd9/b == thr + 5'd8/"
try bs_select.sv "s/lines == 1 || ptr.*/lines == 1;/"
try bs_deal.sv "s/live\[low\] <= 1'b0/live[low] <= live[low]/"
try bs_deal.sv "s/rest == 0; g_empty/rest != 0; g_empty/"
try bs_deal.sv "s/live <= again/live <= '0/"
try bs_slice.sv "s/!busy\[fb\];/1'b1;/"
try bs_slice.sv "s/old <= r1_f ? 24'd0/old <= 1'b0 ? 24'd0/"
try bs_slice.sv "s/(v1 - corr) >>> 1/v1 >>> 1/"
try bs_slice.sv "s/d4_f ? 37'd0/1'b0 ? 37'd0/"
try bs_slice.sv "s/s2_p == 2'd1, s2_p == 2'd2/s2_p == 2'd2, s2_p == 2'd1/"
try bs_slice.sv "s/d_empty ? 8'd0/1'b0 ? 8'd0/"
try bs_writer.sv "s/6'd32;/6'd63;/"
try bs_writer.sv "s/(w_ok != 0)/1'b1/"
try bs_slice.sv "s/ctl\[0\] ? 3'd0/1'b0 ? 3'd0/"
try bs_slice.sv "s/|= ctl\[1\] ||/|=/"
try bs_core.sv "s/any=ctl\[1\];/any=0;/"
try bs_port.sv "s/cnt != CW'(OUT)/1'b1/"
echo "$n faults planted, $miss missed"
