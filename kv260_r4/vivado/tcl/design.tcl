# Invoked by run.tcl inside the build procedure.
set boardlist [lsort -dictionary [get_board_parts -quiet xilinx.com:kv260_som:part0:*]]
if {![llength $boardlist]} { error "Install the AMD Kria KV260 SOM board files. Check get_board_parts *kv260* before retrying." }
set board [lindex $boardlist end]
if {"xilinx.com:kv260_som:part0:1.4" in $boardlist} {set board xilinx.com:kv260_som:part0:1.4}
set part xck26-sfvc784-2LV-c
if {![llength [get_parts -quiet $part]]} {error "Install the Vivado Kria K26 device support."}
create_project $name $work -part $part
set_property board_part $board [current_project]
set_property target_language Verilog [current_project]
set_property simulator_language Mixed [current_project]
add_files -norecurse $files
update_compile_order -fileset sources_1
create_bd_design system
set ps [create_bd_cell -type ip -vlnv xilinx.com:ip:zynq_ultra_ps_e ps]
apply_bd_automation -rule xilinx.com:bd_rule:zynq_ultra_ps_e -config {apply_board_preset "1"} $ps
set cfg [list CONFIG.PSU__USE__M_AXI_GP0 1 CONFIG.PSU__MAXIGP0__DATA_WIDTH 128 \
 CONFIG.PSU__USE__M_AXI_GP1 0 CONFIG.PSU__USE__M_AXI_GP2 0 \
 CONFIG.PSU__FPGA_PL0_ENABLE 1 CONFIG.PSU__CRL_APB__PL0_REF_CTRL__FREQMHZ $ps_request \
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
# K26 preset gives ~142.856 MHz from a direct 150 MHz request.
# For 150 MHz use the established 100 MHz PL0 setting and a single MMCM.
if {$wizard} {
 set wiz [create_bd_cell -type ip -vlnv xilinx.com:ip:clk_wiz clk150]
 set_property -dict [list CONFIG.PRIM_SOURCE {No_buffer} CONFIG.PRIMITIVE {MMCM} \
     CONFIG.CLKOUT1_REQUESTED_OUT_FREQ {150.000} CONFIG.USE_RESET {false} CONFIG.USE_LOCKED {true}] $wiz
 connect_bd_net [pin ps/pl_clk0] [pin clk150/clk_in1]
 set clkpin clk150/clk_out1
 connect_bd_net [pin clk150/locked] [pin plrst/dcm_locked]
 connect_bd_net [pin one/dout] [pin plrst/aux_reset_in]
} else {
 set clkpin ps/pl_clk0
 connect_bd_net [pin one/dout] [pin plrst/dcm_locked] [pin plrst/aux_reset_in]
}
set pl [pin $clkpin]
set nr [pin plrst/peripheral_aresetn]
connect_bd_net [pin ps/pl_resetn0] [pin plrst/ext_reset_in]
connect_bd_net [pin zero/dout] [pin plrst/mb_debug_sys_rst]
connect_bd_net $pl [pin plrst/slowest_sync_clk] [pin ps/maxihpm0_fpd_aclk] [pin bitsieve/clk]
connect_bd_net $nr [pin bitsieve/rstn]
proc bridge {id master slave} {
 upvar 1 pl pl nr nr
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
set pairs {
 {ps/pl_resetn0 plrst/ext_reset_in} {plrst/peripheral_aresetn bitsieve/rstn}
 {zero/dout plrst/mb_debug_sys_rst}
}
if {$wizard} {
 lappend pairs {ps/pl_clk0 clk150/clk_in1} {clk150/locked plrst/dcm_locked}
} else {lappend pairs {one/dout plrst/dcm_locked}}
foreach sink {bitsieve/clk plrst/slowest_sync_clk ps/maxihpm0_fpd_aclk ctrl/aclk} {
 lappend pairs [list $clkpin $sink]
}
foreach idx {0 1 2 3} {
 lappend pairs [list $clkpin mem${idx}/aclk] [list $clkpin ps/saxihp${idx}_fpd_aclk]
}
foreach pair $pairs {
 lassign $pair left right
 set net [get_bd_nets -of_objects [pin $left]]
 if {[llength $net]!=1 || $net ne [get_bd_nets -of_objects [pin $right]]} {error "Connection mismatch $left and $right"}
}
if {[get_property CONFIG.K $dut] != 1} {error "Expected K1"}
if {[get_property OFFSET $regs] != 0xA0000000 || [get_property RANGE $regs] != 4096} {error "Check control aperture."}
set ps_actual [get_property CONFIG.PSU__CRL_APB__PL0_REF_CTRL__ACT_FREQMHZ $ps]
set pin_hz [get_property -quiet CONFIG.FREQ_HZ [pin $clkpin]]
set clkinfo "PS PL0 request $ps_request MHz, configured $ps_actual MHz\n"
append clkinfo "Core target $target MHz. Clock net source $clkpin. Reported pin Hz $pin_hz\n"
foreach key {SRCSEL DIVISOR0 DIVISOR1} {
 append clkinfo "PL0 $key [get_property -quiet CONFIG.PSU__CRL_APB__PL0_REF_CTRL__$key $ps]\n"
}
if {$wizard} {
 if {![catch {report_property -all -return_string $wiz} wprops]} {append clkinfo "$wprops\n"}
}
save_text [file join $review clock_config.txt] $clkinfo
puts "BS37 CLOCK: PL0 $ps_actual MHz. $clkpin target $target MHz. Pin Hz $pin_hz"
if {![string is double -strict $ps_actual] || $ps_actual<=0 || abs($ps_actual-$ps_expected)>0.02} {
 error "Unexpected PS clock $ps_actual MHz, expected near $ps_expected. See clock_config.txt."
}
if {$pin_hz ne "" && (![string is double -strict $pin_hz] || abs($pin_hz/1e6-$target)>0.1)} {
 error "Clock pin $clkpin differs from target $target MHz. See clock_config.txt."
}
save_bd_design
set mf [open [file join $review address_map.txt] w]
puts $mf "Board $board. Part $part. Physical K $k. Core target $target MHz."
puts $mf "PS PL0 configured MHz [get_property CONFIG.PSU__CRL_APB__PL0_REF_CTRL__ACT_FREQMHZ $ps]"
puts $mf "AXI-Lite [get_property offset $regs] [get_property range $regs]"
foreach p {0 1 2 3} {
 set space [get_bd_addr_spaces bitsieve/M${p}_AXI]
 set segs [get_bd_addr_segs -of_objects $space]
 set lowddr 0
 foreach seg $segs {
  set off [get_property OFFSET $seg]
  puts $mf "HP$p $seg $off [get_property RANGE $seg]"
  if {$off ne "" && $off==0 && [string match -nocase *ddr* $seg] && [get_property RANGE $seg] >= 0x80000000} {set lowddr 1}
 }
 if {!$lowddr} {close $mf;error "No low DDR segment found for M${p}_AXI. Inspect the address editor."}
}
close $mf
# Preserve actual interface properties for review without requiring a project upload.
set details ""
foreach p {0 1 2 3} {
 foreach side [list bitsieve/M${p}_AXI ps/S_AXI_HP${p}_FPD] {
  if {[catch {report_property -all -return_string [intf $side]} report]} {
   append details "Could not inspect $side ($report)\n"
  } else {append details "$side\n$report\n"}
 }
}
save_text [file join $review interfaces.txt] $details
set bd [get_files system.bd]
generate_target all $bd
make_wrapper -files $bd -top
set wrapper [file join $work $name.gen sources_1 bd system hdl system_wrapper.v]
if {![file isfile $wrapper]} {error "Missing wrapper $wrapper"}
add_files -norecurse $wrapper
set_property top system_wrapper [current_fileset]
update_compile_order -fileset sources_1
# Use Vivado clock propagation. No clock overrides or timing exceptions.
write_bd_tcl -force [file join $out system_bd.tcl]
puts "Design ready: $work/$name.xpr"
