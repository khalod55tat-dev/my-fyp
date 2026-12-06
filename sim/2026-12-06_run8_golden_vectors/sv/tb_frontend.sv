// Front-end suite: abs8 -> log-bin -> 4 partial histograms -> top-down scan -> tier map, all cases of vectors/fe_suite
`timescale 1ns/1ps
module tb_frontend;
  import bs_ref_pkg::*;
  localparam int MAXC = 64, MAXX = 65536;
  logic [63:0] cases [0:MAXC-1];
  logic [7:0]  xs    [0:MAXX-1];
  logic [3:0]  ebin  [0:MAXX-1];
  logic [3:0]  etier [0:MAXX-1];
  logic [15:0] ehist [0:MAXC*15-1];
  logic [15:0] epart [0:MAXC*60-1];
  logic [15:0] escan [0:MAXC*4-1];
  int H [15];
  int err = 0, ncase = 0, ncol = 0;
  task automatic scan(input int N, output int bfull, output int r);
    int cum, stop; cum = 0; bfull = 15; stop = 0;
    for (int b = 14; b >= 0; b--) begin
      if (!stop) begin
        if (cum + H[b] <= N) begin cum += H[b]; bfull = b; end else stop = 1;
      end
    end
    r = N - cum;
  endtask
  initial begin
    string dir; if (!$value$plusargs("VEC=%s", dir)) dir = "../vectors";
    $readmemh({dir, "/fe_suite/fe_cases.hex"}, cases);
    $readmemh({dir, "/fe_suite/fe_x.hex"}, xs);
    $readmemh({dir, "/fe_suite/fe_bins.hex"}, ebin);
    $readmemh({dir, "/fe_suite/fe_tiers.hex"}, etier);
    $readmemh({dir, "/fe_suite/fe_hist.hex"}, ehist);
    $readmemh({dir, "/fe_suite/fe_part.hex"}, epart);
    $readmemh({dir, "/fe_suite/fe_scan.hex"}, escan);
    for (int c = 0; c < MAXC && !$isunknown(cases[c]); c++) begin
      int off, d, Nh, Na, part [4][15], bh, rh, ba, ra, ah, aa;
      off = cases[c][63:48]; d = cases[c][47:32]; Nh = cases[c][31:16]; Na = cases[c][15:0];
      for (int k = 0; k < 4; k++) for (int b = 0; b < 15; b++) part[k][b] = 0;
      for (int j = 0; j < d; j++) begin                       // pass 1, 4 columns per cycle
        int bn; bn = lod_bin(abs8(xs[off + j]));
        if (bn != ebin[off + j]) begin err++; if (err < 5) $display("case %0d col %0d bin %0d exp %0d", c, j, bn, ebin[off + j]); end
        part[j % 4][bn]++;
      end
      for (int b = 0; b < 15; b++) begin
        H[b] = part[0][b] + part[1][b] + part[2][b] + part[3][b];
        if (H[b] != ehist[c * 15 + b]) err++;
        for (int k = 0; k < 4; k++) if (part[k][b] != epart[c * 60 + k * 15 + b]) err++;
      end
      scan(Nh, bh, rh); scan(Na, ba, ra);
      if (bh != escan[c*4] || rh != escan[c*4+1] || ba != escan[c*4+2] || ra != escan[c*4+3]) begin
        err++; $display("case %0d scan %0d %0d %0d %0d", c, bh, rh, ba, ra); end
      ah = rh; aa = ra;
      for (int j = 0; j < d; j++) begin                       // pass 2, admit down-counters
        int bn, hi, an, tr; bn = lod_bin(abs8(xs[off + j]));
        hi = (bn >= bh); if (!hi && bn == bh - 1 && ah > 0) begin hi = 1; ah--; end
        an = (bn >= ba); if (!an && bn == ba - 1 && aa > 0) begin an = 1; aa--; end
        tr = hi ? 2 : (an ? 1 : 0);
        if (tr != etier[off + j]) begin err++; if (err < 5) $display("case %0d col %0d tier %0d exp %0d", c, j, tr, etier[off + j]); end
      end
      ncase++; ncol += d;
    end
    $display("tb_frontend: %0d cases, %0d columns, %0d mismatches -> %s", ncase, ncol, err, err ? "FAIL" : "PASS");
    $finish;
  end
endmodule
