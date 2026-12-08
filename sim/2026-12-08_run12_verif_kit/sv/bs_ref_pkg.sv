// BitSieve A3.1 behavioural reference in SystemVerilog (Run 8).
// An independent second implementation of the golden model, used to prove that the vector files are readable by
// SystemVerilog testbenches and that the Python golden model is self-consistent. When the RTL exists (from ~12 Dec),
// the testbenches compare the DUT against the same files; these tasks stay as the scoreboard reference.
package bs_ref_pkg;

  function automatic int abs8(input logic [7:0] x);
    logic s; s = x[7];
    return ((x ^ {8{s}}) + s) & 9'h1ff;
  endfunction

  function automatic int lod_bin(input int v);
    int e, m;
    if (v == 0) return 0;
    e = 0; for (int k = 1; k <= 8; k++) if ((v >> k) > 0) e = k;
    m = (e == 0) ? 1 : ((v >> (e - 1)) & 1);
    return 2 * e + m;
  endfunction

  // one lane, one beat (A3 §6.5)
  task automatic lane(input int pt, input int code, input int x, input int sin, output int c, output int aid, output int sout);
    int v;
    case (pt)
      0: begin sout = (code >> 1) & 1; v = (code & 1) ? 4 * x : 0; c = sout ? -v : v; aid = 0; end
      1: begin sout = sin; v = code * x; c = sin ? -v : v; aid = 0; end
      2: begin sout = sin; case (code) 0: v = 0; 1: v = x; 2: v = -2 * x; default: v = -x; endcase c = v * 4; aid = 1; end
      default: begin sout = sin; c = code * x; aid = 1; end
    endcase
  endtask
endpackage
