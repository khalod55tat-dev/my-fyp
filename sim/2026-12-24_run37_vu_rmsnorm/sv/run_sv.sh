#!/usr/bin/env bash
# Run 37: bs_vu_norm regression. usage (repo root): bash sim/2026-12-24_run37_vu_rmsnorm/sv/run_sv.sh [icarus|verilator] [faults]
# Builds tb_vu_norm with FAULT 0 (and 1..5 with "faults"), runs every case in vectors/, prints PASS / FAIL lines;
# exit 1 if a FAULT-0 run fails or a planted fault passes.
set -u
H=$(cd "$(dirname "$0")/.." && pwd); R=$(cd "$H/../.." && pwd); SIM=${1:-icarus}; B=${B:-$H/obj_$SIM}; mkdir -p "$B"
SRC="$H/sv/tb_vu_norm.sv $R/rtl/bs_vu_norm.sv $R/rtl/bs_refine.sv $R/rtl/bs_gumbel.sv"   # bs_fp_mul / bs_fp_add live in bs_refine.sv
FL="0"; [ "${2:-}" = faults ] && FL="0 1 2 3 4 5"
build() { # fault -> binary path
  if [ "$SIM" = icarus ]; then iverilog -g2012 -o "$B/tb_f$1" -Ptb_vu_norm.FAULT=$1 $SRC 2>&1 | grep -v "sorry:" >&2; echo "vvp -n $B/tb_f$1"
  else V=$(command -v verilator || command -v verilator-cli)
    "$V" --binary --timing -j 2 -O3 --x-assign fast --x-initial fast -Wno-fatal -Wno-lint -Wno-style --top-module tb_vu_norm \
      -GFAULT=$1 -Mdir "$B/f$1" -o tb $SRC > "$B/build_f$1.log" 2>&1 || { tail "$B/build_f$1.log" >&2; echo false; return; }; echo "$B/f$1/tb"; fi
}
bad=0
for f in $FL; do X=$(build $f)
  for c in syn_edge syn_rand1 syn_rand2 real; do
    o=$($X +DIR=$H/vectors/$c +SEED=$f 2>&1 | grep -E "^(PASS|FAIL|JOB)" | sed "s#$H/##")
    if [ "$f" = 0 ]; then echo "$o"; echo "$o" | grep -q "^PASS" || bad=1
    else echo "$o" | grep -E "^(PASS|FAIL)"; echo "$o" | grep -q "^FAIL" || bad=1; fi
  done
done
echo "bs_vu_norm regression ($SIM): $([ $bad = 0 ] && echo PASS || echo FAIL)"; exit $bad
