# ooc.tcl -- out-of-context synthesis + place + route of one block; first Vivado check of the RTL (no board files needed).
#   vivado -mode batch -source fpga/ooc.tcl -tclargs <top> [period_ns] [synth|route] [param=value ...]
#   vivado -mode batch -source fpga/ooc.tcl -tclargs bs_lanes 4.0
#   vivado -mode batch -source fpga/ooc.tcl -tclargs bs_kv260 4.0 route TOPK=0 REFINE=0
# Tops worth running, in this order: bs_lanes (x4 in the design), bs_planner, bs_refine (deepest paths in the Yosys
# estimate), bs_core, bs_kv260. Reports go to work/vivado/<top>_<period>[_params]/, one line per run to work/vivado/ooc.csv.
# Written on 24 Dec 2026 and tested only with fpga/test/mock.tcl, not in Vivado yet.
source [file join [file dirname [file normalize [info script]]] sources.tcl]
set PART xck26-sfvc784-2LV-c
if {[llength $argv] < 1} { error "usage: -tclargs <top> \[period_ns\] \[synth|route\] \[param=value ...\]" }
set top [lindex $argv 0]
set period [expr {[llength $argv] > 1 ? [lindex $argv 1] : 4.0}]
set step [expr {[llength $argv] > 2 ? [lindex $argv 2] : "route"}]
if {![string is double -strict $period] || $period <= 0} { error "bad period '$period'" }
if {$step ni {synth route}} { error "step must be synth or route" }
set gen {}; set tag ${top}_$period
foreach p [lrange $argv 3 end] { if {![regexp {^\w+=\w+$} $p]} { error "bad parameter '$p'" }; lappend gen -generic $p; append tag _[string map {= ""} $p] }
set dir [file join $BS_WORK $tag]; file mkdir $dir

create_project -in_memory -part $PART
read_verilog -sv [bs_board_files]
read_verilog [bs_top_file]
read_mem [bs_rom_file]
set xdc [open $dir/clk.xdc w]
puts $xdc "create_clock -name clk -period $period \[get_ports [expr {$top eq {bs_kv260} ? {aclk} : {clk}}]\]"
close $xdc
read_xdc -mode out_of_context $dir/clk.xdc

synth_design -top $top -part $PART -mode out_of_context -flatten_hierarchy rebuilt {*}$gen
set n [get_msg_config -count -severity {CRITICAL WARNING}]
if {$n > 0} { puts "WARNING: $n critical warnings in synthesis, read the log (a missing ROM file shows up here)" }
report_utilization -hierarchical -file $dir/synth_util_hier.rpt
if {$step eq "route"} {
  opt_design; place_design; phys_opt_design; route_design
  write_checkpoint -force $dir/routed.dcp
  report_route_status -file $dir/route_status.rpt
}
report_utilization -hierarchical -file $dir/util_hier.rpt
report_utilization -file $dir/util.rpt
report_timing_summary -max_paths 20 -file $dir/timing_summary.rpt
report_timing -delay_type max -max_paths 50 -nworst 1 -unique_pins -file $dir/paths.rpt
report_design_analysis -logic_level_distribution -file $dir/logic_levels.rpt
report_ram_utilization -file $dir/ram.rpt
report_control_sets -verbose -file $dir/control_sets.rpt
report_drc -file $dir/drc.rpt
report_power -file $dir/power_vectorless.rpt

proc used {rep name} { if {[regexp -line "^\\|\\s*[string map {( \\( ) \\)} $name]\\*?\\s*\\|\\s*(\[0-9.\]+)" $rep -> v]} { return $v }; return NA }
set u [report_utilization -return_string]
set wns [get_property SLACK [get_timing_paths -delay_type max -max_paths 1]]
set whs [get_property SLACK [get_timing_paths -delay_type min -max_paths 1]]
set csv [file join $BS_WORK ooc.csv]; set new [expr {![file exists $csv]}]
set f [open $csv a]
if {$new} { puts $f "top,params,step,period_ns,wns,whs,fmax_mhz,clb_lut,lut_mem,ff,carry8,bram,dsp" }
set fmax [expr {[string is double -strict $wns] ? [format %.1f [expr {1000.0 / ($period - $wns)}]] : "NA"}]
puts $f [join [list $top [join [lrange $argv 3 end] " "] $step $period $wns $whs $fmax [used $u {CLB LUTs}] [used $u {  LUT as Memory}] [used $u {CLB Registers}] [used $u {CARRY8}] [used $u {Block RAM Tile}] [used $u {DSPs}]] ,]
close $f
puts "BitSieve OOC $top: period $period ns, WNS $wns, WHS $whs, about $fmax MHz ($step), LUT [used $u {CLB LUTs}], FF [used $u {CLB Registers}]. Reports in $dir"
if {[string is double -strict $wns] && $wns < 0} { puts "TIMING NOT MET: see $dir/paths.rpt" }
