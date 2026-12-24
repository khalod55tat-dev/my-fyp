# kv260_bd.tcl -- Vivado project for the KV260: Zynq PS + bs_kv260 on the four HP ports. Needs the Kria board files.
#   vivado -mode batch -source fpga/kv260_bd.tcl -tclargs [build] [mhz=250] [topk=1] [refine=1]
# Without "build" the project and block design are created and validated only (open work/vivado/kv260/bitsieve.xpr).
# With "build" it also runs synthesis + implementation and writes bitsieve.bit, bitsieve.xsa and bitsieve.bif.
# Written on 24 Dec 2026 and tested only with fpga/test/mock.tcl, not in Vivado yet.
source [file join [file dirname [file normalize [info script]]] sources.tcl]
array set opt {build 0 mhz 250 topk 1 refine 1}
foreach a $argv {
  if {$a eq "build"} { set opt(build) 1 } elseif {[regexp {^(mhz|topk|refine)=(\d+)$} $a -> k v]} { set opt($k) $v } else { error "unknown argument '$a'" }
}
set dir [file join $BS_WORK kv260]
if {[file exists $dir]} { error "$dir exists: rename or delete it first" }
set bp [lindex [lsort -dictionary [get_board_parts -quiet *kv260_som*]] end]
if {$bp eq ""} { error "no KV260 board files: Vivado > Tools > Vivado Store > Boards > Kria KV260. They hold the DDR4 settings of the PS." }
create_project bitsieve $dir -part xck26-sfvc784-2LV-c
set_property board_part $bp [current_project]
add_files -norecurse [concat [bs_board_files] [bs_top_file] [bs_rom_file]]
set_property file_type {Memory Initialization Files} [get_files [bs_rom_file]]
update_compile_order -fileset sources_1

proc newest {name} { set l [lsort -dictionary [get_ipdefs -all -filter "NAME == $name"]]; if {$l eq ""} { error "IP $name not found" }; return [lindex $l end] }
create_bd_design bd
set ps [create_bd_cell -type ip -vlnv [newest zynq_ultra_ps_e] ps]
apply_bd_automation -rule xilinx.com:bd_rule:zynq_ultra_ps_e -config {apply_board_preset "1"} $ps
# S_AXI_GP2..5 are the PL names of S_AXI_HP0..3_FPD
set cfg [list CONFIG.PSU__USE__M_AXI_GP0 1 CONFIG.PSU__USE__M_AXI_GP1 0 CONFIG.PSU__USE__M_AXI_GP2 0 CONFIG.PSU__MAXIGP0__DATA_WIDTH 32 \
  CONFIG.PSU__FPGA_PL0_ENABLE 1 CONFIG.PSU__CRL_APB__PL0_REF_CTRL__FREQMHZ $opt(mhz) CONFIG.PSU__USE__IRQ0 1]
foreach g {2 3 4 5} { lappend cfg CONFIG.PSU__USE__S_AXI_GP$g 1 CONFIG.PSU__SAXIGP${g}__DATA_WIDTH 128 }
set_property -dict $cfg $ps
create_bd_cell -type ip -vlnv [newest proc_sys_reset] rst
create_bd_cell -type module -reference bs_kv260 bitsieve
set_property -dict [list CONFIG.TOPK $opt(topk) CONFIG.REFINE $opt(refine)] [get_bd_cells bitsieve]

set clk [get_bd_pins ps/pl_clk0]
foreach p {rst/slowest_sync_clk bitsieve/aclk ps/maxihpm0_fpd_aclk ps/saxihp0_fpd_aclk ps/saxihp1_fpd_aclk ps/saxihp2_fpd_aclk ps/saxihp3_fpd_aclk} { connect_bd_net $clk [get_bd_pins $p] }
connect_bd_net [get_bd_pins ps/pl_resetn0] [get_bd_pins rst/ext_reset_in]
connect_bd_net [get_bd_pins rst/peripheral_aresetn] [get_bd_pins bitsieve/aresetn]
connect_bd_net [get_bd_pins bitsieve/irq] [get_bd_pins ps/pl_ps_irq0]
proc link {name from to} {                     ;# one 1:1 SmartConnect: converts protocol, ID and address widths
  global clk
  create_bd_cell -type ip -vlnv [newest smartconnect] $name
  set_property -dict {CONFIG.NUM_SI 1 CONFIG.NUM_MI 1} [get_bd_cells $name]
  connect_bd_net $clk [get_bd_pins $name/aclk]
  connect_bd_net [get_bd_pins rst/peripheral_aresetn] [get_bd_pins $name/aresetn]
  connect_bd_intf_net [get_bd_intf_pins $from] [get_bd_intf_pins $name/S00_AXI]
  connect_bd_intf_net [get_bd_intf_pins $name/M00_AXI] [get_bd_intf_pins $to]
}
link sc_ctl ps/M_AXI_HPM0_FPD bitsieve/s_axi_ctl
foreach i {0 1 2 3} { link sc_hp$i bitsieve/m_axi_hp$i ps/S_AXI_HP${i}_FPD }

# addresses: registers at 0xA000_0000 (sw/bs_board.c), DDR at its normal place, nothing else visible to the engine
assign_bd_address -offset 0xA0000000 -range 128K -target_address_space [get_bd_addr_spaces ps/Data] [get_bd_addr_segs bitsieve/s_axi_ctl/reg0]
foreach i {0 1 2 3} g {2 3 4 5} {
  foreach seg {LOW HIGH} { assign_bd_address -target_address_space [get_bd_addr_spaces bitsieve/m_axi_hp$i] [get_bd_addr_segs ps/SAXIGP$g/HP${i}_DDR_$seg] }
}
validate_bd_design
save_bd_design
set w [make_wrapper -files [get_files bd.bd] -top]
add_files -norecurse $w
set_property top bd_wrapper [current_fileset]
update_compile_order -fileset sources_1
puts "BitSieve: block design ready in $dir (PL clock $opt(mhz) MHz, TOPK $opt(topk), REFINE $opt(refine))"

if {$opt(build)} {
  set_property strategy Performance_ExplorePostRoutePhysOpt [get_runs impl_1]
  launch_runs impl_1 -to_step write_bitstream -jobs 4
  wait_on_run impl_1
  if {[get_property PROGRESS [get_runs impl_1]] ne "100%"} { error "implementation failed: see $dir/bitsieve.runs/impl_1" }
  open_run impl_1
  report_utilization -hierarchical -file $dir/util_hier.rpt
  report_timing_summary -file $dir/timing_summary.rpt
  report_power -file $dir/power_vectorless.rpt
  set wns [get_property SLACK [get_timing_paths -delay_type max -max_paths 1]]
  file copy -force [glob $dir/bitsieve.runs/impl_1/*.bit] $dir/bitsieve.bit
  write_hw_platform -fixed -include_bit -force $dir/bitsieve.xsa
  set f [open $dir/bitsieve.bif w]; puts $f "all: { \[destination_device = pl\] bitsieve.bit }"; close $f
  puts "BitSieve: bitstream written, WNS $wns ns[expr {$wns < 0 ? { -- TIMING NOT MET, do not load it} : {}}]"
}
