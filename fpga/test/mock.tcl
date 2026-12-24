# mock.tcl -- runs ooc.tcl and kv260_bd.tcl in plain tclsh with stand-ins for the Vivado commands. This catches typos,
# wrong variables, missing files and unconnected pins; it cannot show that Vivado accepts the design.   tclsh fpga/test/mock.tcl
set here [file dirname [file normalize [info script]]]; set tmp [file join /tmp bs_mock_[pid]]; file mkdir $tmp
set bad 0; proc ok {c msg} { global bad; if {![uplevel 1 [list expr $c]]} { incr bad; puts "FAIL: $msg" } }
set setup {
  set log {}; set conn {}
  proc rec {args} { global log; lappend log $args }
  foreach c {create_project set_property add_files update_compile_order create_bd_design apply_bd_automation validate_bd_design save_bd_design launch_runs wait_on_run open_run
             write_hw_platform read_verilog read_mem read_xdc synth_design opt_design place_design phys_opt_design route_design write_checkpoint report_route_status report_timing_summary
             report_timing report_design_analysis report_ram_utilization report_control_sets report_drc report_power assign_bd_address} {
    proc $c {args} "rec $c {*}\$args"
  }
  foreach c {current_project current_fileset get_files get_bd_cells get_bd_pins get_bd_intf_pins get_bd_addr_spaces get_bd_addr_segs get_runs} { proc $c {args} { return [lindex $args end] } }
  proc get_timing_paths {args} { return path }
  proc get_property {p o} { if {$p eq "SLACK"} { return 0.123 }; return "100%" }
  proc get_msg_config {args} { return 0 }
  proc get_board_parts {args} { return {xilinx.com:kv260_som:part0:1.3 xilinx.com:kv260_som:part0:1.4} }
  proc get_ipdefs {args} { regexp {NAME == (\w+)} [lindex $args end] -> n; return [list xilinx.com:ip:$n:3.9 xilinx.com:ip:$n:3.10] }
  proc create_bd_cell {args} { rec create_bd_cell {*}$args; return [lindex $args end] }
  proc connect_bd_net {a b} { global conn; if {[dict exists $conn $b]} { error "$b driven twice" }; dict set conn $b $a }
  proc connect_bd_intf_net {a b} { global conn; dict set conn $b $a }
  proc make_wrapper {args} { return bd_wrapper.v }
  proc report_utilization {args} { rec report_utilization {*}$args; if {"-return_string" in $args} { return "| CLB LUTs*                  | 1234 |     0 |\n|   LUT as Memory            |  56 |\n| CLB Registers              |  789 |\n| CARRY8 | 12 |\n| Block RAM Tile | 4.5 |\n| DSPs | 3 |" } }
}
proc run {script argv_ work} {                 ;# fresh interpreter per run, output below $work
  global setup env; set env(BS_WORK) $work; set i [interp create]; $i eval $setup; $i eval [list set argv $argv_]
  set rc [catch {$i eval [list source $script]} msg]; return [list $i $rc $msg]
}
# ---- ooc.tcl
lassign [run $here/../ooc.tcl {bs_kv260 4.0 route TOPK=0 REFINE=0} $tmp/a] i rc msg
ok {$rc == 0} "ooc.tcl: $msg"
set log [$i eval {set log}]; set names [lmap l $log {lindex $l 0}]
ok {[lsearch $names synth_design] < [lsearch $names place_design] && [lsearch $names place_design] < [lsearch $names route_design]} "ooc.tcl: step order"
ok {[string match "*-top bs_kv260 *-generic TOPK=0 -generic REFINE=0*" $log]} "ooc.tcl: parameters not passed"
foreach l $log { if {[lindex $l 0] in {read_verilog read_mem}} { foreach f [lindex $l end] { ok {[file exists $f]} "missing $f" } } }
set f [open $tmp/a/ooc.csv]; set csv [read $f]; close $f
ok {[string match "*bs_kv260,TOPK=0 REFINE=0,route,4.0,0.123,0.123,257.9,1234,56,789,12,4.5,3*" $csv]} "ooc.csv: $csv"
set f [open $tmp/a/bs_kv260_4.0_TOPK0_REFINE0/clk.xdc]; ok {[string match "*get_ports aclk*" [read $f]]} "clock port of bs_kv260"; close $f
lassign [run $here/../ooc.tcl {bs_lanes abc} $tmp/b] i rc msg; ok {$rc == 1 && [string match "bad period*" $msg]} "ooc.tcl must reject a bad period"
# ---- kv260_bd.tcl
lassign [run $here/../kv260_bd.tcl {mhz=200 refine=0} $tmp/c] i rc msg; ok {$rc == 0} "kv260_bd.tcl: $msg"
set conn [$i eval {set conn}]; set log [$i eval {set log}]
foreach p {bitsieve/aclk bitsieve/aresetn ps/pl_ps_irq0 ps/maxihpm0_fpd_aclk ps/saxihp0_fpd_aclk ps/saxihp1_fpd_aclk ps/saxihp2_fpd_aclk ps/saxihp3_fpd_aclk rst/slowest_sync_clk rst/ext_reset_in
           bitsieve/s_axi_ctl ps/S_AXI_HP0_FPD ps/S_AXI_HP1_FPD ps/S_AXI_HP2_FPD ps/S_AXI_HP3_FPD} { ok {[dict exists $conn $p]} "$p is not connected" }
ok {[llength [lsearch -all -index 0 $log assign_bd_address]] == 9} "9 address assignments expected"
ok {[string match "*zynq_ultra_ps_e:3.10*" $log]} "newest IP version not picked"; ok {[string match "*FREQMHZ 200*" $log] && [string match "*CONFIG.REFINE 0*" $log]} "options not passed"
ok {"launch_runs" ni [lmap l $log {lindex $l 0}]} "must not build without 'build'"
# every bus pin named in the scripts must exist in bs_kv260.v
set f [open $here/../../rtl/board/bs_kv260.v]; set v [read $f]; close $f
foreach p {aclk aresetn irq s_axi_ctl_awaddr m_axi_hp0_araddr m_axi_hp3_rready} { ok {[regexp "\\m$p\\M" $v]} "port $p not in bs_kv260.v" }
append setup {
  proc launch_runs {args} { rec launch_runs {*}$args; global dir; file mkdir $dir/bitsieve.runs/impl_1; close [open $dir/bitsieve.runs/impl_1/bd_wrapper.bit w] }
}
lassign [run $here/../kv260_bd.tcl {build} $tmp/e] i rc msg; ok {$rc == 0} "kv260_bd.tcl build: $msg"
ok {[file exists $tmp/e/kv260/bitsieve.bit] && [file exists $tmp/e/kv260/bitsieve.bif]} "bitstream or .bif missing"
lassign [run $here/../kv260_bd.tcl {build} $tmp/e] i rc msg; ok {$rc == 1 && [string match "*exists*" $msg]} "an existing project must not be overwritten"
lassign [run $here/../kv260_bd.tcl {foo} $tmp/d] i rc msg; ok {$rc == 1} "unknown argument accepted"
file delete -force $tmp
puts "mock Vivado: [expr {$bad ? {FAIL} : {PASS}}]"; exit $bad
