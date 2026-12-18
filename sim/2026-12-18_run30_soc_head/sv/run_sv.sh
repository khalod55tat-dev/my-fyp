#!/usr/bin/env bash
# Run-30 regression (repo-relative; ~1.3 min per synthetic run in Icarus, 2 jobs in parallel):
#   syn    : vectors/syn_soc x seeds 1 / 2 / 3 (nominal Run-12 BFM) + harsh BFM (seed 7)
#   faults : FAULT_CSR 1..4 and FAULT_PCPI 1..3 on syn_soc (each must FAIL)
#   real   : work/run30/real_soc (Run-29 real S2.0 head, 79 MB image; ~45 min)
# Results append to sv_results.txt; mailbox logs to mb/.
set -u; H=$(cd "$(dirname "$0")" && pwd); D=$(cd "$H/.." && pwd); ROOT=$(cd "$D/../.." && pwd); B=$ROOT/work/run30/bin
mkdir -p $B $D/mb; OUT=$D/sv_results.txt
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"; HARSH="+PAR=50 +PRV=60 +PRR=70 +LMIN=20 +LMAX=300"
prep() { ln -sfr $ROOT/rtl/bs_gumbel_rom.hex $1/bs_gumbel_rom.hex; }
run() { local tb=$1 c=$2 tag=$3; shift 3; ( cd $c && vvp -n $tb +CASE=. +MB=$D/mb/$tag.txt "$@" 2>&1 | grep -v WARNING > $D/mb/$tag.log; grep "^tb_soc_head " $D/mb/$tag.log | sed "s|^|$tag: |" >> $OUT ); }
case ${1:-syn} in
  syn)
    bash $H/build.sh $B/tb >/dev/null; C=$D/vectors/syn_soc; prep $C
    run $B/tb $C syn_s1 +SEED=1 $NOM & run $B/tb $C syn_s2 +SEED=2 $NOM; wait
    run $B/tb $C syn_s3 +SEED=3 $NOM & run $B/tb $C syn_harsh +SEED=7 $HARSH; wait ;;
  faults)
    C=$D/vectors/syn_soc; prep $C
    for f in 1 2 3 4; do bash $H/build.sh $B/tbc$f "-Ptb_soc_head.FAULT_CSR=$f" >/dev/null; done
    for f in 1 2 3; do bash $H/build.sh $B/tbp$f "-Ptb_soc_head.FAULT_PCPI=$f" >/dev/null; done
    run $B/tbc1 $C fault_csr1 +SEED=1 $NOM & run $B/tbc2 $C fault_csr2 +SEED=1 $NOM; wait
    run $B/tbc3 $C fault_csr3 +SEED=1 $NOM & run $B/tbc4 $C fault_csr4 +SEED=1 $NOM; wait
    run $B/tbp1 $C fault_pcpi1 +SEED=1 $NOM +STOPERR & run $B/tbp2 $C fault_pcpi2 +SEED=1 $NOM +STOPERR; wait
    run $B/tbp3 $C fault_pcpi3 +SEED=1 $NOM +STOPERR ;;
  real)
    bash $H/build.sh $B/tbr "-Ptb_soc_head.MAXW=8388608" >/dev/null; C=$ROOT/work/run30/real_soc; prep $C
    run $B/tbr $C real_s2 +SEED=7 +DDR=$ROOT/work/run29/img_S2/ddr.hex +PROG ;;
esac
