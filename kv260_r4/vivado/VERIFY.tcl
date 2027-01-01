source [file join [file dirname [file normalize [info script]]] tcl run.tcl]
foreach variant {r4} {
 puts "BS37 $variant verified [llength [::bs37::select_sources $::bs37::root $variant]] source files."
}
if {![llength [info commands zlib]]} {puts "No zlib available in this Tcl. File sizes only."}
