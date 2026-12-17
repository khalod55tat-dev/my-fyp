// tb_gumbel_rtl.sv -- Run 28: LM-head pass-1 tail in RTL: reduce stream -> bs_gumbel (block 10) -> bs_topk (block 9).
// Drives the reduce output stream in the RTL reduce order (tile tau, a = {b, m}: y_row = 64b + m, lane k -> row
// 1024 tau + y_row + 16k), tile tau not before tau * PERIOD cycles, random valid gaps (GAP %), random result
// back-pressure on the tracker output (ORDY % ready). Rows >= NROWS carry garbage (the tracker must ignore them).
// Checks: (1) every key leaving bs_gumbel for a row < NROWS equals keys.hex (golden gumbel_unit_seg, or y when
// gumbel_en = 0) and every such row appears exactly once; (2) the tracker result equals topk.hex (set and order);
// (3) done, nothing written after done.
// plusargs: +CASE=<dir: y.hex keys.hex topk.hex cfg.hex> +LK +NROWS [+PERIOD=0] [+GAP=0] [+ORDY=100] [+SEED=1] [+TAG]
// cfg.hex: line 0 = GSEED, line 1 = {[40] gumbel_en, [36:23] TOK, [22:5] GSCALE, [4:0] GSH}
// parameters: -Ptb_gumbel_rtl.FAULT=n (bs_gumbel faults 1-7), -Ptb_gumbel_rtl.ROMF="<rom.hex>"
`timescale 1ns/1ps
module tb_gumbel_rtl;
  parameter int FAULT = 0;
  parameter int LK = 9;
  parameter ROMF = "bs_gumbel_rom.hex";
  logic clk = 0, rst_n = 0; always #2 clk = ~clk;
  // CSRs
  logic [63:0] gseed = 0; logic seed_load = 0, rk_ok, gumbel_en = 0; logic [13:0] tok = 0; logic [17:0] gscale = 0; logic [4:0] gsh = 0;
  // reduce stream -> noise unit
  logic y_valid = 0, y_ready; logic [15:0] y_tau = 0; logic [9:0] y_row = 0; logic [143:0] y_data = 0;
  // noise unit -> tracker
  logic k_valid, k_ready; logic [15:0] k_tau; logic [9:0] k_row; logic [143:0] k_data;
  // tracker
  logic start = 0; logic [3:0] log2k; logic [17:0] n_rows; logic [15:0] n_tiles, o_base;
  logic o_valid, o_ready = 1; logic [15:0] o_addr; logic [63:0] o_data; logic busy, done;
  logic [31:0] st_cand, st_ins, st_stall, st_cyc;

  bs_gumbel #(.FAULT(FAULT), .ROM_FILE(ROMF)) u_gn (.clk, .rst_n, .gseed, .seed_load, .rk_ok, .gumbel_en, .tok, .gscale, .gsh,
    .y_valid, .y_ready, .y_tau, .y_row, .y_data, .k_valid, .k_ready, .k_tau, .k_row, .k_data);
  bs_topk #(.LK(LK)) u_tk (.clk, .rst_n, .start, .log2k, .n_rows, .n_tiles, .o_base, .y_valid(k_valid), .y_ready(k_ready),
    .y_tau(k_tau), .y_row(k_row), .y_data(k_data), .o_valid, .o_ready, .o_addr, .o_data, .busy, .done, .st_cand, .st_ins,
    .st_stall, .st_cyc);

  reg [47:0] ymem [0:262143]; reg [47:0] kmem [0:262143]; reg [7:0] seen [0:262143];
  reg [63:0] cfg [0:1]; reg [63:0] exp_t [0:511]; reg [63:0] got [0:511]; integer wcnt [0:511];
  string cs, tag; integer lk, nr, period, gap, ordy, seed, K, ntl, errs, kerr, nw, late, nkeys, nsat;
  integer cyc, t_first_in, t_first_key, t_last_in, t_last_key, t_done, ystall;

  initial begin
    if (!$value$plusargs("CASE=%s", cs)) $fatal(1, "+CASE");
    if (!$value$plusargs("LK=%d", lk)) $fatal(1, "+LK");
    if (!$value$plusargs("NROWS=%d", nr)) $fatal(1, "+NROWS");
    if (!$value$plusargs("PERIOD=%d", period)) period = 0;
    if (!$value$plusargs("GAP=%d", gap)) gap = 0;
    if (!$value$plusargs("ORDY=%d", ordy)) ordy = 100;
    if (!$value$plusargs("SEED=%d", seed)) seed = 1;
    if (!$value$plusargs("TAG=%s", tag)) tag = cs;
    $readmemh({cs, "/y.hex"}, ymem, 0, nr - 1); $readmemh({cs, "/keys.hex"}, kmem, 0, nr - 1);
    $readmemh({cs, "/cfg.hex"}, cfg);
    K = 1 << lk; $readmemh({cs, "/topk.hex"}, exp_t, 0, K - 1);
    for (int i = 0; i < 512; i++) begin wcnt[i] = 0; got[i] = 0; end
    for (int i = 0; i < nr; i++) seen[i] = 0;
    ntl = (nr + 1023) / 1024; log2k = lk; n_rows = nr; n_tiles = ntl; o_base = 0;
    errs = 0; kerr = 0; nw = 0; late = 0; nkeys = 0; nsat = 0; cyc = 0; ystall = 0;
    t_first_in = -1; t_first_key = -1; t_last_in = 0; t_last_key = 0; t_done = -1;
    gumbel_en = cfg[1][40]; tok = cfg[1][36:23]; gscale = cfg[1][22:5]; gsh = cfg[1][4:0];
    void'($urandom(seed));
    repeat (3) @(posedge clk); rst_n = 1;
    @(posedge clk); gseed <= cfg[0]; seed_load <= 1; @(posedge clk); seed_load <= 0;
    @(posedge clk); while (!rk_ok) @(posedge clk);
    start <= 1; @(posedge clk); start <= 0;
  end
  always @(posedge clk) cyc <= cyc + 1;

  // key monitor (between the noise unit and the tracker)
  always @(posedge clk) if (rst_n && k_valid && k_ready) begin
    integer r;
    if (t_first_key < 0) t_first_key = cyc;
    t_last_key = cyc;
    for (int k = 0; k < 4; k++) begin
      r = 1024 * k_tau + k_row + 16 * k;
      if (r < nr) begin
        nkeys++; seen[r] = seen[r] + 1;
        if (k_data[36*k +: 36] == 36'h7_ffff_ffff || k_data[36*k +: 36] == 36'h8_0000_0000) nsat++;
        if (k_data[36*k +: 36] != kmem[r][35:0]) begin kerr++; if (kerr < 5) $display("ERR key row %0d: got %h exp %h", r, k_data[36*k +: 36], kmem[r][35:0]); end
      end
    end
  end
  always @(posedge clk) if (rst_n && y_valid && !y_ready) ystall++;

  // result side
  always @(posedge clk) if (rst_n) begin
    o_ready <= ($urandom % 100) < ordy;
    if (o_valid && o_ready) begin
      integer i; i = o_addr - o_base;
      if (done) late++;
      if (i < 0 || i >= K) begin errs++; if (errs < 6) $display("ERR address %0d outside the result area", o_addr); end
      else begin wcnt[i]++; got[i] = o_data; nw++; end
    end
  end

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
          else        y_data[36*k +: 36] <= {$urandom, 4'hF};
        end
        y_valid <= 1; @(posedge clk);
        if (t_first_in < 0) t_first_in = cyc;
        while (!y_ready) @(posedge clk);
        y_valid <= 0;
      end
    end
    t_last_in = cyc;
  endtask

  initial begin
    integer to, miss;
    @(negedge start); @(posedge clk);
    drive();
    to = 0;
    while (!done && to < 50000)  begin @(posedge clk); to++; end
    t_done = cyc;
    repeat (20) @(posedge clk);
    if (!done) begin errs++; $display("ERR tracker never finished"); end
    miss = 0; for (int i = 0; i < nr; i++) if (seen[i] != 1) miss++;
    if (miss) begin errs++; $display("ERR %0d rows not seen exactly once at the tracker input", miss); end
    if (kerr) errs++;
    for (int i = 0; i < K; i++) begin
      if (wcnt[i] != 1) begin errs++; if (errs < 8) $display("ERR result %0d written %0d times", i, wcnt[i]); end
      else if (got[i] != exp_t[i]) begin errs++;
        if (errs < 8) $display("ERR result %0d: row %0d ok %h, expected row %0d ok %h", i, got[i][57:40], got[i][39:0], exp_t[i][57:40], exp_t[i][39:0]); end
    end
    if (late) begin errs++; $display("ERR %0d writes after done", late); end
    $display("%s %s K=%0d rows=%0d tiles=%0d gen=%0d tok=%0d gs=%0d gsh=%0d period=%0d gap=%0d ordy=%0d fault=%0d keys=%0d keyerr=%0d sat=%0d lat=%0d cand=%0d ins=%0d tstall=%0d ystall=%0d cyc=%0d last_in=%0d last_key=%0d done=%0d exposed=%0d errs=%0d",
      errs ? "FAIL" : "PASS", tag, K, nr, ntl, gumbel_en, tok, gscale, gsh, period, gap, ordy, FAULT, nkeys, kerr, nsat,
      t_first_key - t_first_in, st_cand, st_ins, st_stall, ystall, st_cyc, t_last_in, t_last_key, t_done, t_done - t_last_in, errs);
    $display("tb_gumbel_rtl: %s %s", tag, errs ? "FAIL" : "PASS");
    $finish;
  end
endmodule
