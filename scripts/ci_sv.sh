#!/usr/bin/env bash
# Short SystemVerilog regression for CI (Run 14; BACKLOG "testbench left-overs", CGRA4ML-style CI).
# Runs a quick profile of the Run-8, Run-12, Run-14, Run-15, Run-16 testbenches and the Run-19 RTL front-end + planner in Icarus Verilog 12 and exits non-zero if any positive
# case does not PASS or any planted fault does not FAIL.  usage (repo root): bash scripts/ci_sv.sh   (~2 min)
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd); B=$(mktemp -d); OUT=$ROOT/ci_sv_results.txt; : > $OUT
R8=$ROOT/sim/2026-12-06_run8_golden_vectors; R12=$ROOT/sim/2026-12-08_run12_verif_kit; R14=$ROOT/sim/2026-12-09_run14_gumbel_blkagu
pos() { "$@" 2>/dev/null | grep -E '^tb_[a-z0-9_]+[: ]' | grep -v '^tb_vu_step' | grep -v 'finish called' | sed 's/^/POS /' | tee -a $OUT; }
neg() { "$@" 2>/dev/null | grep -E '^tb_[a-z0-9_]+[: ]' | grep -v '^tb_vu_step' | grep -v 'finish called' | tail -n1 | sed 's/^/NEG /' | tee -a $OUT; }
cd $R8/sv && iverilog -g2012 -o $B/tb_lane bs_ref_pkg.sv tb_lane.sv && iverilog -g2012 -o $B/tb_frontend bs_ref_pkg.sv tb_frontend.sv \
  && iverilog -g2012 -o $B/tb_engine bs_ref_pkg.sv tb_engine.sv || exit 2
pos vvp -n $B/tb_lane +VEC=../vectors; pos vvp -n $B/tb_frontend +VEC=../vectors; pos vvp -n $B/tb_engine +CASE=../vectors/syn_m1_d256
cd $R12/sv && iverilog -g2012 -o $B/tb_engine_axi bs_ref_pkg.sv tb_engine_axi.sv && iverilog -g2012 -o $B/tb_stream_axi tb_stream_axi.sv \
  && iverilog -g2012 -o $B/tb_topk tb_topk.sv || exit 2
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"; HARSH="+PAR=50 +PRV=60 +PRR=70 +LMIN=20 +LMAX=300"
pos vvp -n $B/tb_engine_axi +CASE=$R8/vectors/syn_m1_d256 +AX=../vectors/engine_axi16/syn_m1_d256 +SEED=1 $NOM
pos vvp -n $B/tb_engine_axi +CASE=$R8/vectors/syn_m1_d256 +AX=../vectors/engine_axi16/syn_m1_d256 +SEED=2 $HARSH
neg vvp -n $B/tb_engine_axi +CASE=$R8/vectors/syn_m1_d256 +AX=../vectors/engine_axi16/syn_m1_d256 +SEED=3 +FAULT=2
pos vvp -n $B/tb_stream_axi +CASE=../vectors/stream_syn +SEED=1 $HARSH
pos vvp -n $B/tb_topk +CASE=../vectors/topk_ties +K=16; neg vvp -n $B/tb_topk +CASE=../vectors/topk_ties +K=16 +FAULT=1
cd $R14/sv && iverilog -g2012 -o $B/tb_gumbel tb_gumbel.sv && iverilog -g2012 -o $B/tb_blkagu tb_blkagu.sv || exit 2
pos vvp -n $B/tb_gumbel +CASE=../vectors/gnu_real +SPECK=../vectors/gnu_speck/speck.hex; pos vvp -n $B/tb_gumbel +CASE=../vectors/gnu_edge
pos vvp -n $B/tb_topk +CASE=../vectors/topk_gumbel_real +K=32
pos vvp -n $B/tb_blkagu +CASE=../vectors/blk_syn +DDR; pos vvp -n $B/tb_blkagu +CASE=../vectors/blk_real
for f in 1 2 3 4; do neg vvp -n $B/tb_gumbel +CASE=../vectors/gnu_edge +FAULT=$f; neg vvp -n $B/tb_blkagu +CASE=../vectors/blk_syn +DDR +FAULT=$f; done
R15=$ROOT/sim/2026-12-10_run15_vu_formats
cd $R15/sv && iverilog -g2012 -o $B/tb_vu tb_vu.sv || exit 2
pos vvp -n $B/tb_vu +CASE=../vectors/token_L13_p299 +SFU=../vectors/sfu +KSM=1
for f in 1 3; do neg vvp -n $B/tb_vu +CASE=../vectors/token_L13_p299 +SFU=../vectors/sfu +KSM=1 +FAULT=$f; done
R16=$ROOT/sim/2026-12-10_run16_whole_token                     # Run 16: whole-token case (layers 0 / 27 + LM head)
cd $R16/sv && iverilog -g2012 -Ptb_vu.P=4 -o $B/tb_vu4 $R15/sv/tb_vu.sv || exit 2
for l in 0 27; do pos vvp -n $B/tb_vu4 +CASE=../vectors/tokA_L${l}_p4 +SFU=$R15/vectors/sfu +KSM=1; done
pos vvp -n $B/tb_topk +CASE=../vectors/tokA_head +K=128 +MODE=u; pos vvp -n $B/tb_vu4 +HEAD=../vectors/tokA_head +SFU=$R15/vectors/sfu
neg vvp -n $B/tb_vu4 +HEAD=../vectors/tokA_head +SFU=$R15/vectors/sfu +FAULT=6
R19=$ROOT/sim/2026-12-12_run19_rtl_frontend                  # Run 19: first RTL blocks (rtl/bs_frontend.sv + rtl/bs_planner.sv)
cd $R19/sv && iverilog -g2012 -o $B/tb_fe_plan $ROOT/rtl/bs_frontend.sv $ROOT/rtl/bs_planner.sv tb_fe_plan.sv || exit 2
pos vvp -n $B/tb_fe_plan +SET=../vectors/run8 +BP=30; pos vvp -n $B/tb_fe_plan +SET=../vectors/ci +BP=30
for f in 1 2 3; do iverilog -g2012 -Ptb_fe_plan.FAULT_FE=$f -o $B/fe$f $ROOT/rtl/bs_frontend.sv $ROOT/rtl/bs_planner.sv tb_fe_plan.sv 2>/dev/null
  iverilog -g2012 -Ptb_fe_plan.FAULT_PL=$f -o $B/pl$f $ROOT/rtl/bs_frontend.sv $ROOT/rtl/bs_planner.sv tb_fe_plan.sv 2>/dev/null
  neg vvp -n $B/fe$f +SET=../vectors/ci; neg vvp -n $B/pl$f +SET=../vectors/ci; done
rm -rf $B
bad=$(( $(grep '^POS' $OUT | grep -vc 'PASS$') + $(grep '^NEG' $OUT | grep -vc 'FAIL$') ))
[ "$(grep -c '^POS' $OUT)" -ge 20 ] || bad=$((bad + 1))          # every positive check must have printed its line
echo "CI: $(grep -c '^POS' $OUT) positive, $(grep -c '^NEG' $OUT) negative checks, $bad unexpected"
[ "$bad" = "0" ]
