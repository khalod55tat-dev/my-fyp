// tb_fe_plan.sv -- Run 19: first RTL blocks (rtl/bs_frontend.sv + rtl/bs_planner.sv) against the golden vectors.
// For every case of a vector set: load x into a scratchpad model, pulse start, and check
//   partial histograms, histogram and scan (after the scan), every tier word on the front-end -> planner stream,
//   every Plan RAM entry (in order) and the entry count. Random back-pressure on the Plan RAM port (+BP=<% stall>).
// Per-case cycle counts go to +CSV=<file>: start -> scan_valid, start -> first entry, start -> front-end done,
// start -> planner done.
// usage: iverilog -g2012 -Ptb_fe_plan.FAULT_FE=0 -Ptb_fe_plan.FAULT_PL=0 -o tb ../../../rtl/bs_frontend.sv ../../../rtl/bs_planner.sv tb_fe_plan.sv
//        vvp -n tb +SET=../vectors/suite [+BP=30] [+SEED=1] [+CSV=cycles.csv] [+FIRST=a +LAST=b]
`timescale 1ns/1ps
module tb_fe_plan;
  parameter int FAULT_FE = 0, FAULT_PL = 0;
  localparam int CW = 13, MAXCASE = 4096, MAXW = 1 << 20, MAXP = 1 << 20;
  logic clk = 0, rst_n = 0; always #2 clk = ~clk;       // 250 MHz

  logic [159:0] cases [0:MAXCASE-1];
  logic [31:0]  xm    [0:MAXW-1];
  logic [7:0]   etw   [0:MAXW-1];
  logic [15:0]  eh    [0:MAXCASE*15-1];
  logic [15:0]  ep    [0:MAXCASE*60-1];
  logic [15:0]  es    [0:MAXCASE*4-1];
  logic [31:0]  epl   [0:MAXP-1];

  // DUT signals
  logic start; logic [1:0] mode; logic [2:0] theta; logic [CW-1:0] d_in, n_hi, n_any;
  logic x_re; logic [9:0] x_addr; logic [31:0] x_rdata;
  logic t_valid, t_ready, t_last; logic [7:0] t_data;
  logic scan_valid; logic [3:0] bh, ba; logic [CW-1:0] rh, ra;
  logic [15*CW-1:0] hist_o; logic [60*CW-1:0] part_o; logic fe_busy, fe_done;
  logic p_valid, p_ready; logic [31:0] p_word; logic pl_busy, pl_done;

  bs_frontend #(.FAULT(FAULT_FE)) u_fe (.clk, .rst_n, .start, .mode, .d_in, .n_hi, .n_any, .x_re, .x_addr, .x_rdata,
    .t_valid, .t_ready, .t_data, .t_last, .scan_valid, .bh, .ba, .rh, .ra, .hist_o, .part_o, .busy(fe_busy), .done(fe_done));
  bs_planner #(.FAULT(FAULT_PL)) u_pl (.clk, .rst_n, .start, .mode, .theta, .t_valid, .t_ready, .t_data, .t_last,
    .p_valid, .p_ready, .p_word, .busy(pl_busy), .done(pl_done));

  int xbase;                                             // scratchpad = x words of the current case
  always_ff @(posedge clk) if (x_re) x_rdata <= xm[xbase + x_addr];

  int bp = 0, seed = 1, err = 0, ncase = 0, ncols = 0, nent_tot = 0, cyc = 0;
  always_ff @(posedge clk) cyc <= cyc + 1;
  always_ff @(posedge clk) p_ready <= ($urandom_range(99) >= bp);

  // monitors
  int tw_idx, tw_base, pe_idx, pe_base, pe_n, c_scan, c_first, c_fe, c_pl, c0;
  always_ff @(posedge clk) if (rst_n) begin
    if (t_valid && t_ready) begin
      if (t_data !== etw[tw_base + tw_idx]) begin err++; if (err < 8) $display("  tier word %0d: %h exp %h", tw_idx, t_data, etw[tw_base + tw_idx]); end
      tw_idx <= tw_idx + 1;
    end
    if (p_valid && p_ready) begin
      if (pe_idx >= pe_n) begin err++; if (err < 8) $display("  extra entry %h", p_word); end
      else if (p_word !== epl[pe_base + pe_idx]) begin err++; if (err < 8) $display("  entry %0d: %h exp %h", pe_idx, p_word, epl[pe_base + pe_idx]); end
      if (pe_idx == 0) c_first <= cyc - c0;
      pe_idx <= pe_idx + 1;
    end
  end

  initial begin
    string set, csv; int fd, nc, c_lo, c_hi;
    if (!$value$plusargs("SET=%s", set)) set = "../vectors/suite";
    void'($value$plusargs("BP=%d", bp)); void'($value$plusargs("SEED=%d", seed)); void'($urandom(seed));
    $readmemh({set, "/cases.hex"}, cases); $readmemh({set, "/x.hex"}, xm); $readmemh({set, "/tiers.hex"}, etw);
    $readmemh({set, "/hist.hex"}, eh); $readmemh({set, "/part.hex"}, ep); $readmemh({set, "/scan.hex"}, es);
    $readmemh({set, "/plan.hex"}, epl);
    fd = 0; if ($value$plusargs("CSV=%s", csv)) begin fd = $fopen(csv, "w"); $fdisplay(fd, "case,mode,theta,d_in,entries,scan,first,fe_done,pl_done"); end
    start = 0; mode = 0; theta = 0; d_in = 0; n_hi = 0; n_any = 0; tw_idx = 0; pe_idx = 0;
    repeat (4) @(posedge clk); rst_n = 1; repeat (2) @(posedge clk);
    c_lo = 0; c_hi = MAXCASE; void'($value$plusargs("FIRST=%d", c_lo)); void'($value$plusargs("LAST=%d", c_hi));   // case range [FIRST, LAST)
    for (int c = c_lo; c < c_hi && c < MAXCASE && !$isunknown(cases[c]); c++) begin
      int e0; logic [159:0] w; w = cases[c]; e0 = err;
      @(negedge clk);
      n_any = w[15:0]; n_hi = w[31:16]; d_in = w[47:32]; theta = w[50:48]; mode = w[53:52];
      xbase = w[95:64]; tw_base = w[95:64]; pe_base = w[127:96]; pe_n = w[159:128];
      tw_idx = 0; pe_idx = 0; c_first = -1; c_scan = -1; c_fe = -1; c_pl = -1;
      start = 1; c0 = cyc + 1; @(negedge clk); start = 0;
      begin
        int t; t = 0;
        while (c_pl < 0 && t < 200000) begin
          @(posedge clk); #0.1; t++;
          if (scan_valid && c_scan < 0) c_scan = cyc - c0;
          if (fe_done) c_fe = cyc - c0;
          if (pl_done) c_pl = cyc - c0;
        end
        repeat (3) @(posedge clk);
        while (p_valid) @(posedge clk);
      end
      // scan and histograms (registers hold until the next start)
      for (int b = 0; b < 15; b++) begin
        if (hist_o[CW*b +: CW] != eh[c*15 + b]) err++;
        for (int k = 0; k < 4; k++) if (part_o[CW*(15*k+b) +: CW] != ep[c*60 + 15*k + b]) err++;
      end
      if (bh != es[c*4] || rh != es[c*4+1] || ba != es[c*4+2] || ra != es[c*4+3]) begin
        err++; if (err < 8) $display("  case %0d scan %0d %0d %0d %0d exp %0d %0d %0d %0d", c, bh, rh, ba, ra, es[c*4], es[c*4+1], es[c*4+2], es[c*4+3]); end
      if (tw_idx != (w[47:32] >> 2)) begin err++; if (err < 8) $display("  case %0d: %0d tier words, exp %0d", c, tw_idx, w[47:32] >> 2); end
      if (pe_idx != pe_n) begin err++; if (err < 8) $display("  case %0d: %0d entries, exp %0d", c, pe_idx, pe_n); end
      if (err != e0 && err - e0 < 3) $display("  case %0d (mode %0d theta %0d d_in %0d) FAILED", c, w[53:52], w[50:48], w[47:32]);
      if (fd) $fdisplay(fd, "%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d", c, w[53:52], w[50:48], w[47:32], pe_n, c_scan, c_first, c_fe, c_pl);
      ncase++; ncols += w[47:32]; nent_tot += pe_n;
    end
    if (fd) $fclose(fd);
    $display("tb_fe_plan: %0d cases, %0d columns, %0d plan entries, BP %0d%%, %0d mismatches -> %s",
             ncase, ncols, nent_tot, bp, err, err ? "FAIL" : "PASS");
    $finish;
  end
endmodule
