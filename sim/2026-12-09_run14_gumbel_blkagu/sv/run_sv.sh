#!/usr/bin/env bash
# Run 14 regression: Gumbel noise unit + block-refine AGU/lanes + the Run-12 tracker on Gumbel keys (Icarus Verilog 12, -g2012).
# usage: cd sim/2026-12-09_run14_gumbel_blkagu/sv && bash run_sv.sh   (~1 min) -> sv_results.txt
set -e
cd "$(dirname "$0")"
V=../vectors; R12=../../2026-12-08_run12_verif_kit/sv
iverilog -g2012 -o tb_gumbel tb_gumbel.sv
iverilog -g2012 -o tb_blkagu tb_blkagu.sv
iverilog -g2012 -o tb_topk $R12/tb_topk.sv
{
echo "## Gumbel noise unit (Speck32/64 + leading-one segmented ROM + scale + sat36)"
vvp -n tb_gumbel +CASE=$V/gnu_real +SPECK=$V/gnu_speck/speck.hex 2>/dev/null | grep -E '^tb_[a-z]+ '
vvp -n tb_gumbel +CASE=$V/gnu_edge 2>/dev/null | grep -E '^tb_[a-z]+ '
echo "## top-K tracker on the Gumbel keys of a whole real screen (Run-12 tb_topk, K = 32)"
vvp -n tb_topk +CASE=$V/topk_gumbel_real +K=32 | grep -E '^tb_[a-z]+ '
echo "## block refine (AGU read list + M1 lanes)"
vvp -n tb_blkagu +CASE=$V/blk_syn +DDR | grep -E '^tb_[a-z]+ '
vvp -n tb_blkagu +CASE=$V/blk_real | grep -E '^tb_[a-z]+ '
echo "## negative controls (each must FAIL)"
for f in 1 2 3 4; do vvp -n tb_gumbel +CASE=$V/gnu_edge +SPECK=$V/gnu_speck/speck.hex +FAULT=$f 2>/dev/null | grep -E '^tb_[a-z]+ ' | tail -n1; done
for f in 1 2 3 4; do vvp -n tb_blkagu +CASE=$V/blk_syn +DDR +FAULT=$f | grep -E '^tb_[a-z]+ '; done
vvp -n tb_topk +CASE=../../2026-12-08_run12_verif_kit/vectors/topk_ties +K=16 +FAULT=1 | grep -E '^tb_[a-z]+ '
} | tee sv_results.txt
rm -f tb_gumbel tb_blkagu tb_topk
echo "PASS lines: $(grep -c 'PASS$' sv_results.txt), FAIL lines: $(grep -c 'FAIL$' sv_results.txt)"
