# Quick timing of the core alone (no block design, about the time of one synthesis):
#   vivado -mode batch -source vivado/ooc_r3.tcl -tclargs 1 250        (K, target MHz)
# Writes ooc_k<K>_<MHz>_{timing,util}.rpt. Core only: the full system will be slower than this number.
set k [lindex $argv 0]; if {$k eq ""} {set k 1}
set mhz [lindex $argv 1]; if {$mhz eq ""} {set mhz 250}
set root [file normalize [file join [file dirname [info script]] ..]]
create_project -in_memory -part xck26-sfvc784-2LV-c
read_verilog -sv [glob [file join $root rtl *.sv]]
synth_design -mode out_of_context -top bs_core -generic K=$k -flatten_hierarchy rebuilt
create_clock -period [expr {1000.0/$mhz}] -name clk [get_ports clk]
opt_design; place_design -directive Explore; phys_opt_design -directive AggressiveExplore; route_design -directive Explore
report_timing_summary -max_paths 20 -file ooc_k${k}_${mhz}_timing.rpt
report_utilization -hierarchical -file ooc_k${k}_${mhz}_util.rpt
set wns [get_property SLACK [get_timing_paths -setup -max_paths 1]]
puts "R3 K=$k: WNS $wns ns at $mhz MHz, about [format %.0f [expr {1000.0/(1000.0/$mhz-$wns)}]] MHz for the core alone"
