#!/usr/bin/env bash
# run_faults.sh : Run-36 planted faults of the pipelined stage B (rtl/bs_refine.sv) in tb_refine, plus positive controls
# at the same settings; one line per run appended to ../fault_results.txt.
#   FAULT 10 credit check off: must FAIL under heavy result back-pressure (+ZR=3)
#   FAULT 11 g delay line one cycle short: expected NOT observable (stage A holds each row's operands >= 9 cycles)
set -u; H=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$H/../../.." && pwd); OUT=$H/../fault_results.txt; B=$(mktemp -d)
S=$ROOT/sim/2026-12-21_run31_vu_pass2; cd $S
for f in 0 10 11; do bash sv/build.sh $B/f$f -Ptb_refine.FAULT=$f >/dev/null; done
r() { local r; r=$(vvp -n "$@" 2>&1 | grep -E "^tb_refine|TIMEOUT" | tail -1); echo "$r" | tee -a $OUT; }
for f in 0 10; do for c in syn_k512 syn_g128 syn_k64; do r $B/f$f +CASE=vectors/$c +SEED=1 +ZR=3; done; done
for f in 0 11; do for c in syn_g128 syn_g512 syn_g7; do r $B/f$f +CASE=vectors/$c +SEED=1; r $B/f$f +CASE=vectors/$c +SEED=7 +PAR=40 +PRV=50 +LMIN=100 +LMAX=400 +ZR=50; done; done
rm -rf $B
