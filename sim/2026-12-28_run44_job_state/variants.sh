#!/usr/bin/env bash
# Run 44: build the board-shell bench from four core-RTL variants (git-ignored copies under work/run44/rtl_<v>):
#   v0   = rtl/ as of Run 43 (commit d1c3625): both round-robin pointers keep their value between jobs
#   vD   = v0 + bs_dispatch rr cleared at start        vP = v0 + bs_replay Plan RAM arbiter prr cleared at start
#   v2   = both (= rtl/ after Run 44)
# usage: variants.sh   (from anywhere) -> sim/2026-12-24_board_shell/obj_shell_v{0,D,P,2}/bench
set -eu
D=$(cd "$(dirname "$0")" && pwd); R=$D/../..; W=$R/work/run44; B=$R/sim/2026-12-24_board_shell; BASE=${BASE:-d1c3625}
for v in 0 D P 2; do
  rm -rf $W/rtl_$v; mkdir -p $W/rtl_$v
  for f in $(git -C $R ls-tree --name-only $BASE rtl/ | grep '\.sv$'); do git -C $R show $BASE:$f > $W/rtl_$v/$(basename $f); done
  if [ $v = D ] || [ $v = 2 ]; then cp $R/rtl/bs_dispatch.sv $W/rtl_$v/; fi
  if [ $v = P ] || [ $v = 2 ]; then cp $R/rtl/bs_replay.sv $W/rtl_$v/; fi
  RTLDIR=$W/rtl_$v bash $B/build.sh shell_v$v > $W/build_v$v.log 2>&1 &
done
wait; ls -la $B/obj_shell_v*/bench | awk '{print $NF}'
