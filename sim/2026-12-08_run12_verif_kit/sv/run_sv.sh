#!/usr/bin/env bash
# Run 12 regression: clocked AXI testbenches with randomised back-pressure (Icarus Verilog 12, -g2012).
# usage: cd sim/2026-12-08_run12_verif_kit/sv && bash run_sv.sh   (~10 min on 1 CPU) -> sv_results.txt
set -e
cd "$(dirname "$0")"
R8=../../2026-12-06_run8_golden_vectors/vectors; V=../vectors
iverilog -g2012 -o tb_engine_axi bs_ref_pkg.sv tb_engine_axi.sv
iverilog -g2012 -o tb_stream_axi tb_stream_axi.sv
iverilog -g2012 -o tb_topk tb_topk.sv
NOM="+PAR=90 +PRV=95 +PRR=95 +LMIN=40 +LMAX=160"      # nominal: HP latency 160-640 ns, light gaps
HARSH="+PAR=50 +PRV=60 +PRR=70 +LMIN=20 +LMAX=300"   # harsh: heavy random back-pressure on every channel
IDEAL="+PAR=100 +PRV=100 +PRR=100 +LMIN=70 +LMAX=70" # no gaps, fixed 280 ns
{
echo "## engine read path (7 Run-8 cases x profiles x seeds)"
for c in syn_m1_d256 syn_m0_th2_promo syn_m3_d256 syn_worst_d512 real_L0_qkv_N30 real_L13_o_N35 real_L27_down_S25; do
  for s in 1 2 3; do
    vvp -n tb_engine_axi +CASE=$R8/$c +AX=$V/engine_axi16/$c +SEED=$s $NOM 2>/dev/null | grep -E '^tb_'
    vvp -n tb_engine_axi +CASE=$R8/$c +AX=$V/engine_axi16/$c +SEED=$s $HARSH 2>/dev/null | grep -E '^tb_'
  done
  vvp -n tb_engine_axi +CASE=$R8/$c +AX=$V/engine_axi16/$c +SEED=9 $IDEAL 2>/dev/null | grep -E '^tb_'
  vvp -n tb_engine_axi +CASE=$R8/$c +AX=$V/engine_axi16/$c +SEED=9 $NOM +OUT=4 2>/dev/null | grep -E '^tb_'
done
echo "## engine negative controls (each must FAIL)"
for f in 1 2 3; do vvp -n tb_engine_axi +CASE=$R8/syn_m1_d256 +AX=$V/engine_axi16/syn_m1_d256 +SEED=3 +FAULT=$f 2>/dev/null | grep -E '^tb_'; done
echo "## STREAM descriptor"
for c in stream_syn stream_realK stream_long; do for s in 1 2 3; do
  vvp -n tb_stream_axi +CASE=$V/$c +SEED=$s $NOM 2>/dev/null | grep -E '^tb_'
  vvp -n tb_stream_axi +CASE=$V/$c +SEED=$s $HARSH 2>/dev/null | grep -E '^tb_'
done; done
echo "## STREAM staging-depth sweep (stream_long, 1024 reads)"
for stg in 1 2 4; do for s in 1 2 3 4 5; do
  vvp -n tb_stream_axi +CASE=$V/stream_long +STG=$stg +SEED=$s $IDEAL 2>/dev/null | grep -E '^tb_'
  vvp -n tb_stream_axi +CASE=$V/stream_long +STG=$stg +SEED=$s +PAR=100 +PRV=100 +LMIN=20 +LMAX=400 2>/dev/null | grep -E '^tb_'
  vvp -n tb_stream_axi +CASE=$V/stream_long +STG=$stg +SEED=$s $NOM 2>/dev/null | grep -E '^tb_'
  vvp -n tb_stream_axi +CASE=$V/stream_long +STG=$stg +SEED=$s $NOM +PVU=90 2>/dev/null | grep -E '^tb_'
done; done
echo "## STREAM negative controls (each must FAIL)"
for f in 1 2 3; do vvp -n tb_stream_axi +CASE=$V/stream_realK +SEED=3 +FAULT=$f 2>/dev/null | grep -E '^tb_'; done
echo "## top-K tracker"
vvp -n tb_topk +CASE=$V/topk_real +K=128 | grep -E '^tb_'
vvp -n tb_topk +CASE=$V/topk_real_rowS +K=128 +MODE=f | grep -E '^tb_'
vvp -n tb_topk +CASE=$V/topk_ties +K=16 | grep -E '^tb_'
vvp -n tb_topk +CASE=$V/topk_ties_rowS +K=16 +MODE=f | grep -E '^tb_'
echo "## top-K negative control (must FAIL)"
vvp -n tb_topk +CASE=$V/topk_ties +K=16 +FAULT=1 | grep -E '^tb_'
} | tee sv_results.txt
rm -f tb_engine_axi tb_stream_axi tb_topk
echo "PASS lines: $(grep -c 'PASS$' sv_results.txt), FAIL lines: $(grep -c 'FAIL$' sv_results.txt)"
