#!/usr/bin/env bash
# Run 24 regression of rtl/bs_soc.sv (PicoRV32 firmware -> bs_pcpi -> bs_core) with tb_soc.sv.
# usage: bash run_sv.sh [layers|faults|all]   (results -> ../sv_results.txt, mailbox logs -> ../mb/)
#   layers: layers 13, 0, 27 at N3.0 (work/run24/L<l>_N3.0 from gen_layer.py + fw/build.sh), nominal BFM, seed 7
#   faults: FAULT_PCPI 1 (bs.wait does not wait), 2 (bs.cfg address one word off), 3 (job id not counted) on layer 13; must FAIL
cd "$(dirname "$0")"; ROOT=$(cd ../../.. && pwd); W=$ROOT/work/run24; B=$W/bin; mkdir -p $B ../mb; RES=$(pwd)/../sv_results.txt
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"
what=${1:-all}
if [ $what = layers -o $what = all ]; then
  bash build.sh $B/tb_soc
  for L in ${LAYERS:-13 0 27}; do echo $L; done | xargs -P ${NJ:-2} -I{} sh -c \
    "cd $W/L{}_N3.0 && vvp -n $B/tb_soc +CASE=. +SEED=7 $NOM +MB=$(pwd)/../mb/L{}_N3.0_seed7.txt 2>/dev/null | grep -E '^(tb_soc|record)' > $W/L{}_N3.0/result_seed7.txt"
  for L in ${LAYERS:-13 0 27}; do cat $W/L${L}_N3.0/result_seed7.txt; done | tee -a $RES
fi
if [ $what = faults -o $what = all ]; then
  for f in 1 2 3; do bash build.sh $B/tb_soc_f$f "-Ptb_soc.FAULT_PCPI=$f"; done
  for f in 1 2 3; do echo $f; done | xargs -P ${NJ:-2} -I{} sh -c \
    "cd $W/L13_N3.0 && vvp -n $B/tb_soc_f{} +CASE=. +SEED=7 $NOM +STOPERR 2>/dev/null | grep -E '^tb_soc ' > $W/fault{}.txt"
  for f in 1 2 3; do r=$(cat $W/fault$f.txt); echo "$r"; echo "pcpi fault $f: $(echo "$r" | grep -c FAIL) of 1 runs FAIL -> $(echo "$r" | grep -q FAIL && echo DETECTED || echo MISSED)"; done | tee -a $RES
fi
