// Run 31: testbench for RTL block 11 (rtl/bs_refine.sv, LM-head pass 2) on the 4 HP ports of the Run-12 randomised
// AXI read-slave BFM. The row list is fed like the tracker's sorted output (one row every +RLP cycles, random gaps
// +RLG %), the result words are taken with random ready (+ZR %). The Speck round keys come from bs_gnu_ks (rtl/bs_gumbel.sv).
// Checks: exactly K result words in list order, word k = exp.hex[k] ({row, z} bit-exact), the picked row / score / z =
// tok.hex, reads per port = golden (refine_reads), no RRESP error, BFM protocol checks (ARLEN <= 15, 16-B aligned,
// no 4 KB crossing, <= 16 outstanding). +RERR=<port> +RERRID=<k>: that read returns SLVERR -> err must be set.
// Usage: vvp tb_refine +CASE=<dir> [+RLP=<cycles per row>] [+RLG=<% gap>] [+ZR=<% ready>] [+CSV=<file>] [BFM args]
`timescale 1ns/1ps
module tb_refine;
  parameter int FAULT = 0;
  parameter int OUTP = 16;
  parameter int MAXW = 1 << 24;
  parameter     ROMF = "bs_gumbel_rom.hex";
  localparam int MAXK = 1024;
  logic [127:0] mem [0:MAXW-1];
  `include "axi_rd_bfm.svh"
  logic clk = 0, rst_n = 0;
  always #2 clk = ~clk;
  logic start = 0, gum = 0, busy, done, err_o; logic [10:0] n_rows = 0;
  logic [31:0] q_base = 0, sc_base = 0, sx = 0, invt = 0, cyc_run; logic [13:0] tok = 0;
  logic [63:0] gseed = 0; logic seed_load = 0, rk_ok; logic [22*16-1:0] rk;
  logic x_we = 0; logic [5:0] x_addr = 0; logic [127:0] x_wdata = 0;
  logic rl_valid = 0, rl_ready; logic [17:0] rl_row = 0;
  logic [3:0] d_arvalid, d_arready = 0, d_rvalid = 0, d_rready, d_rlast = 0; logic [127:0] d_araddr; logic [15:0] d_arlen;
  logic [511:0] d_rdata = 0; logic [7:0] d_rresp = 0;
  logic z_valid, z_ready = 1; logic [63:0] z_word; logic [17:0] tok_row; logic [31:0] best_sc, best_z;
  bs_gnu_ks u_ks (.clk, .rst_n, .gseed, .seed_load, .rk, .rk_ok);
  bs_refine #(.FAULT(FAULT), .OUT(OUTP), .ROM_FILE(ROMF)) dut (
    .clk, .rst_n, .start, .n_rows, .q_base, .sc_base, .sx, .invt, .gumbel_en(gum), .tok, .rk,
    .x_we, .x_addr, .x_wdata, .rl_valid, .rl_ready, .rl_row,
    .arvalid(d_arvalid), .arready(d_arready), .araddr(d_araddr), .arlen(d_arlen),
    .rvalid(d_rvalid), .rready(d_rready), .rdata(d_rdata), .rlast(d_rlast), .rresp(d_rresp),
    .z_valid, .z_ready, .z_word, .busy, .done, .err(err_o), .tok_row, .best_sc, .best_z, .cyc_run);

  logic [31:0] cfg [0:8]; logic [127:0] xw [0:63]; logic [17:0] rows [0:MAXK-1]; logic [63:0] ex [0:MAXK-1]; logic [31:0] et [0:2];
  logic rl_hs = 0;
  int K, nz = 0, err = 0, rlp = 1, rlg = 0, zr = 100, nl = 0, wait_c = 0, ndone = 0, rexp [0:3], rgot [0:3];
  longint cyc_first_z = -1, cyc_last_row = -1, cyc_done = -1;
  string cdir, csv; int seed0; integer fcsv;
  initial begin
    int limit, finished, idle;
    bfm_args(); seed0 = seed;
    void'($value$plusargs("RLP=%d", rlp)); void'($value$plusargs("RLG=%d", rlg)); void'($value$plusargs("ZR=%d", zr));
    if (!$value$plusargs("CASE=%s", cdir)) cdir = "../vectors/syn_k64";
    void'($value$plusargs("CSV=%s", csv));
    $readmemh({cdir, "/cfg.hex"}, cfg); $readmemh({cdir, "/x.hex"}, xw); $readmemh({cdir, "/rows.hex"}, rows);
    $readmemh({cdir, "/exp.hex"}, ex); $readmemh({cdir, "/tok.hex"}, et); $readmemh({cdir, "/ddr.hex"}, mem);
    K = cfg[0]; n_rows = K; q_base = cfg[1]; sc_base = cfg[2]; sx = cfg[3]; invt = cfg[4]; gum = cfg[5][0]; tok = cfg[6][13:0];
    gseed = {cfg[8], cfg[7]};
    for (int p = 0; p < 4; p++) begin rexp[p] = (K / 4) + ((p < K % 4) ? 1 : 0) + K; rgot[p] = 0; end
    repeat (3) @(negedge clk); rst_n = 1; @(negedge clk);
    seed_load = 1; @(negedge clk); seed_load = 0;
    for (int w = 0; w < 64; w++) begin x_we = 1; x_addr = w; x_wdata = xw[w]; @(negedge clk); end
    x_we = 0; while (!rk_ok) @(negedge clk);
    start = 1; @(negedge clk); start = 0;
    bfm_reset(); cyc = 0; limit = 200 * K + 20000; finished = 0; idle = 0;
    while (!finished && cyc < limit) begin
      for (int s = 0; s < NP; s++) begin arvalid[s] = d_arvalid[s]; araddr[s] = d_araddr[32*s +: 32]; arlen[s] = d_arlen[4*s +: 4]; end
      bfm_drive();
      for (int s = 0; s < NP; s++) begin d_arready[s] = arready[s]; d_rvalid[s] = rvalid[s]; d_rdata[128*s +: 128] = rdata[s];
        d_rlast[s] = rlast[s]; d_rresp[2*s +: 2] = rresp[s]; end
      // row list: one row per RLP cycles, random gaps
      if (!rl_valid && nl < K) begin
        if (wait_c > 0) wait_c--;
        else if (rnd100() >= rlg) begin rl_valid = 1; rl_row = rows[nl]; end
      end
      z_ready = (zr >= 100) ? 1'b1 : (rnd100() < zr);
      #0.5;
      for (int s = 0; s < NP; s++) begin rready[s] = d_rready[s]; if (d_arvalid[s] && d_arready[s]) rgot[s]++; end
      rl_hs = rl_valid && rl_ready;
      if (z_valid && z_ready) begin
        if (cyc_first_z < 0) cyc_first_z = cyc;
        if (nz >= K) begin err++; $display("extra result word %h", z_word); end
        else if (z_word !== ex[nz]) begin err++; if (err < 8) $display("word %0d = %h exp %h (row %0d exp %0d)", nz, z_word, ex[nz], z_word[49:32], ex[nz][49:32]); end
        nz++;
      end
      if (done) begin ndone++; cyc_done = cyc; end
      @(posedge clk);
      bfm_update();
      if (rl_hs) begin rl_valid = 0; nl++; wait_c = rlp - 1; if (nl == K) cyc_last_row = cyc; end
      cyc++;
      @(negedge clk);
      if (cyc_done >= 0) begin idle++; if (idle == 4) finished = 1; end
    end
    if (!finished) begin err++; $display("TIMEOUT at cycle %0d (rows in %0d, words %0d)", cyc, nl, nz); end
    if (ndone != 1) begin err++; $display("done pulses %0d", ndone); end
    if (nz != K) begin err++; $display("result words %0d exp %0d", nz, K); end
    if (tok_row !== et[0][17:0] || best_sc !== et[1] || best_z !== et[2]) begin err++;
      $display("pick row %0d sc %h z %h exp row %0d sc %h z %h", tok_row, best_sc, best_z, et[0], et[1], et[2]); end
    for (int p = 0; p < 4; p++) if (rgot[p] != rexp[p]) begin err++; $display("port %0d reads %0d exp %0d", p, rgot[p], rexp[p]); end
    if (rerr_port >= 0) begin
      if (!err_o) begin err++; $display("RRESP error not flagged"); end
      $display("tb_refine RERR %s port %0d read %0d: err %0d, done %0d -> %s", cdir, rerr_port, rerr_id, err_o, ndone, (err_o && ndone == 1 && err == 0) ? "PASS" : "FAIL");
      $finish;
    end
    if (err_o) begin err++; $display("err flag set"); end
    err += bfm_err;
    $display("tb_refine %s FAULT %0d seed %0d PAR %0d PRV %0d LAT %0d-%0d RLP %0d RLG %0d ZR %0d K %0d gumbel %0d: done %0d cycles (cyc_run %0d), first word %0d, last row in %0d, reads %0d/%0d/%0d/%0d, pick %0d, %0d mismatches -> %s",
             cdir, FAULT, seed0, p_ar, p_rv, lmin, lmax, rlp, rlg, zr, K, gum, cyc_done, cyc_run, cyc_first_z, cyc_last_row, rgot[0], rgot[1], rgot[2], rgot[3], tok_row, err, err ? "FAIL" : "PASS");
    if (csv != "") begin
      fcsv = $fopen(csv, "a");
      $fwrite(fcsv, "%s,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%s\n", cdir, FAULT, seed0, p_ar, p_rv, lmin, lmax, rlp, rlg, zr, K, gum,
              cyc_done, cyc_run, cyc_first_z, cyc_last_row, tok_row, err, err ? "FAIL" : "PASS");
      $fclose(fcsv);
    end
    $finish;
  end
endmodule
