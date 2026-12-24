# dc.tcl -- Design Compiler run of one block, first area / timing numbers for the ASIC part of the FYP.
#   export BS_LIBS="/path/slow.db ..."  BS_TOP=bs_router  BS_PERIOD=4.0 (library time units)   dc_shell -f asic/dc.tcl
# Memories are plain arrays in the RTL. Design Compiler builds them from flip-flops, which is only sensible for small ones:
# start with bs_router, bs_guard, bs_dcheck, bs_agu, bs_ctrl. bs_lanes, bs_replay, bs_topk, bs_gumbel and bs_spad need
# SRAM / ROM macros first (see asic/README.md). Not run yet: no Synopsys licence was available where it was written.
foreach v {BS_LIBS BS_TOP BS_PERIOD} { if {![info exists env($v)] || $env($v) eq ""} { puts "set $v first"; exit 1 } }
set root [file normalize [file join [file dirname [info script]] ..]]
set top $env(BS_TOP); set period $env(BS_PERIOD); set out $root/work/dc/${top}_$period; file mkdir $out
set_app_var target_library $env(BS_LIBS)
set_app_var link_library [concat * $env(BS_LIBS)]
define_design_lib WORK -path $out/WORK
set files {}
foreach f [concat [lsort [glob $root/rtl/bs_*.sv]] [lsort [glob $root/rtl/board/*.sv]]] { if {[file tail $f] ni {bs_soc.sv bs_pcpi.sv}} { lappend files $f } }
if {![analyze -format sverilog $files]} { exit 1 }
if {![elaborate $top]} { exit 1 }
current_design $top
if {![link]} { exit 1 }
check_design > $out/check_design.rpt
create_clock -name clk -period $period [get_ports clk]
set_clock_uncertainty [expr {0.05 * $period}] [get_clocks clk]
set in [remove_from_collection [all_inputs] [get_ports {clk rst_n}]]
set_input_delay  [expr {0.3 * $period}] -clock clk $in
set_output_delay [expr {0.3 * $period}] -clock clk [all_outputs]
set_false_path -from [get_ports rst_n]
set_max_area 0
compile_ultra -no_autoungroup
report_qor > $out/qor.rpt
report_area -hierarchy > $out/area.rpt
report_timing -delay_type max -max_paths 20 -nworst 1 > $out/setup.rpt
report_constraint -all_violators > $out/violations.rpt
report_power -hierarchy > $out/power_vectorless.rpt
write -format verilog -hierarchy -output $out/$top.v
write_sdc $out/$top.sdc
write_sdf $out/$top.sdf
puts "BitSieve DC $top at $period: reports in $out"
exit
