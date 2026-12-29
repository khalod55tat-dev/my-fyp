#!/usr/bin/env bash
# formal check (SAT): hand-mapped bsf_muxadd == behavioural bsf_muxadd for all inputs
H=$(cd "$(dirname "$0")" && pwd); O=$(mktemp -d); sed -n '/^module bsf_muxadd/,/^endmodule/p' $H/../../../rtl/sf/bsf_lanes.sv | sed 's/bsf_muxadd/gold/' > $O/g.sv; sed 's/module bsf_muxadd/module gate/' $H/muxadd_xcup.v > $O/h.v
yosys -q -p "read_verilog -sv $O/g.sv; read_verilog $O/h.v; read_verilog -lib -D _ABC $(ls /usr/share/yosys/xilinx/cells_sim.v 2>/dev/null)" >/dev/null 2>&1
yosys -p "read_verilog -sv $O/g.sv $O/h.v; read_verilog /usr/share/yosys/xilinx/cells_sim.v; hierarchy -check; proc; miter -equiv -flatten gold gate m; hierarchy -top m; flatten; opt; sat -verify -prove trigger 0 m" 2>&1 | grep -iE "success|fail|error" | tail -2; rm -rf $O
