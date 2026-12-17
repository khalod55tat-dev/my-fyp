// Run 29: testbench for the LM-head pass 1 through rtl/bs_core.sv: descriptor (topk_en / log2K / gumbel_en / n_pad)
// -> front-end -> planner -> engine (4 slices on the Run-12 randomised AXI BFM) -> reduce -> bs_gumbel -> bs_topk ->
// K result words in the scratchpad. Only the scratchpad and the 4 HP ports are modelled; everything else is RTL.
// Gumbel cases: the testbench writes GSEED (g_seed_load pulse), TOK, GSCALE, GSH, then issues bs.cfg / bs.run at once
// (the controller must wait in START until rk_ok; +PREWAIT waits for rk_ok in the testbench instead).
// Checks: every tier word = tiers.hex, every Plan RAM write = plan.hex, no y row written to port B, exactly K result
// words, word y_dst + i = topk.hex[i] (set and order), each address once, nothing else written; counters BEATS_TOTAL =
// golden beats, BEATS_PLANNED = BEATS_TOTAL, AXI_TXN = golden reads, JOBS = 1, one irq; BFM protocol checks.
// Usage: vvp tb_head +CASE=<dir> [+DDR=<ddr.hex>] [+SBR=<% port-B ready>] [+PREWAIT] [+CSV=<file>] [BFM: +SEED= +PAR= +PRV= +LMIN= +LMAX=]
// +BAD=n: the descriptor is made invalid and must be rejected (err, irq, no read, no write, JOBS 0): 1 gumbel_en without
//   a GSEED write, 2 log2K = 0, 3 log2K = 10 > LK, 4 K > n_rows (n_tiles 1, n_pad 600, K 512), 5 n_pad = 1024,
//   6 blk_en, 7 topk_en with mode STREAM, 8 gumbel_en without topk_en, 9 n_tiles = 257 (row ids > 18 b)
// Faults: -Ptb_head.FAULT_CTL=4..8 (bs_core / bs_ctrl Run-29 faults); big images: -Ptb_head.MAXW=8388608
`timescale 1ns/1ps
module tb_head;
  parameter int FAULT_CTL = 0;
  parameter int MAXW = 1 << 20;
  parameter     ROMF = "bs_gumbel_rom.hex";
  localparam int MAXD = 4096, MAXE = 8192, MAXK = 512;
  logic [127:0] mem [0:MAXW-1];
  `include "axi_rd_bfm.svh"
  logic clk = 0, rst_n = 0;
  always #2 clk = ~clk;
  logic cmd_cfg = 0, cmd_run = 0, busy, irq, job_done, err_o; logic [15:0] cmd_addr = 0; logic [3:0] stat_sel = 0; logic [63:0] stat_data;
  logic sa_re, sb_we, sk_we, sb_ready = 1; logic [15:0] sa_addr, sb_addr, sk_addr; logic [31:0] sa_rdata = 0; logic [143:0] sb_wdata;
  logic [63:0] sk_wdata;
  logic [63:0] g_seed = 0; logic g_seed_load = 0, g_rk_ok; logic [13:0] g_tok = 0; logic [17:0] g_scale = 0; logic [4:0] g_sh = 0;
  logic [3:0] d_arvalid, d_arready = 0, d_rvalid = 0, d_rready, d_rlast = 0;
  logic [159:0] d_araddr; logic [31:0] d_arlen; logic [511:0] d_rdata = 0;
  logic v_valid, v_ready = 1; logic [511:0] v_data;
  bs_core #(.ROM_FILE(ROMF), .FAULT_CTL(FAULT_CTL)) dut (
    .clk, .rst_n, .cmd_cfg, .cmd_addr, .cmd_run, .busy, .irq, .job_done, .stat_sel, .stat_data,
    .sa_re, .sa_addr, .sa_rdata, .sb_we, .sb_addr, .sb_wdata, .sb_ready, .rresp(8'd0),
    .sk_we, .sk_addr, .sk_wdata, .g_seed, .g_seed_load, .g_rk_ok, .g_tok, .g_scale, .g_sh,
    .arvalid(d_arvalid), .arready(d_arready), .araddr(d_araddr), .arlen(d_arlen),
    .rvalid(d_rvalid), .rready(d_rready), .rdata(d_rdata), .rlast(d_rlast), .v_valid, .v_ready, .v_data, .err(err_o));

  localparam logic [15:0] XSRC = 16'h1000, YDST = 16'h2000;
  logic [31:0] spa [0:65535]; int kwr [0:MAXK-1];
  logic [31:0] desc [0:7]; logic [7:0] xm [0:MAXD-1]; logic [3:0] etier [0:MAXD-1]; logic [31:0] eplan [0:MAXE-1];
  logic [63:0] etk [0:MAXK-1]; logic [31:0] cnt [0:2]; logic [31:0] csr [0:4];
  logic re_q = 0; logic [15:0] addr_q = 0; int idle_n = 0;
  int bad = 0, n_plan = 0, err = 0, nirq = 0, njd = 0, tw = 0, pw = 0, nk = 0, nsk = 0, sbr = 100, K, gum, d_in, n_tiles, prewait;
  longint cyc_done = -1, first_pw = -1, first_tier = -1, last_y = -1, last_k = -1, first_k = -1, cyc_rk = -1, cyc_start = -1;
  string cdir, ddr, csv; int seed0; integer fcsv;
  longint ctr [0:15];

  initial begin
    int limit, finished;
    bfm_args(); seed0 = seed;
    void'($value$plusargs("SBR=%d", sbr)); prewait = $test$plusargs("PREWAIT");
    for (int i = 0; i < 65536; i++) spa[i] = 0;
    for (int i = 0; i < MAXK; i++) kwr[i] = 0;
    if (!$value$plusargs("CASE=%s", cdir)) cdir = "../vectors/syn_s2_k64";
    if (!$value$plusargs("DDR=%s", ddr)) ddr = {cdir, "/ddr.hex"};
    $readmemh({cdir, "/desc.hex"}, desc); $readmemh({cdir, "/x.hex"}, xm); $readmemh(ddr, mem);
    $readmemh({cdir, "/tiers.hex"}, etier); $readmemh({cdir, "/plan.hex"}, eplan); $readmemh({cdir, "/topk.hex"}, etk);
    $readmemh({cdir, "/cnt.hex"}, cnt); $readmemh({cdir, "/csr.hex"}, csr);
    begin int stop; stop = 0; for (int e = 0; e < MAXE; e++) if (!stop) begin n_plan++; if (eplan[e][6]) stop = 1; end end
    d_in = desc[0 + 1][15:0]; n_tiles = desc[1][31:16]; K = 1 << desc[0][29:26]; gum = desc[0][30];
    for (int k = 0; k < 8; k++) spa[k] = desc[k];
    spa[5] = {YDST, XSRC}; spa[0][24] = 1'b1;              // irq_en
    void'($value$plusargs("BAD=%d", bad));
    case (bad)
      1: begin spa[0][30] = 1'b1; spa[0][25] = 1'b1; end
      2: spa[0][29:26] = 4'd0;
      3: spa[0][29:26] = 4'd10;
      4: begin spa[1][31:16] = 16'd1; spa[6][31:16] = 16'd600; spa[0][29:26] = 4'd9; end
      5: spa[6][31:16] = 16'd1024;
      6: spa[0][31] = 1'b1;
      7: begin spa[0][1:0] = 2'd2; spa[1] = 32'd16; spa[2] = 32'd0; end
      8: begin spa[0][30] = 1'b1; spa[0][25] = 1'b0; end
      9: spa[1][31:16] = 16'd257;
      default: ;
    endcase
    for (int i = 0; i < d_in / 4; i++) spa[XSRC + i] = {xm[4*i+3], xm[4*i+2], xm[4*i+1], xm[4*i]};
    void'($value$plusargs("CSV=%s", csv));
    repeat (3) @(negedge clk); rst_n = 1;
    @(negedge clk);
    if (gum && bad != 1) begin
      g_seed = {csr[1], csr[0]}; g_tok = csr[2][13:0]; g_scale = csr[3][17:0]; g_sh = csr[4][4:0];
      g_seed_load = 1; @(negedge clk); g_seed_load = 0;
      if (prewait) while (!g_rk_ok) @(negedge clk);
    end
    cmd_cfg = 1; cmd_addr = 0; @(negedge clk); cmd_cfg = 0; cmd_run = 1; @(negedge clk); cmd_run = 0;
    bfm_reset(); cyc = 0; limit = 40 * (cnt[0] + 20000) + 200000; finished = 0;
    while (!finished && cyc < limit) begin
      for (int s = 0; s < NP; s++) begin arvalid[s] = d_arvalid[s]; araddr[s] = d_araddr[40*s +: 40]; arlen[s] = d_arlen[8*s +: 8]; end
      bfm_drive();
      for (int s = 0; s < NP; s++) begin d_arready[s] = arready[s]; d_rvalid[s] = rvalid[s]; d_rdata[128*s +: 128] = rdata[s]; d_rlast[s] = rlast[s]; end
      sb_ready = (sbr >= 100) ? 1'b1 : (rnd100() < sbr);
      if (re_q) sa_rdata = spa[addr_q];
      #0.5;
      re_q = sa_re; addr_q = sa_addr;
      for (int s = 0; s < NP; s++) rready[s] = d_rready[s];
      if (g_rk_ok && cyc_rk < 0) cyc_rk = cyc;
      if (dut.start && cyc_start < 0) cyc_start = cyc;
      if (dut.t_valid && dut.t_ready) begin
        if (first_tier < 0) first_tier = cyc;
        for (int k = 0; k < 4; k++) if (dut.t_data[2*k +: 2] != etier[4*tw + k][1:0]) begin
          err++; if (err < 6) $display("tier col %0d = %0d exp %0d", (4*tw + k), dut.t_data[2*k +: 2], etier[4*tw + k]); end
        tw++; if (4 * tw == d_in) tw = 0;
      end
      if (dut.p_valid && dut.p_ready) begin
        if (first_pw < 0) first_pw = cyc;
        if (dut.p_word !== eplan[pw]) begin err++; if (err < 6) $display("plan entry %0d = %h exp %h", pw, dut.p_word, eplan[pw]); end
        pw++; if (pw == n_plan) pw = 0;
      end
      if (dut.y_valid && dut.e_y_ready) last_y = cyc;
      if (dut.k_valid && dut.k_ready) last_k = cyc;
      if (sb_we && sb_ready) begin err++; if (err < 6) $display("port-B y write at %h in a head descriptor", sb_addr); end
      if (sk_we && sb_ready) begin
        int i; i = sk_addr - YDST; nsk++;
        if (first_k < 0) first_k = cyc;
        if (i < 0 || i >= K) begin err++; if (err < 8) $display("result word at %h outside y_dst .. y_dst + K - 1", sk_addr); end
        else begin
          kwr[i]++;
          if (sk_wdata !== etk[i]) begin err++; if (err < 8) $display("result %0d = %h exp %h (row %0d exp %0d)", i, sk_wdata, etk[i], sk_wdata[57:40], etk[i][57:40]); end
        end
      end
      if (irq) nirq++;
      if (job_done) njd++;
      @(posedge clk);
      bfm_update();
      cyc++;
      @(negedge clk);
      if (!busy && cyc > 4) begin if (cyc_done < 0) cyc_done = cyc; idle_n++; if (idle_n == 3) finished = 1; end
    end
    if (!finished) begin err++; $display("TIMEOUT at cycle %0d", cyc); end
    for (int k = 0; k < 16; k++) begin stat_sel = k; #0.1; ctr[k] = stat_data; end
    if (bad) begin
      if (!err_o) begin err++; $display("BAD %0d: descriptor not rejected (err low)", bad); end
      if (nsk != 0 || ctr[5] != 0 || ctr[11] != 0) begin err++; $display("BAD %0d: writes %0d reads %0d jobs %0d", bad, nsk, ctr[5], ctr[11]); end
      if (nirq != 1) begin err++; $display("BAD %0d: irq pulses %0d", bad, nirq); end
      err += bfm_err;
      $display("tb_head BAD %0d %s: %0d cycles, err %0d, irq %0d, writes %0d, reads %0d, jobs %0d, %0d mismatches -> %s", bad, cdir, cyc_done, err_o, nirq, nsk, ctr[5], ctr[11], err, err ? "FAIL" : "PASS");
      $finish;
    end
    if (err_o) begin err++; $display("error flag"); end
    for (int i = 0; i < K; i++) if (kwr[i] != 1) begin err++; if (err < 12) $display("result word %0d written %0d times", i, kwr[i]); end
    if (nsk != K) begin err++; $display("result writes %0d exp %0d", nsk, K); end
    if (ctr[2] != cnt[0]) begin err++; $display("BEATS_TOTAL %0d exp %0d", ctr[2], cnt[0]); end
    if (ctr[3] != ctr[2]) begin err++; $display("BEATS_PLANNED %0d != BEATS_TOTAL %0d", ctr[3], ctr[2]); end
    if (ctr[5] != cnt[1]) begin err++; $display("AXI_TXN %0d exp %0d", ctr[5], cnt[1]); end
    if (ctr[11] != 1 || njd != 1) begin err++; $display("JOBS %0d / pulses %0d exp 1", ctr[11], njd); end
    if (nirq != 1) begin err++; $display("irq pulses %0d", nirq); end
    err += bfm_err;
    $display("tb_head %s FAULT_CTL %0d seed %0d LAT %0d-%0d SBR %0d K %0d gumbel %0d: done %0d cycles (start %0d, rk_ok %0d), first_plan %0d, last y %0d, last key %0d, first result %0d, CYC_BUSY %0d CYC_FRONT %0d BEATS %0d TXN %0d STALL_DRAM %0d SLICE_IDLE %0d, TOPK cand %0d ins %0d stall %0d cyc %0d, util %0d %%, %0d mismatches -> %s",
             cdir, FAULT_CTL, seed0, lmin, lmax, sbr, K, gum, cyc_done, cyc_start, cyc_rk, first_pw, last_y, last_k, first_k, ctr[0], ctr[1], ctr[2], ctr[5], ctr[6], ctr[8],
             ctr[12], ctr[13], ctr[14], ctr[15], (100 * ctr[2]) / (4 * ctr[0]), err, err ? "FAIL" : "PASS");
    if (csv != "") begin
      fcsv = $fopen(csv, "a");
      $fwrite(fcsv, "%s,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%s\n", cdir, FAULT_CTL, seed0, lmin, lmax, sbr, K, gum,
              cyc_done, cyc_start, cyc_rk, first_pw, last_y, last_k, first_k, ctr[0], ctr[1], ctr[2], ctr[5], ctr[6], ctr[8], ctr[12], ctr[13], ctr[14], ctr[15], err,
              err ? "FAIL" : "PASS");
      $fclose(fcsv);
    end
    $finish;
  end
endmodule
