#!/usr/bin/env bash
# Run 41 follow-up: AGU next-entry prefetch (Run-22 PF option, rejected at h = 1024) at small tile heights.
# PF 0 / 1 / 2 on the real L13 o case at h 1024 .. 128 and on L0 qkv at h 128, nominal BFM, seed 7 -> pf_results.txt, cycles.csv
cd "$(dirname "$0")/.."; HERE=$(pwd); ROOT=$(cd ../.. && pwd); B=${B:-/tmp/r41}
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"
for p in 1 2; do [ -x $B/tbc_pf$p ] || bash sv/build.sh $B/tbc_pf$p "-Ptb_core41.PFP=$p"; done
for c in en.13.o.t1.N3.0.hs0 en.13.o.t1.N3.0.hs1 en.13.o.t1.N3.0.hs2 en.13.o.t1.N3.0.hs3 en.0.qkv.t1.N3.0.hs3; do
  for p in 1 2; do echo $ROOT/work/run41/real/$c $p; done
done | xargs -P ${NJ:-1} -n 2 sh -c "vvp -n $B/tbc_pf\$1 +CASE=\$0 +SEED=7 $NOM +CSV=$HERE/cycles.csv 2>/dev/null | grep -E '^tb_core41 '" | tee -a $HERE/pf_results.txt
