# R3 build for the KV260: the reset-corrected R2 script with the R3 name, clocks up to 300 MHz and a timing-driven strategy.
#   vivado -mode batch -source vivado/build_r3.tcl -tclargs route 1 100     (timing and size only, no bitstream)
#   vivado -mode batch -source vivado/build_r3.tcl -tclargs bit 1 100
# The route stage and the run, clock and status checks come from Khalid's R3P route.tcl.
# Not run by the author of this folder (no Vivado there). It keeps R2's checks: it exports nothing if setup or hold fails.
set root [file normalize [file join [file dirname [info script]] ..]]
set stage [lindex $argv 0]
if {$stage eq ""} { set stage project }
set k [lindex $argv 1]
if {$k eq ""} { set k 1 }
set mhz [lindex $argv 2]
if {$mhz eq ""} { set mhz 50 }
set jobs [lindex $argv 3]
if {$jobs eq ""} { set jobs 4 }
if {$stage ni {project synth route bit} || $k ni {1 2 4} || ![string is integer -strict $mhz] || $mhz<25 || $mhz>300 || ![string is integer -strict $jobs] || $jobs<1} {
 error "Arguments: project|synth|route|bit 1|2|4 MHz(25..300) jobs"
}
set boardlist [lsort -dictionary [get_board_parts -quiet xilinx.com:kv260_som:part0:*]]
if {![llength $boardlist]} { error "Install the AMD Kria KV260 SOM board files. Check get_board_parts *kv260* before retrying." }
set board [lindex $boardlist end]
set part xck26-sfvc784-2LV-c
if {![llength [get_parts -quiet $part]]} {error "Install the Vivado Kria K26 device support."}
set name bs37_r3_k${k}_${mhz}
set out [file join $root build $name $stage]
set work [file join $out project]
file mkdir $out
if {[file exists [file join $work $name.xpr]]} {error "Existing project protected. Move $work aside or open its XPR."}
create_project $name $work -part $part
set_property board_part $board [current_project]
set_property target_language Verilog [current_project]
set_property simulator_language Mixed [current_project]
add_files -norecurse [glob [file join $root rtl *.sv]]
add_files -norecurse [file join $root rtl bitsieve_kv260.v]
update_compile_order -fileset sources_1
create_bd_design system
set ps [create_bd_cell -type ip -vlnv xilinx.com:ip:zynq_ultra_ps_e ps]
apply_bd_automation -rule xilinx.com:bd_rule:zynq_ultra_ps_e -config {apply_board_preset "1"} $ps
set cfg [list CONFIG.PSU__USE__M_AXI_GP0 1 CONFIG.PSU__MAXIGP0__DATA_WIDTH 128 \
 CONFIG.PSU__USE__M_AXI_GP1 0 CONFIG.PSU__USE__M_AXI_GP2 0 \
 CONFIG.PSU__FPGA_PL0_ENABLE 1 CONFIG.PSU__CRL_APB__PL0_REF_CTRL__FREQMHZ $mhz \
 CONFIG.PSU__USE__IRQ0 0]
foreach p {2 3 4 5} {
 lappend cfg CONFIG.PSU__USE__S_AXI_GP${p} 1 CONFIG.PSU__SAXIGP${p}__DATA_WIDTH 128
}
set_property -dict $cfg $ps
set dut [create_bd_cell -type module -reference bitsieve_kv260 bitsieve]
set_property -dict [list CONFIG.K $k] $dut
set reset [create_bd_cell -type ip -vlnv xilinx.com:ip:proc_sys_reset plrst]
# Reset polarity is inferred and checked after validation.
set high [create_bd_cell -type ip -vlnv xilinx.com:ip:xlconstant one]
set_property -dict [list CONFIG.CONST_WIDTH 1 CONFIG.CONST_VAL 1] $high
set low [create_bd_cell -type ip -vlnv xilinx.com:ip:xlconstant zero]
set_property -dict [list CONFIG.CONST_WIDTH 1 CONFIG.CONST_VAL 0] $low
proc pin {path} {
 set obj [get_bd_pins -quiet $path]
 if {[llength $obj]!=1} {error "Expected one BD pin $path"}
 return $obj
}
proc intf {path} {
 set obj [get_bd_intf_pins -quiet $path]
 if {[llength $obj]!=1} {error "Expected one interface $path"}
 return $obj
}
set pl [pin ps/pl_clk0]
set nr [pin plrst/peripheral_aresetn]
connect_bd_net [pin ps/pl_resetn0] [pin plrst/ext_reset_in]
connect_bd_net [pin one/dout] [pin plrst/dcm_locked] [pin plrst/aux_reset_in]
connect_bd_net [pin zero/dout] [pin plrst/mb_debug_sys_rst]
connect_bd_net $pl [pin plrst/slowest_sync_clk] [pin ps/maxihpm0_fpd_aclk] [pin bitsieve/clk]
connect_bd_net $nr [pin bitsieve/rstn]
proc bridge {id master slave} {
 global pl nr
 set cell [create_bd_cell -type ip -vlnv xilinx.com:ip:smartconnect $id]
 set_property -dict [list CONFIG.NUM_SI 1 CONFIG.NUM_MI 1 CONFIG.NUM_CLKS 1] $cell
 connect_bd_intf_net [intf $master] [intf $id/S00_AXI]
 connect_bd_intf_net [intf $id/M00_AXI] [intf $slave]
 connect_bd_net $pl [pin $id/aclk]
 connect_bd_net $nr [pin $id/aresetn]
}
bridge ctrl ps/M_AXI_HPM0_FPD bitsieve/S_CTRL
foreach p {0 1 2 3} {
 bridge mem$p bitsieve/M${p}_AXI ps/S_AXI_HP${p}_FPD
 connect_bd_net $pl [pin ps/saxihp${p}_fpd_aclk]
}
assign_bd_address
set regs [get_bd_addr_segs -of_objects [get_bd_addr_spaces ps/Data] -filter {NAME =~ "*bitsieve*"}]
if {[llength $regs]!=1} {error "Check bitsieve/S_CTRL mapping in PS/Data."}
set_property range 4K $regs
set_property offset 0xA0000000 $regs
validate_bd_design
foreach prop {C_EXT_RESET_HIGH C_AUX_RESET_HIGH} {
    if {[get_property CONFIG.$prop [get_bd_cells /plrst]] ne "0"} {
        error "BS37 reset polarity mismatch at $prop"
    }
}
if {[get_bd_nets -of_objects [pin plrst/aux_reset_in]] ne [get_bd_nets -of_objects [pin one/dout]]} {
    error "BS37 auxiliary reset connection mismatch"
}
save_bd_design
set mf [open [file join $out address_map.txt] w]
puts $mf "Board $board. Part $part. Physical K $k. Requested PL MHz $mhz."
puts $mf "Actual configured MHz [get_property CONFIG.PSU__CRL_APB__PL0_REF_CTRL__ACT_FREQMHZ $ps]"
puts $mf "AXI-Lite [get_property offset $regs] [get_property range $regs]"
foreach p {0 1 2 3} {
 set space [get_bd_addr_spaces bitsieve/M${p}_AXI]
 set segs [get_bd_addr_segs -of_objects $space]
 set lowddr 0
 foreach seg $segs {
  set off [get_property OFFSET $seg]
  puts $mf "HP$p $seg $off [get_property RANGE $seg]"
  if {$off ne "" && $off==0 && [string match -nocase *ddr* $seg]} {set lowddr 1}
 }
 if {!$lowddr} {error "No low DDR segment found for M${p}_AXI. Inspect the address editor."}
}
close $mf
set bd [get_files system.bd]
generate_target all $bd
make_wrapper -files $bd -top
set wrapper [file join $work $name.gen sources_1 bd system hdl system_wrapper.v]
add_files -norecurse $wrapper
set_property top system_wrapper [current_fileset]
update_compile_order -fileset sources_1
# The PS IP defines pl_clk0 and constrains its internal interfaces.
# This design has no additional external PL pins, clock domains or timing exceptions.
write_bd_tcl -force [file join $out system_bd.tcl]
puts "Design ready: $work/$name.xpr"
if {$stage eq "project"} {return}
set actual [get_property CONFIG.PSU__CRL_APB__PL0_REF_CTRL__ACT_FREQMHZ $ps]
if {![string is double -strict $actual] || abs($actual-$mhz)>0.1} {error "PS clock is $actual MHz, asked for $mhz. Pick a clock the PS can make."}
proc run_checked {id args} {
 global jobs
 launch_runs $id -jobs $jobs {*}$args
 if {[llength [info commands ::wait_on_runs]]} {wait_on_runs $id} else {wait_on_run $id}
 set run [get_runs $id]; set status [get_property STATUS $run]
 if {![regexp -nocase {(synth_design|route_design|post_route_phys_opt_design|write_bitstream) Complete} $status] ||
     [get_property -quiet NEEDS_REFRESH $run] in {1 true TRUE}} {error "Check $id: $status"}
}
set ooc [get_runs -quiet -filter {IS_SYNTHESIS == 1 && NAME != "synth_1"}]
if {[llength $ooc]} {
 launch_runs $ooc -jobs $jobs
 foreach r $ooc {
  wait_on_run $r
  if {[get_property PROGRESS $r] ne "100%"} {error "OOC run failed: $r"}
 }
}
if {$mhz>100} {
 set_property strategy Flow_PerfOptimized_high [get_runs synth_1]
 set_property strategy Performance_ExplorePostRoutePhysOpt [get_runs impl_1]
}
run_checked synth_1
open_run synth_1
report_utilization -hierarchical -file [file join $out utilization_synth.rpt]
if {$stage eq "synth"} {return}
close_design
if {$stage eq "route"} {run_checked impl_1 -to_step [expr {$mhz>100 ? "post_route_phys_opt_design" : "route_design"}]} else {run_checked impl_1 -to_step write_bitstream}
open_run impl_1
if {![llength [get_clocks -quiet *]]} {error "No clocks reported. Verify PS PL0."}
report_timing_summary -delay_type min_max -report_unconstrained -max_paths 100 -nworst 1 -file [file join $out timing.rpt]
report_utilization -hierarchical -file [file join $out utilization_route.rpt]
report_methodology -file [file join $out methodology.rpt]
report_route_status -file [file join $out route.rpt]
report_drc -file [file join $out drc.rpt]
report_clock_utilization -file [file join $out clocks.rpt]
report_power -file [file join $out estimated_power.rpt]
check_timing -verbose -file [file join $out check_timing.rpt]
set ck [get_clocks -quiet clk_pl_0]
if {[llength $ck]!=1 || abs([get_property PERIOD $ck]-1000.0/$actual)>0.02} {error "clk_pl_0 is missing or has the wrong period."}
foreach crit {-setup -hold} {
 set paths [get_timing_paths $crit -max_paths 1]
 if {![llength $paths] || [get_property SLACK $paths]<0} {error "Missing paths or negative $crit slack. No release exported."}
}
if {[llength [get_drc_violations -quiet -filter {SEVERITY == "Error"}]]} {error "DRC errors. Review drc.rpt."}
foreach crit {-setup -hold} {puts "R3 $crit slack [get_property SLACK [get_timing_paths $crit -max_paths 1]] ns at $actual MHz"}
if {$stage eq "route"} {puts "Routed. Reports in $out. No bitstream written."; return}
set hwh [glob -nocomplain [file join $work $name.gen sources_1 bd system hw_handoff system.hwh]]
if {[llength $hwh]!=1} {error "system.hwh is missing. Check the BD output products."}
set bit [file join $work $name.runs impl_1 system_wrapper.bit]
if {![file isfile $bit]} {error "Expected system_wrapper.bit in impl_1."}
write_hw_platform -fixed -include_bit -force [file join $out $name.xsa]
file copy -force $bit [file join $out $name.bit]
file copy -force [lindex $hwh 0] [file join $out $name.hwh]
puts "Inspect reports before deployment. Outputs in $out"
