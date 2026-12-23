#!/usr/bin/env bash
# Run-34 regression (repo-relative; ~3-4 min per synthetic run in Icarus):
#   syn    : vectors/syn_soc (regenerated: ddr.hex / rfd.hex are not in git) x seeds 1 / 2 (nominal Run-12 BFM) + harsh BFM (seed 7)
#   faults : FAULT_CSR 5..8 (pass-2 CSR decode faults) on syn_soc (each must FAIL)
#   real   : work/run34/real_a (rejected + greedy K 512) and real_b (Gumbel K 128 T 0.7) on the Run-32 S2.0 image
#            (needs work/run32 from sim/2026-12-22_run32_refine_core/gen_vectors.py real; ~35-40 CPU-min each)
# Results append to sv_results.txt; mailbox logs to mb/.
set -u; H=$(cd "$(dirname "$0")" && pwd); D=$(cd "$H/.." && pwd); ROOT=$(cd "$D/../.." && pwd); B=$ROOT/work/run34/bin
mkdir -p $B $D/mb; OUT=$D/sv_results.txt
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"; HARSH="+PAR=50 +PRV=60 +PRR=70 +LMIN=20 +LMAX=300"
prep() { ln -sfr $ROOT/rtl/bs_gumbel_rom.hex $1/bs_gumbel_rom.hex; }
run() { local tb=$1 c=$2 tag=$3; shift 3; ( cd $c && stdbuf -oL vvp -n $tb +CASE=. +MB=$D/mb/$tag.txt "$@" 2>&1 | grep -v WARNING > $D/mb/$tag.log; grep "^tb_soc_refine " $D/mb/$tag.log | sed "s|^|$tag: |" >> $OUT ); }
syn_case() { C=$D/vectors/syn_soc; [ -f $C/ddr.hex ] || python3 $D/gen_soc_refine.py syn $C >/dev/null; [ -f $C/fw.hex ] || bash $D/fw/build.sh $C >/dev/null 2>&1; prep $C; }
case ${1:-syn} in
  syn)
    bash $H/build.sh $B/tb >/dev/null; syn_case
    run $B/tb $C syn_s1 +SEED=1 $NOM & run $B/tb $C syn_s2 +SEED=2 $NOM; wait
    run $B/tb $C syn_harsh +SEED=7 $HARSH ;;
  faults)
    syn_case
    for f in 5 6 7 8; do bash $H/build.sh $B/tbc$f "-Ptb_soc_refine.FAULT_CSR=$f" >/dev/null; done
    run $B/tbc5 $C fault_csr5 +SEED=1 $NOM & run $B/tbc6 $C fault_csr6 +SEED=1 $NOM; wait
    run $B/tbc7 $C fault_csr7 +SEED=1 $NOM & run $B/tbc8 $C fault_csr8 +SEED=1 $NOM; wait ;;
  real)
    bash $H/build.sh $B/tbr "-Ptb_soc_refine.MAXW=16777216" >/dev/null
    for c in real_a real_b; do prep $ROOT/work/run34/$c; done
    run $B/tbr $ROOT/work/run34/real_a real_a +SEED=7 +DDR=$ROOT/work/run32/img_S2/ddr.hex +PROG &
    run $B/tbr $ROOT/work/run34/real_b real_b +SEED=7 +DDR=$ROOT/work/run32/img_S2/ddr.hex +PROG; wait ;;
esac
