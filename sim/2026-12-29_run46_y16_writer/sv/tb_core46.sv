// Run 46 (2026-12-29): copy of tb_core41 with the fp16 Y writer (+Y16): the descriptors get w0.y16_en[7], s_x (sx.hex) sits
// in the scratchpad word after x (0x1000 + d_in/4), and the case's ddr.hex carries the SS region. Checks in Y16 mode:
// every fp16 Y word (sk port) = y16.hex and written once per job (n_tiles*h/4 words at y_dst), no y_int write on port B,
// BEATS_TOTAL = jobs * (golden beats + SS beats), BEATS_PLANNED = jobs * golden beats, AXI_TXN = jobs * (golden reads +
// SS reads) (y16info.hex); without +Y16 the testbench is tb_core41 (y_int path, unchanged checks).
// Faults: -Ptb_core46.FAULT_YW=n (bs_ywr FAULT 1..6), FAULT_CTL as before.
// Run 41 (2026-12-26): copy of the Run-22 tb_core with the tile height h = 1024 >> hs, hs = desc w6[27:26]: w6 keeps
// hs next to the chain pointer, y row r of tile tau is expected at y_dst + tau*h + r, n_tiles*h rows per job.
// Run 22: testbench for rtl/bs_core.sv (bs_ctrl + bs_frontend + bs_planner + bs_engine): one descriptor chain from
// x in the scratchpad to y_int in the scratchpad. Only the scratchpad (port A read, port B write) and the 4 HP ports
// (Run-12 randomised AXI read-slave BFM) are modelled; everything else is RTL.
// Normal modes: the case's descriptor is placed at word 0 (y_dst 0x0000) and, with +CHAIN, again at word 8
// (y_dst 0x8000, irq_en) with w6 = 8, so the controller runs the matrix twice without CPU help. x at word 0x1000.
// Checks: every tier word = tiers.hex, every Plan RAM write = plan.hex (per job), every y row written once per job and
// = y.hex, monitor counters (BEATS_TOTAL = golden beats x jobs, BEATS_PLANNED = BEATS_TOTAL, AXI_TXN = golden reads x
// jobs, JOBS, one irq), AXI protocol (BFM). STREAM (+STREAM=<dir>): every VU word = vufifo.hex, BEATS = 16 n_reads.
// Usage: vvp tb_core +CASE=<dir> [+CHAIN] [+SEED= +PAR= +PRV= +LMIN= +LMAX= +CSV=]   faults: -Ptb_core.FAULT=n / FAULT_CTL=n
`timescale 1ns/1ps
module tb_core46;
  parameter int FAULT = 0;
  parameter int FAULT_CTL = 0;
  parameter int PFP = 0;
  parameter int OUTP = 16;
  parameter int FAULT_YW = 0;   // Run 41: outstanding reads per HP port (A3: 16 = the HP issuing limit)
  localparam int MAXW = 1 << 19, MAXD = 4096, MAXE = 8192, MAXR = 8192, MAXRD = 65536;
  logic [127:0] mem [0:MAXW-1];
  `include "axi_rd_bfm.svh"
  logic clk = 0, rst_n = 0;
  always #2 clk = ~clk;
  logic cmd_cfg = 0, cmd_run = 0, busy, irq, job_done, err_o; logic [15:0] cmd_addr = 0; logic [3:0] stat_sel = 0; logic [63:0] stat_data;
  logic sa_re, sb_we; logic [15:0] sa_addr, sb_addr; logic [31:0] sa_rdata = 0; logic [143:0] sb_wdata;
  logic [3:0] d_arvalid, d_arready = 0, d_rvalid = 0, d_rready, d_rlast = 0;
  logic [159:0] d_araddr; logic [31:0] d_arlen; logic [511:0] d_rdata = 0;
  logic v_valid, v_ready = 0; logic [511:0] v_data;
  logic sk_we; logic [15:0] sk_addr; logic [63:0] sk_wdata; logic sbr = 1;
  int y16 = 0, sbrp = 100, nsk = 0; logic [63:0] ey16 [0:16383]; logic [31:0] yinfo [0:4]; logic [31:0] sxw [0:0]; int y16w [0:65535];
  bs_core #(.PF(PFP), .OUT(OUTP), .FAULT(FAULT), .FAULT_CTL(FAULT_CTL), .FAULT_YW(FAULT_YW)) dut (
    .clk, .rst_n, .cmd_cfg, .cmd_addr, .cmd_run, .busy, .irq, .job_done, .stat_sel, .stat_data,
    .sa_re, .sa_addr, .sa_rdata, .sb_we, .sb_addr, .sb_wdata, .sb_ready(sbr), .rresp(8'd0), .sk_we, .sk_addr, .sk_wdata,   // Run 23: scratchpad always ready, RRESP OKAY
    .arvalid(d_arvalid), .arready(d_arready), .araddr(d_araddr), .arlen(d_arlen),
    .rvalid(d_rvalid), .rready(d_rready), .rdata(d_rdata), .rlast(d_rlast), .v_valid, .v_ready, .v_data, .err(err_o));

  logic [31:0] spa [0:65535]; logic [47:0] ymem [0:65535]; int ywr [0:65535];
  logic [31:0] desc [0:7]; logic [7:0] xm [0:MAXD-1]; logic [3:0] etier [0:MAXD-1]; logic [31:0] eplan [0:MAXE-1];
  logic [47:0] ey [0:MAXR-1]; logic [95:0] erd [0:MAXRD-1]; logic [511:0] efifo [0:4*MAXRD-1];
  logic re_q = 0; logic [15:0] addr_q = 0; int idle_n = 0;
  int stream = 0, chain = 0, jobs, n_plan = 0, n_rd = 0, err = 0, nirq = 0, njd = 0, tw = 0, pw = 0, nv = 0;
  longint gbeats = 0, cyc_done = -1, first_pw = -1, first_tier = -1;
  string cdir, edir, csv; int seed0; integer fcsv;
  longint ctr [0:11]; int hrows = 1024; longint gbeats_ss = 0; int nrd_ss = 0;

  initial begin
    int limit, finished, d_in, n_tiles, hsv;
    bfm_args(); seed0 = seed;
    chain = $test$plusargs("CHAIN");
    y16 = $test$plusargs("Y16"); void'($value$plusargs("SBR=%d", sbrp));
    for (int i = 0; i < 65536; i++) y16w[i] = 0;
    for (int i = 0; i < 65536; i++) begin spa[i] = 0; ywr[i] = 0; end
    if ($value$plusargs("STREAM=%s", cdir)) begin
      stream = 1; chain = 0;
      $readmemh({cdir, "/desc.hex"}, desc); $readmemh({cdir, "/ddr.hex"}, mem); $readmemh({cdir, "/reads.hex"}, erd);
      $readmemh({cdir, "/vufifo.hex"}, efifo);
      for (int k = 0; k < 8; k++) spa[k] = desc[k];
      spa[0][24] = 1'b1;
      gbeats = 16 * desc[1]; n_rd = desc[1];
    end else begin
      if (!$value$plusargs("CASE=%s", cdir)) cdir = "../../2026-12-12_run20_rtl_replay/vectors/shift/syn_m1_d256";
      $readmemh({cdir, "/desc.hex"}, desc); $readmemh({cdir, "/x.hex"}, xm); $readmemh({cdir, "/ddr.hex"}, mem);
      $readmemh({cdir, "/tiers.hex"}, etier); $readmemh({cdir, "/plan.hex"}, eplan); $readmemh({cdir, "/y.hex"}, ey);
      for (int i = 0; i < MAXRD; i++) erd[i] = 'x;
      if (!$value$plusargs("EXP=%s", edir)) edir = cdir;
      $readmemh({edir, "/reads.hex"}, erd);
      begin int stop; stop = 0; for (int e = 0; e < MAXE; e++) if (!stop) begin n_plan++; if (eplan[e][6]) stop = 1; end end
      for (int i = 0; i < MAXRD; i++) if (n_rd == i && erd[i][0] !== 1'bx) begin n_rd++; gbeats += erd[i][55:48] + 1; end
      d_in = desc[1][15:0]; n_tiles = desc[1][31:16];
      gbeats = gbeats;   // golden reads.hex lists every read of every tile
      for (int k = 0; k < 8; k++) begin spa[k] = desc[k]; spa[8 + k] = desc[k]; end
      spa[5] = {16'h0000, 16'h1000}; spa[13] = {16'h8000, 16'h1000};
      hsv = desc[6][27:26]; hrows = 1024 >> hsv;
      spa[6] = {4'd0, desc[6][27:26], 26'd0} | (chain ? 32'd8 : 32'd0); spa[14] = {4'd0, desc[6][27:26], 26'd0};
      spa[0][24] = !chain; spa[8][24] = 1'b1;              // irq_en on the last descriptor only                       // irq_en on the last descriptor
      for (int i = 0; i < d_in / 4; i++) spa[16'h1000 + i] = {xm[4*i+3], xm[4*i+2], xm[4*i+1], xm[4*i]};
      if (y16) begin
        $readmemh({cdir, "/y16.hex"}, ey16); $readmemh({cdir, "/y16info.hex"}, yinfo); $readmemh({cdir, "/sx.hex"}, sxw);
        spa[0][7] = 1'b1; spa[8][7] = 1'b1; spa[16'h1000 + d_in / 4] = sxw[0];
      end else begin spa[0][7] = 1'b0; spa[8][7] = 1'b0; end
    end
    jobs = chain ? 2 : 1;
    void'($value$plusargs("CSV=%s", csv));
    repeat (3) @(negedge clk); rst_n = 1;
    @(negedge clk); cmd_cfg = 1; cmd_addr = 0; @(negedge clk); cmd_cfg = 0; cmd_run = 1; @(negedge clk); cmd_run = 0;
    bfm_reset(); cyc = 0; limit = 60 * jobs * (gbeats + 2000) + 100000; finished = 0;
    while (!finished && cyc < limit) begin
      for (int s = 0; s < NP; s++) begin arvalid[s] = d_arvalid[s]; araddr[s] = d_araddr[40*s +: 40]; arlen[s] = d_arlen[8*s +: 8]; end
      bfm_drive();
      for (int s = 0; s < NP; s++) begin d_arready[s] = arready[s]; d_rvalid[s] = rvalid[s]; d_rdata[128*s +: 128] = rdata[s]; d_rlast[s] = rlast[s]; end
      v_ready = 1; sbr = ($urandom % 100) < sbrp;
      if (re_q) sa_rdata = spa[addr_q];                    // scratchpad port A: data of the previous cycle's read
      #0.5;
      re_q = sa_re; addr_q = sa_addr;
      for (int s = 0; s < NP; s++) rready[s] = d_rready[s];
      // tier words (front-end -> planner)
      if (dut.t_valid && dut.t_ready) begin
        if (first_tier < 0) first_tier = cyc;
        for (int k = 0; k < 4; k++) if (dut.t_data[2*k +: 2] != etier[4*tw + k][1:0]) begin
          err++; if (err < 6) $display("tier col %0d = %0d exp %0d", (4*tw + k), dut.t_data[2*k +: 2], etier[4*tw + k]); end
        tw++; if (4 * tw == desc[1][15:0]) tw = 0;
      end
      // Plan RAM writes
      if (dut.p_valid && dut.p_ready) begin
        if (first_pw < 0) first_pw = cyc;
        if (dut.p_word !== eplan[pw]) begin err++; if (err < 6) $display("plan entry %0d = %h exp %h", pw, dut.p_word, eplan[pw]); end
        pw++; if (pw == n_plan) pw = 0;
      end
      // y to the scratchpad
      if (sb_we && sbr && !y16) for (int k = 0; k < 4; k++) begin
        int a, r; longint v, e; a = sb_addr + 16 * k; v = $signed(sb_wdata[36*k +: 36]);
        r = (a >= 16'h8000) ? a - 16'h8000 : a; e = $signed(ey[r]);
        ywr[a]++;
        if (v != e) begin err++; if (err < 8) $display("y[%0d] (scratchpad %h) = %0d exp %0d", r, a, v, e); end
      end
      if (sb_we && sbr && y16) begin err++; if (err < 8) $display("y_int write on port B in Y16 mode at %h", sb_addr); end
      if (sk_we && sbr) begin
        int a, r; a = sk_addr; r = (a >= 16'h8000) ? a - 16'h8000 : a; nsk++;
        if (!y16) begin err++; if (err < 8) $display("sk write without Y16 at %h", a); end
        else begin
          y16w[a]++;
          if (sk_wdata !== ey16[r]) begin err++; if (err < 8) $display("Y16 word %0d (scratchpad %h) = %h exp %h", r, a, sk_wdata, ey16[r]); end
        end
      end
      if (stream && v_valid && v_ready) begin
        if (v_data !== efifo[nv]) begin err++; if (err < 6) $display("VU word %0d mismatch", nv); end
        nv++;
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
    if (err_o) begin err++; $display("router error flag"); end
    for (int k = 0; k < 12; k++) begin stat_sel = k; #0.1; ctr[k] = stat_data; end
    if (!stream && y16) begin
      for (int j = 0; j < jobs; j++) for (int r = 0; r < desc[1][31:16] * hrows / 4; r++)
        if (y16w[j * 16'h8000 + r] != 1) begin err++; if (err < 10) $display("Y16 word %0d of job %0d written %0d times", r, j, y16w[j * 16'h8000 + r]); end
      gbeats_ss = yinfo[0]; nrd_ss = yinfo[1];
    end else if (!stream) begin
      for (int j = 0; j < jobs; j++) for (int r = 0; r < desc[1][31:16] * hrows; r++)
        if (ywr[j * 16'h8000 + r] != 1) begin err++; if (err < 10) $display("y row %0d of job %0d written %0d times", r, j, ywr[j * 16'h8000 + r]); end
    end else if (nv != 4 * desc[1]) begin err++; $display("VU words %0d exp %0d", nv, 4 * desc[1]); end
    if (ctr[2] != jobs * (gbeats + gbeats_ss)) begin err++; $display("BEATS_TOTAL %0d exp %0d", ctr[2], jobs * (gbeats + gbeats_ss)); end
    if (ctr[3] != jobs * gbeats) begin err++; $display("BEATS_PLANNED %0d exp %0d", ctr[3], jobs * gbeats); end
    if (ctr[5] != jobs * (n_rd + nrd_ss)) begin err++; $display("AXI_TXN %0d exp %0d", ctr[5], jobs * (n_rd + nrd_ss)); end
    if (ctr[11] != jobs || njd != jobs) begin err++; $display("JOBS %0d / pulses %0d exp %0d", ctr[11], njd, jobs); end
    if (nirq != 1) begin err++; $display("irq pulses %0d", nirq); end
    err += bfm_err;
    // Run 42 (BACKLOG tile-height follow-up c): optional cycle budget, so performance faults (e.g. FAULT 17) fail too
    begin int cmax; if ($value$plusargs("CYCMAX=%d", cmax) && cyc_done > cmax) begin err++; $display("cycles %0d over the budget %0d", cyc_done, cmax); end end
    $display("tb_core46 %s SBR %0d h %0d %s PF %0d FAULT %0d/%0d seed %0d LAT %0d-%0d jobs %0d: %0d cycles, first_tier %0d, first_plan %0d, CYC_BUSY %0d CYC_FRONT %0d BEATS %0d PLANNED %0d TXN %0d STALL_DRAM %0d STALL_SCALE %0d SLICE_IDLE %0d, util %0d %%, %0d mismatches -> %s",
             y16 ? "Y16" : "YINT", sbrp, hrows, cdir, PFP, FAULT, FAULT_CTL, seed0, lmin, lmax, jobs, cyc_done, first_tier, first_pw, ctr[0], ctr[1], ctr[2], ctr[3], ctr[5], ctr[6], ctr[7], ctr[8],
             (100 * ctr[2]) / (4 * ctr[0]), err, err ? "FAIL" : "PASS");
    if (csv != "") begin
      fcsv = $fopen(csv, "a");
      $fwrite(fcsv, "%s,%0d,%0d,%s,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%s\n", y16 ? "Y16" : "YINT", FAULT_YW, hrows, cdir, PFP, FAULT, FAULT_CTL, seed0, lmin, lmax, jobs,
              cyc_done, first_tier, first_pw, ctr[0], ctr[1], ctr[2], ctr[5], ctr[6], ctr[7], ctr[8], err ? "FAIL" : "PASS");
      $fclose(fcsv);
    end
    $finish;
  end
endmodule
