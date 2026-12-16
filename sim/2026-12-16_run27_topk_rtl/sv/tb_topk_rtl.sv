// tb_topk_rtl.sv -- Run 27: RTL top-K tracker (rtl/bs_topk.sv) against the golden top-K (topk.hex, Run-12 format).
// Drives the reduce output stream in the RTL reduce order (tile tau, address a = {b, m}: y_row = 64b + m, lanes k ->
// rows 1024 tau + y_row + 16k), tile tau not before tau * PERIOD cycles, random valid gaps (GAP %), random result
// back-pressure (ORDY % ready). Rows >= NROWS carry random garbage (must be ignored).
// Checks: every result address o_base .. o_base + K - 1 written exactly once, word i == topk.hex line i (row and key,
// descending order), done raised, nothing written after done. Prints one PASS / FAIL line with the tracker counters.
// plusargs: +CASE=<dir with y.hex topk.hex> +LK=<log2 K> +NROWS=<rows> [+PERIOD=0] [+GAP=0] [+ORDY=100] [+SEED=1]
//           [+OBASE=0] [+TAG=name]     parameter -Ptb_topk_rtl.FAULT=n
`timescale 1ns/1ps
module tb_topk_rtl;
  parameter int FAULT = 0;
  parameter int LK = 9;
  logic clk = 0, rst_n = 0; always #2 clk = ~clk;
  logic start = 0; logic [3:0] log2k; logic [17:0] n_rows; logic [15:0] n_tiles, o_base;
  logic y_valid = 0, y_ready; logic [15:0] y_tau = 0; logic [9:0] y_row = 0; logic [143:0] y_data = 0;
  logic o_valid, o_ready = 1; logic [15:0] o_addr; logic [63:0] o_data; logic busy, done;
  logic [31:0] st_cand, st_ins, st_stall, st_cyc;
  bs_topk #(.LK(LK), .FAULT(FAULT)) dut (.*);

  reg [47:0] ymem [0:262143];
  reg [63:0] exp_t [0:511];
  reg [63:0] got [0:511];
  integer wcnt [0:511];
  string cs, tag; integer lk, nr, period, gap, ordy, seed, ob, K, ntl, errs, nw, late;
  integer cyc, t_last_in, t_first_out, t_fill, t_heap, t_done;

  initial begin
    if (!$value$plusargs("CASE=%s", cs)) $fatal(1, "+CASE");
    if (!$value$plusargs("LK=%d", lk)) $fatal(1, "+LK");
    if (!$value$plusargs("NROWS=%d", nr)) $fatal(1, "+NROWS");
    if (!$value$plusargs("PERIOD=%d", period)) period = 0;
    if (!$value$plusargs("GAP=%d", gap)) gap = 0;
    if (!$value$plusargs("ORDY=%d", ordy)) ordy = 100;
    if (!$value$plusargs("SEED=%d", seed)) seed = 1;
    if (!$value$plusargs("OBASE=%d", ob)) ob = 0;
    if (!$value$plusargs("TAG=%s", tag)) tag = cs;
    $readmemh({cs, "/y.hex"}, ymem, 0, nr - 1);
    K = 1 << lk; $readmemh({cs, "/topk.hex"}, exp_t, 0, K - 1);
    for (int i = 0; i < 512; i++) begin wcnt[i] = 0; got[i] = 0; end
    ntl = (nr + 1023) / 1024; log2k = lk; n_rows = nr; n_tiles = ntl; o_base = ob;
    errs = 0; nw = 0; late = 0; cyc = 0; t_last_in = 0; t_first_out = -1; t_done = -1;
    void'($urandom(seed));
    repeat (3) @(posedge clk); rst_n = 1; @(posedge clk); start <= 1; @(posedge clk); start <= 0;
  end
  always @(posedge clk) cyc <= cyc + 1;
  // phase times (hierarchical, for the report): fill end (heapify starts), heapify end (run phase starts)
  initial begin t_fill = -1; t_heap = -1; end
  always @(posedge clk) begin
    if (t_fill < 0 && dut.ph == 2'd2) t_fill = cyc;
    if (t_heap < 0 && t_fill >= 0 && dut.ph == 2'd3) t_heap = cyc;
  end

  // result side
  always @(posedge clk) if (rst_n) begin
    o_ready <= ($urandom % 100) < ordy;
    if (o_valid && o_ready) begin
      integer i; i = o_addr - ob;
      if (done) late++;
      if (i < 0 || i >= K) begin errs++; if (errs < 6) $display("ERR address %0d outside the result area", o_addr); end
      else begin
        wcnt[i]++; got[i] = o_data; nw++;
        if (t_first_out < 0) t_first_out = cyc;
      end
    end
  end

  // stream side
  task automatic drive();
    integer tau, a, k, r, b, m;
    for (tau = 0; tau < ntl; tau++) begin
      while (cyc < tau * period) @(posedge clk);
      for (a = 0; a < 256; a++) begin
        while (gap > 0 && ($urandom % 100) < gap) @(posedge clk);
        b = a >> 4; m = a & 15;
        y_tau <= tau; y_row <= 64 * b + m;
        for (k = 0; k < 4; k++) begin
          r = 1024 * tau + 64 * b + m + 16 * k;
          if (r < nr) y_data[36*k +: 36] <= ymem[r][35:0];
          else        y_data[36*k +: 36] <= {$urandom, 4'hF};       // padding row: garbage, must be ignored
        end
        y_valid <= 1; @(posedge clk);
        while (!y_ready) @(posedge clk);
        y_valid <= 0;
      end
    end
    t_last_in = cyc;
  endtask

  initial begin
    integer to;
    @(negedge start); @(posedge clk);
    drive();
    to = 0;
    while (!done && to < 2000000) begin @(posedge clk); to++; end
    t_done = cyc;
    repeat (20) @(posedge clk);
    if (!done) begin errs++; $display("ERR tracker never finished"); end
    for (int i = 0; i < K; i++) begin
      if (wcnt[i] != 1) begin errs++; if (errs < 8) $display("ERR result %0d written %0d times", i, wcnt[i]); end
      else if (got[i] != exp_t[i]) begin errs++;
        if (errs < 8) $display("ERR result %0d: row %0d ok %h, expected row %0d ok %h", i, got[i][57:40], got[i][39:0], exp_t[i][57:40], exp_t[i][39:0]); end
    end
    if (late) begin errs++; $display("ERR %0d writes after done", late); end
    $display("%s %s K=%0d rows=%0d tiles=%0d period=%0d gap=%0d ordy=%0d fault=%0d cand=%0d ins=%0d stall=%0d cyc=%0d last_in=%0d first_out=%0d fill_end=%0d heap_end=%0d done=%0d exposed=%0d writes=%0d errs=%0d",
      errs ? "FAIL" : "PASS", tag, K, nr, ntl, period, gap, ordy, FAULT, st_cand, st_ins, st_stall, st_cyc,
      t_last_in, t_first_out, t_fill, t_heap, t_done, t_done - t_last_in, nw, errs);
    $display("tb_topk_rtl: %s %s", tag, errs ? "FAIL" : "PASS");      // CI line (scripts/ci_sv.sh)
    $finish;
  end
endmodule
