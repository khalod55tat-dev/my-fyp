#!/usr/bin/env bash
# Run 41 follow-up: outstanding reads per HP port (OUT 16 = A3 / HP issuing limit, 32, 64) on the real L13 o case at
# h 1024 / 256 / 128 and L0 qkv at h 128 (the BFM flags every read beyond 16 outstanding, so these runs report FAIL;
# the script counts result / counter errors separately), nominal BFM (latency 40-160), seed 7 -> out_results.txt (+ cycles.csv with the PF column = 0)
cd "$(dirname "$0")/.."; HERE=$(pwd); ROOT=$(cd ../.. && pwd); B=${B:-/tmp/r41}
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"
for o in 32 64; do [ -x $B/tbc_out$o ] || bash sv/build.sh $B/tbc_out$o "-Ptb_core41.OUTP=$o"; done
for c in en.13.o.t1.N3.0.hs0 en.13.o.t1.N3.0.hs2 en.13.o.t1.N3.0.hs3 en.0.qkv.t1.N3.0.hs3; do for o in 32 64; do
  full=$(vvp -n $B/tbc_out$o +CASE=$ROOT/work/run41/real/$c +SEED=7 $NOM 2>/dev/null)
  ny=$(echo "$full" | grep -cE '^(y\[|y row|BEATS|AXI_TXN|JOBS|TIMEOUT|plan entry|tier col)'); nb=$(echo "$full" | grep -c 'more than 16 outstanding')
  echo "OUT $o result/counter errors $ny, BFM >16-outstanding flags $nb (expected: the BFM enforces the HP limit) | $(echo "$full" | grep -E '^tb_core41 ')" | tee -a $HERE/out_results.txt
done; done
