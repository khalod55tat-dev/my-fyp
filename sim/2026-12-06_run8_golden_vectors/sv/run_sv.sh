#!/usr/bin/env bash
# Run 8: compile the SystemVerilog testbenches with Icarus Verilog 12 (-g2012) and check every vector case.
# usage: cd sim/2026-12-06_run8_golden_vectors/sv && bash run_sv.sh  (needs iverilog: apt-get install iverilog)
set -e
cd "$(dirname "$0")"
iverilog -g2012 -o tb_lane bs_ref_pkg.sv tb_lane.sv
iverilog -g2012 -o tb_frontend bs_ref_pkg.sv tb_frontend.sv
iverilog -g2012 -o tb_engine bs_ref_pkg.sv tb_engine.sv
{
vvp -n tb_lane +VEC=../vectors | grep -E '^tb_'
vvp -n tb_frontend +VEC=../vectors | grep -E '^tb_'
for c in syn_m1_d256 syn_m0_th2_promo syn_m3_d256 syn_worst_d512 real_L0_qkv_N30 real_L13_o_N35 real_L27_down_S25; do
  vvp -n tb_engine +CASE=../vectors/$c 2>/dev/null | grep -E '^tb_'
done
# negative control: one corrupted DRAM word must be caught
mkdir -p /tmp/bs_neg && cp ../vectors/syn_m1_d256/* /tmp/bs_neg/
python3 - <<'PY'
p = "/tmp/bs_neg/ddr.hex"; L = open(p).read().split("\n"); i = 40
L[i] = format(int(L[i], 16) ^ (1 << 5), "032x"); open(p, "w").write("\n".join(L))
PY
echo "negative control (bit 5 of DDR word 39 flipped):"; vvp -n tb_engine +CASE=/tmp/bs_neg 2>/dev/null | grep -E '^tb_'
} | tee sv_results.txt
rm -f tb_lane tb_frontend tb_engine
