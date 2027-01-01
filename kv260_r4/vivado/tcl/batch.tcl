if {[catch {
 set basepath [file dirname [file dirname [file normalize [info script]]]]
 source [file join $basepath tcl run.tcl]
 if {[llength $argv]!=2} {error "Use a supplied launcher."}
 lassign $argv plan token
 if {![regexp {^build_[0-9]+_[0-9]+$} $token]} {error "Invalid run token"}
 set receipt [file join $basepath logs $token.ok]
 if {[file exists $receipt]} {error "Existing receipt. Start the launcher again."}
 set folder [::bs37::run r4 $plan build 2]
 set report [file join $folder review summary.txt]
 if {[string first "BS37 CANDIDATE_EXPORTED" [::bs37::datafile $report]]<0} {
  error "Missing export confirmation"
 }
 set pairs [glob -nocomplain -directory [file join $folder candidate] *.bit]
 if {[llength $pairs]!=1 || ![file isfile [file rootname [lindex $pairs 0]].hwh]} {error "No candidate pair."}
 ::bs37::save_text $receipt "EXPORT_OK\nReview: [file join $folder review]"
} reason]} {
 puts stderr "BS37 FAILED $reason"
 exit 1
}
exit 0
