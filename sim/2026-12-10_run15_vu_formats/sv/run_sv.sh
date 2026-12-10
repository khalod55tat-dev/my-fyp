#!/usr/bin/env bash
# Run 15: Icarus regression of the VU reference (tb_vu.sv) on the token cases and the SFU vectors, plus planted faults.
# usage: bash sim/2026-12-10_run15_vu_formats/sv/run_sv.sh   (needs iverilog 12; ≈ 1-2 min)
set -e
cd "$(dirname "$0")"
iverilog -g2012 -o tb_vu tb_vu.sv
{
for c in ../vectors/token_L*_p299; do vvp -n tb_vu +CASE=$c +SFU=../vectors/sfu +KSM=1 | grep -E '^tb_vu'; done
echo "planted faults (each must FAIL):"
for f in 1 2 3 4 5; do vvp -n tb_vu +CASE=../vectors/token_L13_p299 +SFU=../vectors/sfu +KSM=1 +FAULT=$f | grep -E '^tb_vu:'; done
echo "smoothing switched off in the reference (must FAIL):"; vvp -n tb_vu +CASE=../vectors/token_L13_p299 +SFU=../vectors/sfu +KSM=0 | grep -E '^tb_vu:'
} | tee sv_results.txt
rm -f tb_vu
