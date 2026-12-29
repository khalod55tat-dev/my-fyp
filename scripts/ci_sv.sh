#!/usr/bin/env bash
# Short SystemVerilog regression for CI (Run 14; BACKLOG "testbench left-overs", CGRA4ML-style CI).
# Runs a quick profile of the Run-8, Run-12, Run-14, Run-15, Run-16 testbenches the Run-19 RTL front-end + planner the Run-20 RTL replay side the Run-21 RTL lanes / drain / reduce, the Run-22 bs_core, the Run-23 Astra-port checks, Run-24 SoC, Run-26 ORD 1, the Run-27 top-K tracker, the Run-28 noise unit, the Run-29 LM-head path in bs_core the Run-30 firmware head runs (Gumbel CSRs in bs_soc) the Run-31 LM-head pass 2 (bs_refine), the Run-36 pipelined stage B and the Run-34 firmware one-descriptor head (part 3) in Icarus Verilog 12 and exits non-zero if any positive
# case does not PASS or any planted fault does not FAIL.  usage (repo root): bash scripts/ci_sv.sh   (~2 min)
set -u
ROOT=$(cd "$(dirname "$0")/.." && pwd); B=$(mktemp -d); PART=${PART:-all}
if [ "$PART" = all ]; then OUT=$ROOT/ci_sv_results.txt; else OUT=$ROOT/ci_sv_results_part$PART.txt; fi; : > $OUT
R8=$ROOT/sim/2026-12-06_run8_golden_vectors; R12=$ROOT/sim/2026-12-08_run12_verif_kit; R14=$ROOT/sim/2026-12-09_run14_gumbel_blkagu
R15=$ROOT/sim/2026-12-10_run15_vu_formats
R16=$ROOT/sim/2026-12-10_run16_whole_token
R19=$ROOT/sim/2026-12-12_run19_rtl_frontend
R20=$ROOT/sim/2026-12-12_run20_rtl_replay
R21=$ROOT/sim/2026-12-13_run21_rtl_lanes
R22=$ROOT/sim/2026-12-14_run22_agu_prefetch
R23=$ROOT/sim/2026-12-14_run23_astra_port
R24=$ROOT/sim/2026-12-15_run24_pcpi_firmware
R26=$ROOT/sim/2026-12-16_run26_matrix_tail
R27=$ROOT/sim/2026-12-16_run27_topk_rtl
R28=$ROOT/sim/2026-12-17_run28_gumbel_rtl
R29=$ROOT/sim/2026-12-17_run29_head_core
R30=$ROOT/sim/2026-12-18_run30_soc_head
R31=$ROOT/sim/2026-12-21_run31_vu_pass2
R32=$ROOT/sim/2026-12-22_run32_refine_core
R34=$ROOT/sim/2026-12-23_run34_soc_refine
R36=$ROOT/sim/2026-12-24_run36_refine_pipe
R37=$ROOT/sim/2026-12-24_run37_vu_rmsnorm
R41=$ROOT/sim/2026-12-26_run41_tile_height
NOM41="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"
# Run 33: the job is split into 4 parts (GitHub Actions matrix; the single 20-min job was cancelled from Run 30 on):
#   1 = Runs 8-22, 2 = Runs 23 + 26 + Run-33 bounds checks + Runs 41-42 tile height, 3 = Run 24 SoC firmware (slowest), 4 = Runs 27-32 + 36,
#   5 (24 Dec: split off part 3, which came too close to the time limit) = Run 24 faults 2 and 3, Run 34 firmware head,
#     Run 37 VU RMSNorm (bs_vu_norm).
# PART=1..5 runs one part, PART=all (default) runs everything. Each part has its own minimum number of positive lines.
T00=$(date +%s)
on() { [ "$PART" = all ] || [ "$PART" = "$1" ]; }
sec() { echo "## $(( $(date +%s) - T00 )) s: section $*" >&2; }
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"; HARSH="+PAR=50 +PRV=60 +PRR=70 +LMIN=20 +LMAX=300"
pos() { "$@" 2>/dev/null | grep -E '^tb_[a-z0-9_]+[: ]' | grep -v '^tb_vu_step' | grep -v 'finish called' | sed 's/^/POS /' | tee -a $OUT; }
neg() { "$@" 2>/dev/null | grep -E '^tb_[a-z0-9_]+[: ]' | grep -v '^tb_vu_step' | grep -v 'finish called' | tail -n1 | sed 's/^/NEG /' | tee -a $OUT; }
if on 1; then sec R8   # Run 8 / 12 / 14 golden-vector testbenches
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
fi
if on 1; then sec R15   
  cd $R15/sv && iverilog -g2012 -o $B/tb_vu tb_vu.sv || exit 2
  pos vvp -n $B/tb_vu +CASE=../vectors/token_L13_p299 +SFU=../vectors/sfu +KSM=1
  for f in 1 3; do neg vvp -n $B/tb_vu +CASE=../vectors/token_L13_p299 +SFU=../vectors/sfu +KSM=1 +FAULT=$f; done
fi
if on 1; then sec R16   # Run 16: whole-token case (layers 0 / 27 + LM head)
  cd $R16/sv && iverilog -g2012 -Ptb_vu.P=4 -o $B/tb_vu4 $R15/sv/tb_vu.sv || exit 2
  for l in 0 27; do pos vvp -n $B/tb_vu4 +CASE=../vectors/tokA_L${l}_p4 +SFU=$R15/vectors/sfu +KSM=1; done
  pos vvp -n $B/tb_topk +CASE=../vectors/tokA_head +K=128 +MODE=u; pos vvp -n $B/tb_vu4 +HEAD=../vectors/tokA_head +SFU=$R15/vectors/sfu
  neg vvp -n $B/tb_vu4 +HEAD=../vectors/tokA_head +SFU=$R15/vectors/sfu +FAULT=6
fi
if on 1; then sec R19   # Run 19: first RTL blocks (rtl/bs_frontend.sv + rtl/bs_planner.sv)
  cd $R19/sv && iverilog -g2012 -o $B/tb_fe_plan $ROOT/rtl/bs_frontend.sv $ROOT/rtl/bs_planner.sv tb_fe_plan.sv || exit 2
  pos vvp -n $B/tb_fe_plan +SET=../vectors/run8 +BP=30; pos vvp -n $B/tb_fe_plan +SET=../vectors/ci +BP=30
  for f in 1 2 3; do iverilog -g2012 -Ptb_fe_plan.FAULT_FE=$f -o $B/fe$f $ROOT/rtl/bs_frontend.sv $ROOT/rtl/bs_planner.sv tb_fe_plan.sv 2>/dev/null
    iverilog -g2012 -Ptb_fe_plan.FAULT_PL=$f -o $B/pl$f $ROOT/rtl/bs_frontend.sv $ROOT/rtl/bs_planner.sv tb_fe_plan.sv 2>/dev/null
    neg vvp -n $B/fe$f +SET=../vectors/ci; neg vvp -n $B/pl$f +SET=../vectors/ci; done
fi
if on 1; then sec R20   # Run 20: RTL blocks 3-4 (rtl/bs_replay.sv: dispatcher, AGU, router, STREAM merge)
  R20SRC="$ROOT/rtl/bs_dispatch.sv $ROOT/rtl/bs_agu.sv $ROOT/rtl/bs_router.sv $ROOT/rtl/bs_stream_merge.sv $ROOT/rtl/bs_replay.sv $R12/sv/bs_ref_pkg.sv tb_replay.sv"
  cd $R20/sv && iverilog -g2012 -I $R12/sv -o $B/tbr $R20SRC 2>/dev/null || exit 2
  for c in syn_m1_d256 syn_m0_th2_promo syn_m3_d256 syn_worst_d512; do pos vvp -n $B/tbr +CASE=../vectors/shift/$c +SEED=3; done
  pos vvp -n $B/tbr +CASE=$R8/vectors/syn_m1_d256 +EXP=../vectors/run8/syn_m1_d256 +SEED=3; pos vvp -n $B/tbr +STREAM=$R12/vectors/stream_syn +SEED=3
  for fc in "1 ../vectors/shift/syn_m1_d256" "2 ../vectors/shift/syn_m1_d256" "3 ../vectors/shift/syn_m0_th2_promo" "4 ../vectors/shift/syn_m1_d256" "5 ../vectors/shift/syn_m0_th2_promo"; do
    set -- $fc; iverilog -g2012 -I $R12/sv -Ptb_replay.FAULT=$1 -o $B/tbr_f$1 $R20SRC 2>/dev/null; neg vvp -n $B/tbr_f$1 +CASE=$2 +SEED=3; done
  iverilog -g2012 -I $R12/sv -Ptb_replay.FAULT=6 -o $B/tbr_f6 $R20SRC 2>/dev/null; neg vvp -n $B/tbr_f6 +STREAM=$R12/vectors/stream_syn +SEED=3
fi
if on 1; then sec R21   # Run 21: RTL blocks 3-6 (rtl/bs_engine.sv: replay + lanes + drain + reduce)
  cd $R21/sv && bash build.sh $B/tbe || true
  for c in syn_m1_d256 syn_m0_th2_promo syn_worst_d512; do pos vvp -n $B/tbe +CASE=$R20/vectors/shift/$c +SEED=3 +PW=50; done
  pos vvp -n $B/tbe +STREAM=$R12/vectors/stream_syn +SEED=3
  for fc in "7 syn_worst_d512" "8 syn_m1_d256" "9 syn_worst_d512" "10 syn_worst_d512"; do   # syn_worst has equal s8 bytes, so fault 8 needs another case
    set -- $fc; bash build.sh $B/tbe_f$1 "-Ptb_engine.FAULT=$1" >/dev/null 2>&1; neg vvp -n $B/tbe_f$1 +CASE=$R20/vectors/shift/$2 +SEED=3 +PW=50; done
fi
if on 1; then sec R22   # Run 22: block 7 + top (rtl/bs_core.sv: ctrl + front-end + planner + engine), AGU prefetch
  cd $R22/sv && bash build_core.sh $B/tbc || true; bash build.sh $B/tbe1 "-Ptb_engine.PFP=1" || true
  pos vvp -n $B/tbc +CASE=$R8/vectors/syn_m1_d256 +EXP=$R20/vectors/run8/syn_m1_d256 +SEED=3 +CHAIN
  pos vvp -n $B/tbc +CASE=$R20/vectors/shift/syn_m0_th2_promo +SEED=3 +CHAIN; pos vvp -n $B/tbc +STREAM=$R12/vectors/stream_syn +SEED=3
  pos vvp -n $B/tbe1 +CASE=$R20/vectors/shift/syn_worst_d512 +SEED=3 +PW=50
  for f in 1 3; do bash build_core.sh $B/tbc_c$f "-Ptb_core.FAULT_CTL=$f" >/dev/null 2>&1; neg vvp -n $B/tbc_c$f +CASE=$R8/vectors/syn_m1_d256 +EXP=$R20/vectors/run8/syn_m1_d256 +SEED=3 +CHAIN; done
  bash build_core.sh $B/tbc_c2 "-Ptb_core.FAULT_CTL=2" >/dev/null 2>&1; neg vvp -n $B/tbc_c2 +CASE=$R20/vectors/shift/syn_m0_th2_promo +SEED=3
fi
if on 2; then sec R23   # Run 23: Astra port (Plan RAM 4128, empty plan, planner finishing, y_ready, descriptor / RRESP checks)
  W23=$B/run23v; RUN23_WORK=$W23 RUN23_ONLY_MAX=1 python3 $R23/gen_vectors.py >/dev/null 2>&1 || echo "POS tb_core23 max-plan vectors not built (numpy?) -> FAIL" | tee -a $OUT
  cd $R23/sv && bash build23.sh $B/tbc23 "-DA23 -DA23R -DA33" || true
  [ -d $W23/maxplan_d4096 ] && pos vvp -n $B/tbc23 +CASE=$W23/maxplan_d4096 +SEED=3 $NOM
  for c in empty_m0 empty_m1_2t; do pos vvp -n $B/tbc23 +CASE=../vectors/$c +SEED=3 $NOM; done
  pos vvp -n $B/tbc23 +CASE=$R8/vectors/syn_m1_d256 +EXP=$R20/vectors/run8/syn_m1_d256 +SEED=3 $NOM +YBP=30 +CHAIN
  for b in 1 2 3 4 5 6 7; do pos vvp -n $B/tbc23 +CASE=$R8/vectors/syn_m1_d256 +EXP=$R20/vectors/run8/syn_m1_d256 +SEED=3 $NOM +BAD=$b; done
  pos vvp -n $B/tbc23 +CASE=$R20/vectors/shift/syn_m0_th2_promo +SEED=3 $NOM +BAD=8
  pos vvp -n $B/tbc23 +CASE=$R8/vectors/syn_m1_d256 +EXP=$R20/vectors/run8/syn_m1_d256 +SEED=3 $NOM +RERR=1 +RERRID=5 +CHAIN
  iverilog -g2012 -o $B/ph $ROOT/rtl/bs_planner.sv tb_planner_hold.sv && pos vvp -n $B/ph +CASE=$R8/vectors/syn_m1_d256 +HOLD=100
  # Run 33: scratchpad bounds (review finding 6): y / x region past the scratchpad -> rejected; 8 Ki-word bs_soc size; FAULT_CTL 14 = check off
  for b in 9 10; do pos vvp -n $B/tbc23 +CASE=$R8/vectors/syn_m1_d256 +EXP=$R20/vectors/run8/syn_m1_d256 +SEED=3 $NOM +BAD=$b; done
  bash build23.sh $B/tbc23_8k "-DA23 -DA23R -DA33 -Ptb_core23.SPY=8192" >/dev/null 2>&1
  pos vvp -n $B/tbc23_8k +CASE=$R8/vectors/syn_m1_d256 +EXP=$R20/vectors/run8/syn_m1_d256 +SEED=3 $NOM +BAD=11
  bash build23.sh $B/tbc23_f14 "-DA23 -DA23R -DA33 -Ptb_core23.FAULT_CTL=14" >/dev/null 2>&1
  neg vvp -n $B/tbc23_f14 +CASE=$R8/vectors/syn_m1_d256 +EXP=$R20/vectors/run8/syn_m1_d256 +SEED=3 $NOM +BAD=9
  # Run 35: reduce R2 pair-sum stage; FAULT 15 = the read in R2 not reserved in the output queue (needs scratchpad back-pressure)
  bash build23.sh $B/tbc23_f15 "-DA23 -DA23R -DA33 -Ptb_core23.FAULT=15" >/dev/null 2>&1
  neg vvp -n $B/tbc23_f15 +CASE=$R8/vectors/syn_m1_d256 +EXP=$R20/vectors/run8/syn_m1_d256 +SEED=3 $NOM +YBP=70 +CHAIN
fi
if on 3; then sec R24   # Run 24: block 8 (rtl/bs_pcpi.sv) + PicoRV32 SoC top (rtl/bs_soc.sv), firmware test
  cd $R24/sv && bash build.sh $B/tbs || true
  pos sh -c "cd ../vectors/syn_layer && vvp -n $B/tbs +CASE=. +SEED=3 $NOM"
fi
soc_faults() { for f in "$@"; do bash $R24/sv/build.sh $B/tbs_f$f "-Ptb_soc.FAULT_PCPI=$f" >/dev/null 2>&1; neg sh -c "cd $R24/vectors/syn_layer && vvp -n $B/tbs_f$f +CASE=. +SEED=3 $NOM +STOPERR"; done; }
if on 3; then soc_faults 1; fi
if on 5; then sec R24 faults; soc_faults 2 3; fi
if on 2; then sec R26   # Run 26: dispatcher ORD 1 (largest unit first once the plan is complete)
  cd $R26/sv && bash build.sh $B/tbo1 "-Ptb_engine.ORDP=1" || true; bash build.sh $B/tbo1_f11 "-Ptb_engine.ORDP=1 -Ptb_engine.FAULT=11" >/dev/null 2>&1
  pos vvp -n $B/tbo1 +CASE=$R8/vectors/real_L13_o_N35 +EXP=$R20/vectors/run8/real_L13_o_N35 +SEED=3 +PW=50 $NOM
  pos vvp -n $B/tbo1 +CASE=$R20/vectors/shift/syn_worst_d512 +SEED=3 +PW=50
  neg vvp -n $B/tbo1_f11 +CASE=$R8/vectors/real_L13_o_N35 +EXP=$R20/vectors/run8/real_L13_o_N35 +SEED=3 +PW=50 $NOM
fi
if on 2; then sec R41/R42   # Runs 41-42: tile height h (hs = w6[27:26]) in bs_core, with a cycle budget (+CYCMAX = 1.03 x Run 41)
  cd $R41 && bash sv/build.sh $B/tbc41 || true; bash sv/build.sh $B/tbc41_f17 "-Ptb_core41.FAULT=17" >/dev/null 2>&1
  pos vvp -n $B/tbc41 +CASE=vectors/syn/syn_m1_d512_hs3 +SEED=1 $NOM41 +CHAIN +CYCMAX=8815
  pos vvp -n $B/tbc41 +CASE=vectors/syn/syn_m0_d256_hs1 +SEED=1 $NOM41 +CHAIN +CYCMAX=3920
  neg vvp -n $B/tbc41_f17 +CASE=vectors/syn/syn_m0_d256_hs3 +SEED=1 $NOM41 +CHAIN +CYCMAX=5442
fi
if on 2; then sec R46   # Run 46: fp16 Y writer (block 13, rtl/bs_ywr.sv) in bs_core: SS loader, final scale, fp16 words
  R46=$ROOT/sim/2026-12-29_run46_y16_writer
  cd $R46 && bash sv/build.sh $B/tbc46 || true
  for f in 1 2; do bash sv/build.sh $B/tbc46_y$f "-Ptb_core46.FAULT_YW=$f" >/dev/null 2>&1; done
  pos vvp -n $B/tbc46 +CASE=vectors/syn/syn_m1_d512_hs3_shift +SEED=1 $NOM41 +CHAIN +Y16
  pos vvp -n $B/tbc46 +CASE=vectors/syn/edge_sat +SEED=3 $NOM41 +CHAIN +Y16 +SBR=70
  pos vvp -n $B/tbc46 +CASE=vectors/syn/edge_tiny +SEED=1 $NOM41 +Y16
  neg vvp -n $B/tbc46_y1 +CASE=vectors/syn/syn_m1_d512_hs0 +SEED=1 $NOM41 +CHAIN +Y16
  neg vvp -n $B/tbc46_y2 +CASE=vectors/syn/edge_sat +SEED=1 $NOM41 +Y16
fi
if on 4; then sec R27   # Run 27: block 9 (rtl/bs_topk.sv), LM-head top-K tracker
  cd $R27/sv && bash build.sh $B/tbk -Ptb_topk_rtl.LK=9 || true
  pos vvp -n $B/tbk +CASE=../vectors/syn_equal64 +LK=6 +NROWS=4096 +GAP=20 +ORDY=60 +TAG=equal64
  pos vvp -n $B/tbk +CASE=../vectors/syn_ext16 +LK=4 +NROWS=3006 +GAP=20 +ORDY=60 +OBASE=100 +TAG=ext16
  pos vvp -n $B/tbk +CASE=../vectors/syn_rand512 +LK=9 +NROWS=20000 +TAG=rand512
  for fc in "1 syn_equal64 6 4096" "2 syn_equal64 6 4096" "3 syn_ext16 4 3006" "4 syn_equal64 6 4096" "5 syn_ext16 4 3006" "6 syn_ext16 4 3006" "7 syn_rand512 9 20000"; do
    set -- $fc; bash build.sh $B/tbk_f$1 -Ptb_topk_rtl.LK=9 -Ptb_topk_rtl.FAULT=$1 >/dev/null 2>&1; neg vvp -n $B/tbk_f$1 +CASE=../vectors/$2 +LK=$3 +NROWS=$4 +TAG=F$1; done
fi
if on 4; then sec R28   # Run 28: block 10 (rtl/bs_gumbel.sv), Gumbel noise unit -> bs_topk
  V14=$ROOT/sim/2026-12-09_run14_gumbel_blkagu/vectors
  cd $R28/sv && bash build.sh lane $B/tgl || true; bash build.sh chain $B/tgc || true
  pos vvp -n $B/tgl +SPECK=$V14/gnu_speck/speck.hex +CASE=$V14/gnu_edge +STALL=30 +GAP=20
  pos vvp -n $B/tgc +CASE=../vectors/syn_g_sat +LK=6 +NROWS=4096 +GAP=20 +ORDY=60 +TAG=g_sat
  pos vvp -n $B/tgc +CASE=../vectors/syn_g_gsh0 +LK=4 +NROWS=3000 +GAP=20 +ORDY=60 +TAG=g_gsh0
  pos vvp -n $B/tgc +CASE=../vectors/syn_g_rand +LK=9 +NROWS=20000 +GAP=30 +ORDY=20 +TAG=g_rand_r35   # Run 35: credit FIFO under bursty input + slow tracker
  for f in 1 2 3 4 5; do bash build.sh lane $B/tgl_f$f -Ptb_gnu_lane.FAULT=$f >/dev/null 2>&1; neg vvp -n $B/tgl_f$f +CASE=$V14/gnu_edge; done
  for f in 6 7; do bash build.sh chain $B/tgc_f$f -Ptb_gumbel_rtl.FAULT=$f >/dev/null 2>&1; neg vvp -n $B/tgc_f$f +CASE=../vectors/syn_g_gsh0 +LK=4 +NROWS=3000 +ORDY=60 +TAG=F$f; done
fi
if on 4; then sec R29   # Run 29: LM-head pass 1 in bs_core (engine -> bs_gumbel -> bs_topk)
  cd $R29/sv && bash build.sh $B/tbh || true
  pos vvp -n $B/tbh +CASE=../vectors/syn_s2_k64 +SEED=3 +SBR=70
  pos vvp -n $B/tbh +CASE=../vectors/syn_n3_g32 +SEED=5
  pos vvp -n $B/tbh +CASE=../vectors/syn_s2_g16 +BAD=1; pos vvp -n $B/tbh +CASE=../vectors/syn_s2_g16 +BAD=4
  for fc in "4 syn_s2_g16" "5 syn_s2_k64" "6 syn_s2_k64" "8 syn_s2_k64"; do
    set -- $fc; bash build.sh $B/tbh_f$1 -Ptb_head.FAULT_CTL=$1 >/dev/null 2>&1; neg vvp -n $B/tbh_f$1 +CASE=../vectors/$2 +SEED=3; done
fi
if on 4; then sec R30   # Run 30: Gumbel CSRs in bs_soc + firmware LM-head runs (greedy / Gumbel / rejected)
  cd $R30/sv && bash build.sh $B/tbsh || true
  pos sh -c "cd ../vectors/syn_soc && vvp -n $B/tbsh +CASE=. +SEED=3 $NOM"
  for f in 1 2; do bash build.sh $B/tbsh_c$f "-Ptb_soc_head.FAULT_CSR=$f" >/dev/null 2>&1; neg sh -c "cd ../vectors/syn_soc && vvp -n $B/tbsh_c$f +CASE=. +SEED=3 $NOM +STOPERR"; done
fi
if on 4; then sec R31   # Run 31: block 11 (rtl/bs_refine.sv), LM-head pass 2 (INT8 refine, fp32 scale, pick)
  cd $R31/sv && bash build.sh $B/tbr || true
  pos sh -c "cd .. && vvp -n $B/tbr +CASE=vectors/syn_ties +SEED=2 +ZR=60"
  pos sh -c "cd .. && vvp -n $B/tbr +CASE=vectors/syn_g128 +SEED=3 +RLP=10"
  pos sh -c "cd .. && vvp -n $B/tbr +CASE=vectors/syn_subS +SEED=7 +PAR=40 +PRV=50 +LMIN=100 +LMAX=400"
  for fc in "5 syn_ties" "6 syn_g128" "9 syn_subS"; do
    set -- $fc; bash build.sh $B/tbr_f$1 -Ptb_refine.FAULT=$1 >/dev/null 2>&1; neg sh -c "cd .. && vvp -n $B/tbr_f$1 +CASE=vectors/$2 +SEED=1"; done
fi
if on 4; then sec R32   # Run 32: two-pass LM head in one descriptor (bs_refine in bs_core, refine_en)
  cd $R32/sv && bash build.sh $B/tbh2 || true
  pos sh -c "cd .. && vvp -n $B/tbh2 +CASE=vectors/syn_rf_g16 +SEED=3 +SBR=70"
  pos sh -c "cd .. && vvp -n $B/tbh2 +CASE=vectors/syn_rf_k64 +SEED=7 +PAR=30 +PRV=40 +LMIN=100 +LMAX=400 +SBR=40"
  pos sh -c "cd .. && vvp -n $B/tbh2 +CASE=vectors/syn_rf_g16 +BAD=12"
  for fc in "9 syn_rf_k64" "10 syn_rf_k64" "12 syn_rf_g16"; do
    set -- $fc; bash build.sh $B/tbh2_f$1 -Ptb_head2.FAULT_CTL=$1 >/dev/null 2>&1; neg sh -c "cd .. && vvp -n $B/tbh2_f$1 +CASE=vectors/$2 +SEED=3"; done
fi
if on 4; then sec R36   # Run 36: pipelined bs_refine stage B (fp32 operators vs the Run-31 functions, result FIFO credits)
  bash $R36/sv/build_equiv.sh $B/tbeq >/dev/null 2>&1 || true
  pos vvp -n $B/tbeq +N=20000 +SEED=36
  cd $R31/sv && bash build.sh $B/tbr36 >/dev/null 2>&1; bash build.sh $B/tbr_f10 -Ptb_refine.FAULT=10 >/dev/null 2>&1
  pos sh -c "cd .. && vvp -n $B/tbr36 +CASE=vectors/syn_g128 +SEED=1 +ZR=3"
  neg sh -c "cd .. && vvp -n $B/tbr_f10 +CASE=vectors/syn_g128 +SEED=1 +ZR=3"
fi
if on 5; then sec R34   # Run 34: firmware runs of the one-descriptor LM head on bs_soc (pass-2 CSRs, bounds, rejected records)
  C34=$R34/vectors/syn_soc
  [ -f $C34/ddr.hex ] || python3 $R34/gen_soc_refine.py syn $C34 >/dev/null
  [ -f $C34/fw.hex ] || bash $R34/fw/build.sh $C34 >/dev/null 2>&1
  ln -sfr $ROOT/rtl/bs_gumbel_rom.hex $C34/bs_gumbel_rom.hex
  cd $R34/sv && bash build.sh $B/tbsr || true
  pos sh -c "cd $C34 && vvp -n $B/tbsr +CASE=. +SEED=2 $NOM"
  for f in 5 7; do bash build.sh $B/tbsr_c$f "-Ptb_soc_refine.FAULT_CSR=$f" >/dev/null 2>&1; neg sh -c "cd $C34 && vvp -n $B/tbsr_c$f +CASE=. +SEED=3 $NOM +STOPERR"; done
fi
if on 5; then sec R37   # Run 37: first VU block (rtl/bs_vu_norm.sv, RMSNorm on 16 fp32 lanes) against the golden VU
  S37="$R37/sv/tb_vu_norm.sv $ROOT/rtl/bs_vu_norm.sv $ROOT/rtl/bs_refine.sv $ROOT/rtl/bs_gumbel.sv"
  iverilog -g2012 -o $B/tbn $S37 2>/dev/null; iverilog -g2012 -Ptb_vu_norm.FAULT=2 -o $B/tbn_f2 $S37 2>/dev/null
  iverilog -g2012 -Ptb_vu_norm.FAULT=4 -o $B/tbn_f4 $S37 2>/dev/null
  pos vvp -n $B/tbn +DIR=$R37/vectors/syn_edge +SEED=3
  pos vvp -n $B/tbn +DIR=$R37/vectors/real +SEED=1
  neg vvp -n $B/tbn_f2 +DIR=$R37/vectors/syn_edge
  neg vvp -n $B/tbn_f4 +DIR=$R37/vectors/syn_edge
fi
rm -rf $B
bad=$(( $(grep '^POS' $OUT | grep -vc 'PASS$') + $(grep '^NEG' $OUT | grep -vc 'FAIL$') ))
case $PART in 1) MINP=34;; 2) MINP=24;; 3) MINP=1;; 5) MINP=3;; 4) MINP=23;; *) MINP=80;; esac
[ "$(grep -c '^POS' $OUT)" -ge $MINP ] || bad=$((bad + 1))          # every positive check must have printed its line
echo "CI part $PART ($(( $(date +%s) - T00 )) s): $(grep -c '^POS' $OUT) positive, $(grep -c '^NEG' $OUT) negative checks, $bad unexpected"
[ "$bad" = "0" ]
