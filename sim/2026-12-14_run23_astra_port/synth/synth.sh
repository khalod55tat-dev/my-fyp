#!/usr/bin/env bash
# Run 23: Yosys 0.33 resource / logic-depth estimate (NOT Vivado; no placement or timing) of the blocks the Astra port
# touched: bs_replay (Plan RAM 4 128 x 32 + dispatcher + 4 AGU / router + STREAM merge), bs_reduce (y queue),
# bs_planner (finishing / empty), bs_ctrl (RRESP + descriptor checks). Same recipe as Runs 20-22:
# synth_xilinx -family xcup for counts; synth + abc -lut 6 + ltp for LUT levels.
# usage: cd sim/2026-12-14_run23_astra_port/synth && [RTL=<dir>] [SUF=<suffix>] [TOPS="..."] bash synth.sh
set -u; RTL=${RTL:-../../../rtl}; SUF=${SUF:-}
one() { # top, sources
  timeout 2400 yosys -q -p "read_verilog -sv $2; synth_xilinx -family xcup -top $1 -flatten; tee -q -o ${1}${SUF}_stat.txt stat" >/dev/null 2>&1
  timeout 2400 yosys -p "read_verilog -sv $2; synth -flatten -top $1 -run begin:fine; opt -full; techmap; opt; abc -lut 6; opt_clean; ltp -noff" 2>/dev/null | grep "Longest" > ${1}${SUF}_depth.txt
  echo "${1}${SUF}: $(cat ${1}${SUF}_depth.txt) | $(grep -E 'LUT[1-6]? |FDRE|FDCE|FDPE|RAMB|RAM32|RAM64|DSP' ${1}${SUF}_stat.txt | tr -s ' ' | tr '\n' ';')"
}
REP="$RTL/bs_dispatch.sv $RTL/bs_agu.sv $RTL/bs_router.sv $RTL/bs_stream_merge.sv $RTL/bs_replay.sv"
for t in ${TOPS:-bs_replay bs_reduce bs_planner bs_ctrl}; do
  case $t in bs_replay) one bs_replay "$REP";; *) one $t "$RTL/$t.sv";; esac
done
