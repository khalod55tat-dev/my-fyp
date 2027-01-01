proc datafile {path} {
 set f [open $path rb]
 set s [read $f]
 close $f
 return $s
}
proc save_text {path s} {
 set f [open $path {WRONLY CREAT EXCL}]
 puts $f $s
 close $f
}
proc select_sources {root variant} {
 source [file join $root tcl sources.tcl]
 set paths {}
 foreach item [dict get $manifest $variant] {
  lassign $item fn bytes crc
  set p [file join $root rtl $variant $fn]
  if {![file isfile $p] || [file size $p]!=$bytes} {error "Check original RTL file $p"}
  if {[llength [info commands zlib]] && [format %08x [zlib crc32 [datafile $p]]] ne $crc} {
   error "RTL checksum mismatch: $p. Re-extract the tested package."
  }
  lappend paths $p
 }
 if {[llength $paths]!=7} {error "Expected seven RTL sources"}
 return $paths
}
proc route_check {s} {
 if {![regexp -nocase {routable nets[^:]*:[[:space:]]*([0-9]+)} $s -> total] ||
     ![regexp -nocase {fully routed nets[^:]*:[[:space:]]*([0-9]+)} $s -> done] ||
     ![regexp -nocase {nets with routing errors[^:]*:[[:space:]]*([0-9]+)} $s -> bad] ||
     $total==0 || $total!=$done || $bad!=0} {error "Routing incomplete or unrecognized. Inspect route.rpt."}
 return $total
}
proc timing_check {s} {
 if {![regexp -nocase {All user specified timing constraints are met} $s]} {
  error "Timing summary did not confirm all constraints, including pulse width. Inspect timing.rpt."
 }
}
proc coverage_check {s} {
 foreach what {no_clock unconstrained_internal_endpoints loops latch_loops} {
  set pat [format {checking[[:space:]]+%s[[:space:]]+\(([0-9]+)\)} $what]
  if {![regexp -nocase $pat $s -> count] || $count!=0} {error "Check timing coverage: $what. See check_timing.rpt."}
 }
}
proc check_slack {type slack} {
 if {![regexp {^[+-]?[0-9]+([.][0-9]+)?$} $slack] || $slack<0} {error "$type slack $slack ns. See timing.rpt."}
}
proc period_check {actual period} {
 if {![regexp {^[0-9]+([.][0-9]+)?$} $period] || abs($period-1000.0/$actual)>0.02} {error "PL clock period $period ns disagrees with $actual MHz."}
}
proc wait_stage {id step jobs} {
 if {$step eq "route_design"} {launch_runs $id -jobs $jobs -to_step $step} else {launch_runs $id -jobs $jobs}
 if {[llength [info commands ::wait_on_runs]]} {::wait_on_runs $id} else {::wait_on_run $id}
 set run [get_runs $id]
 set status [get_property STATUS $run]
 if {![regexp -nocase "${step} Complete" $status] || [get_property -quiet NEEDS_REFRESH $run] in {1 true TRUE}} {
  error "$id status $status. Inspect runme.log."
 }
}
