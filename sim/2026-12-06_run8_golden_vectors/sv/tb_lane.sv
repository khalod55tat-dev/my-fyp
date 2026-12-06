// Exhaustive lane check: 8192 rows of vectors/lane_exh/lane_table.hex
`timescale 1ns/1ps
module tb_lane;
  import bs_ref_pkg::*;
  logic [31:0] tab [0:8191];
  int err = 0, n = 0;
  initial begin
    string dir; if (!$value$plusargs("VEC=%s", dir)) dir = "../vectors";
    $readmemh({dir, "/lane_exh/lane_table.hex"}, tab);
    for (int i = 0; i < 8192; i++) begin
      int pt, code, sin, x, c, aid, so, ec;
      pt = tab[i][31:30]; code = tab[i][29:28]; sin = tab[i][27]; x = $signed(tab[i][26:19]);
      lane(pt, code, x, sin, c, aid, so);
      ec = $signed(tab[i][11:0]);
      if (c != ec || aid != tab[i][18] || so != tab[i][17]) begin
        err++; if (err < 5) $display("MISMATCH row %0d pt %0d code %0d x %0d: got %0d/%0d/%0d exp %0d/%0d/%0d", i, pt, code, x, c, aid, so, ec, tab[i][18], tab[i][17]);
      end
      n++;
    end
    $display("tb_lane: %0d rows, %0d mismatches -> %s", n, err, err ? "FAIL" : "PASS");
    $finish;
  end
endmodule
