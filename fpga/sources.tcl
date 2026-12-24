# RTL file lists, used by ooc.tcl and kv260_bd.tcl. bs_soc / bs_pcpi / picorv32 are the RISC-V system, not the board top.
set BS_ROOT [file normalize [file join [file dirname [info script]] ..]]
# reports and projects go here (set BS_WORK in the environment to move them)
set BS_WORK [expr {[info exists env(BS_WORK)] ? $env(BS_WORK) : [file join $BS_ROOT work vivado]}]
proc bs_core_files {} {
  global BS_ROOT; set l {}
  foreach f [lsort [glob $BS_ROOT/rtl/bs_*.sv]] { if {[file tail $f] ni {bs_soc.sv bs_pcpi.sv}} { lappend l $f } }
  return $l
}
proc bs_board_files {} { global BS_ROOT; return [concat [bs_core_files] [lsort [glob $BS_ROOT/rtl/board/*.sv]]] }
proc bs_top_file {} { global BS_ROOT; return $BS_ROOT/rtl/board/bs_kv260.v }
proc bs_rom_file {} { global BS_ROOT; return $BS_ROOT/rtl/bs_gumbel_rom.hex }
