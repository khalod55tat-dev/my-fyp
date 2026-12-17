// tb_gnu_lane.sv -- Run 28: one RTL noise lane (rtl/bs_gumbel.sv: bs_gnu_ks + bs_gnu_lane, CARRY = 1, DBG = 1) against
// the Run-14 golden vectors. Every field is checked per row: v (Speck ciphertext), ROM index, g, n and the sat36 key.
//   +SPECK=<speck.hex>  : 1 024 Speck32/64 vectors (line 0 = Beaulieu et al. 2013 test vector), a new key per vector
//                         through the RTL key schedule, ciphertext compared
//   +CASE=<dir>         : params.hex (GSEED), rows.hex (TOK, row, GSCALE, GSH, y_int), exp.hex (v, idx, g, n, key)
//   +STALL=<%>          : random pipeline-enable low (back-pressure), +GAP=<%> random input bubbles, +SEED=<n>
// parameter -Ptb_gnu_lane.FAULT=n (rtl FAULT codes 1-5), -Ptb_gnu_lane.ROMF="<path>"
`timescale 1ns/1ps
module tb_gnu_lane;
  parameter int FAULT = 0;
  parameter ROMF = "bs_gumbel_rom.hex";
  localparam int LAT = 30, MAXN = 16384;
  logic clk = 0, rst_n = 0; always #2 clk = ~clk;
  logic [63:0] gseed = 0; logic seed_load = 0; logic [22*16-1:0] rk; logic rk_ok;
  logic en = 0; logic [31:0] blk = 0; logic [35:0] y_in = 0; logic [17:0] gs_in = 0; logic [4:0] gsh_in = 0;
  logic [35:0] key; logic [31:0] d_v; logic [10:0] d_idx; logic [16:0] d_g; logic [39:0] d_n;
  bs_gnu_ks #(.FAULT(FAULT)) u_ks (.*);
  bs_gnu_lane #(.FAULT(FAULT), .CARRY(1), .DBG(1), .ROM_FILE(ROMF)) u_l (.clk, .en, .rk, .blk, .y_in, .gs_in, .gsh_in,
    .gon(1'b1), .key, .d_v, .d_idx, .d_g, .d_n);

  logic [127:0] sp [0:1023]; logic [99:0] rw [0:MAXN-1]; logic [143:0] ex [0:MAXN-1]; logic [63:0] prm [0:0];
  int vp [0:LAT-1];                     // index of the row in each stage (-1 = bubble)
  string cs, spf; int stall = 0, gap = 0, seed = 1, n = 0, errs = 0, nchk = 0, nsat = 0, nsp = 0, esp = 0, cyc = 0, ncyc = 0;

  task automatic load_seed(input logic [63:0] s);
    @(posedge clk); gseed <= s; seed_load <= 1; @(posedge clk); seed_load <= 0;
    @(posedge clk); while (!rk_ok) @(posedge clk);
  endtask

  initial begin
    void'($value$plusargs("STALL=%d", stall)); void'($value$plusargs("GAP=%d", gap)); void'($value$plusargs("SEED=%d", seed));
    void'($urandom(seed));
    for (int j = 0; j < LAT; j++) vp[j] = -1;
    repeat (3) @(posedge clk); rst_n = 1;
    if ($value$plusargs("SPECK=%s", spf)) begin
      for (int i = 0; i < 1024; i++) sp[i] = 'x;
      $readmemh(spf, sp);
      for (int i = 0; i < 1024 && sp[i] !== 128'bx; i++) begin
        load_seed(sp[i][127:64]); nsp++;
        @(posedge clk); en <= 1; blk <= sp[i][63:32];
        repeat (LAT) @(posedge clk);                    // block enters s0 at the first edge, v reaches the key stage at edge LAT
        #1; if (d_v !== sp[i][31:0]) begin esp++; if (esp < 4) $display("speck %0d: got %h exp %h", i, d_v, sp[i][31:0]); end
        en <= 0;
      end
      $display("tb_gnu_lane speck FAULT %0d: %0d vectors (first = Beaulieu et al. 2013 test vector), %0d mismatches -> %s",
        FAULT, nsp, esp, esp ? "FAIL" : "PASS");
      $display("tb_gnu_lane: speck %s", esp ? "FAIL" : "PASS");
    end
    if ($value$plusargs("CASE=%s", cs)) begin
      int next; next = 0;
      for (int i = 0; i < MAXN; i++) rw[i] = 'x;
      $readmemh({cs, "/params.hex"}, prm); $readmemh({cs, "/rows.hex"}, rw); $readmemh({cs, "/exp.hex"}, ex);
      while (n < MAXN && rw[n] !== 100'bx) n++;
      load_seed(prm[0]);
      while (nchk < n && ncyc < 40 * n + 1000) begin
        logic e; int nx;
        e = (($urandom % 100) >= stall);
        // output side: the key stage is consumed on an enabled edge
        if (e && vp[LAT-1] >= 0) begin
          int i; i = vp[LAT-1]; nchk++;
          if (key == 36'h7_ffff_ffff || key == 36'h8_0000_0000) nsat++;
          if (d_v != ex[i][143:112] || d_idx != ex[i][106:96] || d_g != ex[i][92:76] || d_n != ex[i][75:36] || key != ex[i][35:0]) begin
            errs++; if (errs < 4) $display("row %0d: v %h idx %h g %h n %h key %h | exp %h", i, d_v, d_idx, d_g, d_n, key, ex[i]);
          end
        end
        nx = -1;
        if (e && next < n && (($urandom % 100) >= gap)) nx = next;
        en <= e;
        if (nx >= 0) begin blk <= {rw[nx][97:84], rw[nx][81:64]}; gs_in <= rw[nx][61:44]; gsh_in <= rw[nx][40:36]; y_in <= rw[nx][35:0]; next++; end
        else begin blk <= $urandom; y_in <= {$urandom, 4'h5}; end   // bubble: garbage, never checked
        @(posedge clk); ncyc++;
        if (e) begin for (int j = LAT - 1; j > 0; j--) vp[j] = vp[j-1]; vp[0] = nx; end
        #1;
      end
      $display("tb_gnu_lane %s FAULT %0d stall %0d gap %0d: %0d rows, %0d checked, %0d saturated, %0d cycles, %0d mismatches -> %s",
        cs, FAULT, stall, gap, n, nchk, nsat, ncyc, errs, (errs || nchk != n) ? "FAIL" : "PASS");
      $display("tb_gnu_lane: %s %s", cs, (errs || nchk != n) ? "FAIL" : "PASS");
    end
    $finish;
  end
endmodule
