namespace eval ::bs37 {
 variable root [file dirname [file dirname [file normalize [info script]]]]
 source [file join $root tcl checks.tcl]
}
proc ::bs37::execute {variant mhz stage jobs name out review} {
 variable root
 upvar 1 summary notes
 set files [select_sources $root $variant]
 set k 1
 set wizard [expr {$mhz eq "150"}]
 set target [expr {$wizard ? 150.0 : 142.855713}]
 set ps_request [expr {$wizard ? 100 : 150}]
 set ps_expected [expr {$wizard ? 100.0 : 142.855713}]
 set work [file join $out p]
 file copy [file join $root tcl sources.tcl] [file join $review sources.tcl]
 append notes "Vivado [version -short]\nRTL $files\n"
 source [file join $root tcl design.tcl]
 append notes "Project $work/$name.xpr\nBoard $board\nPS PL0 MHz $ps_actual\nCore source $clkpin. Target MHz $target\n"
 if {$stage eq "project"} {return PROJECT_ONLY}
 wait_stage synth_1 synth_design $jobs
 wait_stage impl_1 route_design $jobs
 open_run impl_1
 report_route_status -file [file join $review route.rpt]
 report_timing_summary -delay_type min_max -report_unconstrained -max_paths 50 -nworst 1 -file [file join $review timing.rpt]
 check_timing -verbose -file [file join $review check_timing.rpt]
 report_clocks -file [file join $review clocks.rpt]
 report_utilization -file [file join $review utilization.rpt]
 report_utilization -hierarchical -file [file join $review hierarchy.rpt]
 report_methodology -file [file join $review methodology.rpt]
 report_drc -file [file join $review drc.rpt]
 set drc [llength [get_drc_violations -quiet -filter {SEVERITY == "Error"}]]
 append notes "DRC errors $drc\n"
 if {[catch {report_power -file [file join $review power_estimate.rpt]} why]} {append notes "Power estimate unavailable ($why)\n"}
 set ck [get_clocks -quiet clk_pl_0]
 if {[llength $ck]!=1} {error "Expected one clk_pl_0. Inspect clocks.rpt."}
 set ps_ns [get_property PERIOD $ck]
 append notes "clk_pl_0 period $ps_ns ns\n"
 period_check $ps_actual $ps_ns
 # Prove the operating clock at sequential cells inside the accelerator.
 # Avoid depending on a generated clock name or the MMCM feedback clock.
 set ffs [get_cells -quiet -hierarchical -filter {NAME =~ */bitsieve/inst/core/* && REF_NAME =~ FD*}]
 if {![llength $ffs]} {error "No routed BitSieve flip-flops found. See hierarchy.rpt."}
 set cpins [get_pins -quiet -of_objects $ffs -filter {REF_PIN_NAME == C}]
 if {![llength $cpins]} {error "Missing BitSieve register clock pins."}
 set netclks [lsort -unique [get_clocks -quiet -of_objects $cpins]]
 if {[llength $netclks]!=1} {error "Expected 1 core clock. Got $netclks. Inspect clocks.rpt."}
 set coreclk [lindex $netclks 0]
 set period [get_property PERIOD [get_clocks $coreclk]]
 append notes "Core clock $coreclk period $period ns on [llength $cpins] FD pins\n"
 if {![string is double -strict $period] || $period<=0} {error "Invalid core period $period"}
 append notes "Core MHz from routed period [format %.6f [expr {1000.0/$period}]]\n"
 if {$wizard && $coreclk eq [lindex $ck 0]} {error "Core still uses PL0 directly."}
 if {!$wizard && $coreclk ne [lindex $ck 0]} {error "Direct clock mismatch."}
 foreach mode {-setup -hold} {
  set paths [get_timing_paths $mode -max_paths 1]
  if {![llength $paths]} {error "Missing $mode timing path."}
  set slack($mode) [get_property SLACK [lindex $paths 0]]
  append notes "$mode slack $slack($mode) ns\n"
 }
 period_check $target $period
 set count [route_check [datafile [file join $review route.rpt]]]
 append notes "Fully routed nets $count\n"
 if {$drc} {error "DRC errors. Inspect drc.rpt."}
 foreach mode {-setup -hold} {check_slack $mode $slack($mode)}
 coverage_check [datafile [file join $review check_timing.rpt]]
 timing_check [datafile [file join $review timing.rpt]]
 if {$stage eq "route"} {return ROUTE_ONLY}
 set hwh [file join $work $name.gen sources_1 bd system hw_handoff system.hwh]
 if {![file isfile $hwh] || [file size $hwh]==0} {error "Missing handoff $hwh"}
 file copy $hwh [file join $review $name.hwh]
 set tmp [file join $out pending]
 file mkdir $tmp
 set bit [file join $tmp $name.bit]
 write_bitstream $bit
 if {![file isfile $bit] || [file size $bit]==0} {error "Missing bitstream $bit"}
 file copy $hwh [file join $tmp $name.hwh]
 file rename $tmp [file join $out candidate]
 append notes "Candidate pair in $out/candidate\nReview timing, warnings, methodology and address map before board use.\n"
 return CANDIDATE_EXPORTED
}
proc ::bs37::run {variant {mhz 150} {stage build} {jobs 2}} {
 variable root
 if {$variant ni {r4} || $mhz ni {150 div7} || $stage ni {project route build} || $jobs ni {1 2 3 4 5 6 7 8}} {
  error "Usage: r4 150|div7 project|route|build jobs(1-8)"
 }
 if {[llength [current_project -quiet]]} {error "Use a new Vivado session without an open project."}
 set name [expr {$mhz eq "150" ? "r4m_150" : "r4m_142p856"}]
 set base [file join $root runs $name]
 file mkdir $base
 for {set i 1} {1} {incr i} {
  set out [file join $base [format %02d $i]]
  if {![file exists $out]} {break}
 }
 set review [file join $out review]
 file mkdir $review
 puts "BS37 output $out"
 set summary "BS37 R4M K1 clock plan $name $stage jobs $jobs\nOutput $out\n"
 set failed [catch {execute $variant $mhz $stage $jobs $name $out $review} result opts]
 if {$failed} {
  append summary "FAIL $result\n"
  if {[dict exists $opts -errorinfo]} {save_text [file join $review error.txt] [dict get $opts -errorinfo]}
 } else {append summary "BS37 $result\n"}
 append summary "No board programmed.\n"
 save_text [file join $review summary.txt] $summary
 puts $summary
 if {$failed} {error $result}
 return $out
}
