#!/usr/bin/env bash
# Yosys 0.33 estimate (synth_xilinx -family xcup, not Vivado) of the bs_core glue + bs_ctrl before / after Run 32:
# every sub-block (front-end, planner, engine, bs_gumbel, bs_topk, bs_refine) is a black box, so the numbers are
# bs_ctrl + the core glue (Run 32: HP-port mux, x snoop, row-list hand-off, sk arbitration, token words).
# bs_core_run31.sv / bs_ctrl_run31.sv = rtl/ at commit f8e2b3e (before Run 32).
cd "$(dirname "$0")"; R=../../../rtl
BB="$R/bs_frontend.sv $R/bs_planner.sv $R/bs_engine.sv $R/bs_gumbel.sv $R/bs_topk.sv $R/bs_refine.sv"
for v in run31 run32; do
  if [ $v = run31 ]; then src="bs_ctrl_run31.sv bs_core_run31.sv"; else src="$R/bs_ctrl.sv $R/bs_core.sv"; fi
  yosys -q -p "read_verilog -sv -lib $BB; read_verilog -sv $src; synth_xilinx -family xcup -top bs_core -nolutram -noiopad; tee -o core_${v}_stat.txt stat" > core_$v.log 2>&1
  echo "== bs_core glue + bs_ctrl $v"; grep -E "LUT[1-6] |FDCE|FDRE|FDPE|FDSE|CARRY8|Number of cells" core_${v}_stat.txt
done
