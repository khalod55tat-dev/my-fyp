# Plain tclsh: argument handling and syntax of build_r3.tcl. No Vivado command runs. (Method from R3P's tests/tcl_route.tcl.)
set f [open [file join [file dirname [info script]] build_r3.tcl]]; set s [read $f]; close $f
if {![info complete $s]} {error "syntax"}
foreach {spec ok} {{route 1 100 2} 1 {route 1 250 2} 1 {bit 4 150 1} 1 {synth 2 200 1} 1 {project 1 300 1} 1 {route 1 301 2} 0 {go 1 100 2} 0 {route 3 100 1} 0 {bit 1 abc 1} 0} {
 set i [interp create -safe]; interp eval $i [list set argv $spec]; interp eval $i {proc file args {return mocked}}
 catch {interp eval $i $s} why; interp delete $i
 if {$ok != [string match *get_board_parts* $why]} {error "$spec: $why"}
}
puts "build_r3.tcl: syntax and arguments ok"
