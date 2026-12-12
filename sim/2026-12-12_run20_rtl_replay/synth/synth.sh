#!/usr/bin/env bash
# Run 20: Yosys 0.33 resource / logic-depth estimate of RTL blocks 3-4 (NOT Vivado; no placement or timing).
#  (1) synth_xilinx -family xcup  -> LUT / FF / CARRY / RAMB / MUXF counts (UltraScale+ cell library)
#  (2) synth + abc -lut 6 + ltp   -> longest combinational path in 6-input LUT levels (FF to FF)
# usage: cd sim/2026-12-12_run20_rtl_replay/synth && bash synth.sh [suffix] [rtl_dir]
set -u; SUF=${1:-}; RTL=${2:-../../../rtl}
ALL="$RTL/bs_dispatch.sv $RTL/bs_agu.sv $RTL/bs_router.sv $RTL/bs_stream_merge.sv"
for top in ${TOPS:-bs_agu bs_router bs_dispatch bs_stream_merge}; do
  yosys -q -p "read_verilog -sv $ALL; synth_xilinx -family xcup -top $top -flatten; tee -q -o ${top}${SUF}_stat.txt stat" >/dev/null 2>&1
  yosys -p "read_verilog -sv $ALL; synth -flatten -top $top; memory_map; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep "Longest" > ${top}${SUF}_depth.txt
  echo "$top$SUF: $(cat ${top}${SUF}_depth.txt) | $(grep -E 'LUT[1-6]? |FDRE|FDCE|RAMB' ${top}${SUF}_stat.txt | tr -s ' ' | tr '\n' ';')"
done
