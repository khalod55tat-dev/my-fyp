// Run 23 (Astra port): tb_core.sv of Run 22 extended for the Astra corner cases. Same checks as Run 22, plus
//   +YBP=<pct>    scratchpad port B not ready in <pct> % of cycles (sb_ready); a write counts only when sb_we && sb_ready
//   +RERR=<p> +RERRID=<k>  read k of HP port p returns RRESP = SLVERR (BFM); expects err, a finished job, all beats
//                 drained, no further y writes after the error, and the chain stopped (JOBS = 1)
//   +BAD=<n>      corrupt descriptor field n before the run (1 d_in = 0, 2 d_in = 4224, 3 d_in not a multiple of 128,
//                 4 n_tiles = 0, 5 N_hi > N_any, 6 N_any > d_in, 7 N0_base not 16-B aligned, 8 M0 with N_hi != 0);
//                 expects err, no read, no plan write, no y write, irq once, JOBS = 0
//                 Run 33 (scratchpad bounds, review finding 6): 9 y region past the scratchpad (y_dst = 0xFE00),
//                 10 x region past it (x_src = 0xFFF0), 11 y region past an 8 192-word scratchpad (y_dst = 0x1E00, any
//                 n_tiles; build with -Ptb_core23.SPY=8192, as in bs_soc). Compile with -DA33 for the Run-33 parameters.
//   +EMPTY        the case has no plan entry (every column skipped): no reads, y = 0 rows for every tile
// Compile with -DA23 (port sb_ready, Astra fix 4) and -DA23R (port rresp, fix 6) for the RTL after the Astra port; without it the same tests run against
// the Run-22 RTL (the 'failing test first' step). MAXW 2^20 words (16 MB DRAM image, max-plan case).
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
module tb_core23;
  parameter int FAULT = 0;
  parameter int FAULT_CTL = 0;
  parameter int PFP = 0;
  parameter int SPY = 65536;    // Run 33 (-DA33): scratchpad bounds passed to bs_core
  localparam int MAXW = 1 << 20, MAXD = 4096, MAXE = 8192, MAXR = 8192, MAXRD = 65536;
  logic [127:0] mem [0:MAXW-1];
  `include "axi_rd_bfm.svh"
  logic clk = 0, rst_n = 0;
  always #2 clk = ~clk;
  logic cmd_cfg = 0, cmd_run = 0, busy, irq, job_done, err_o; logic [15:0] cmd_addr = 0; logic [3:0] stat_sel = 0; logic [63:0] stat_data;
  logic sa_re, sb_we, sb_ready = 1; logic [7:0] d_rresp = 0; logic [15:0] sa_addr, sb_addr; logic [31:0] sa_rdata = 0; logic [143:0] sb_wdata;
  logic [3:0] d_arvalid, d_arready = 0, d_rvalid = 0, d_rready, d_rlast = 0;
  logic [159:0] d_araddr; logic [31:0] d_arlen; logic [511:0] d_rdata = 0;
  logic v_valid, v_ready = 0; logic [511:0] v_data;
`ifdef A33
  bs_core #(.PF(PFP), .FAULT(FAULT), .FAULT_CTL(FAULT_CTL), .SPY(SPY)) dut (
`else
  bs_core #(.PF(PFP), .FAULT(FAULT), .FAULT_CTL(FAULT_CTL)) dut (
`endif
    .clk, .rst_n, .cmd_cfg, .cmd_addr, .cmd_run, .busy, .irq, .job_done, .stat_sel, .stat_data,
    .sa_re, .sa_addr, .sa_rdata, .sb_we, .sb_addr, .sb_wdata,
`ifdef A23
    .sb_ready,
`endif
`ifdef A23R
    .rresp(d_rresp),
`endif
    .arvalid(d_arvalid), .arready(d_arready), .araddr(d_araddr), .arlen(d_arlen),
    .rvalid(d_rvalid), .rready(d_rready), .rdata(d_rdata), .rlast(d_rlast), .v_valid, .v_ready, .v_data, .err(err_o));

  logic [31:0] spa [0:65535]; logic [47:0] ymem [0:65535]; int ywr [0:65535];
  logic [31:0] desc [0:7]; logic [7:0] xm [0:MAXD-1]; logic [3:0] etier [0:MAXD-1]; logic [31:0] eplan [0:MAXE-1];
  logic [47:0] ey [0:MAXR-1]; logic [95:0] erd [0:MAXRD-1]; logic [511:0] efifo [0:4*MAXRD-1];
  logic re_q = 0; logic [15:0] addr_q = 0; int idle_n = 0;
  int ybp = 0, bad = 0, experr = 0, yafter = 0; longint err_cyc = -1;
  int stream = 0, chain = 0, jobs, n_plan = 0, n_rd = 0, err = 0, nirq = 0, njd = 0, tw = 0, pw = 0, nv = 0;
  longint gbeats = 0, cyc_done = -1, first_pw = -1, first_tier = -1;
  string cdir, edir, csv; int seed0; integer fcsv;
  longint ctr [0:11];

  initial begin
    int limit, finished, d_in, n_tiles;
    bfm_args(); seed0 = seed;
    chain = $test$plusargs("CHAIN");
    void'($value$plusargs("YBP=%d", ybp)); void'($value$plusargs("BAD=%d", bad));
    experr = (bad != 0) || (rerr_port >= 0);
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
      spa[6] = chain ? 32'd8 : 32'd0; spa[14] = 32'd0;
      spa[0][24] = !chain; spa[8][24] = 1'b1;              // irq_en on the last descriptor only                       // irq_en on the last descriptor
      for (int i = 0; i < d_in / 4; i++) spa[16'h1000 + i] = {xm[4*i+3], xm[4*i+2], xm[4*i+1], xm[4*i]};
      case (bad)
        1: spa[1][15:0] = 16'd0;
        2: spa[1][15:0] = 16'd4224;
        3: spa[1][15:0] = spa[1][15:0] + 16'd4;
        4: spa[1][31:16] = 16'd0;
        5: begin spa[7][12:0] = spa[7][28:16] + 13'd1; end
        6: begin spa[7][28:16] = spa[1][15:0] + 16'd1; spa[7][12:0] = 13'd0; end
        7: spa[2] = spa[2] + 32'd8;
        8: begin spa[0][1:0] = 2'd0; spa[7][12:0] = 13'd1; end
        9: spa[5][31:16] = 16'hFE00;                     // Run 33: y region wraps past 64 Ki words
        10: spa[5][15:0] = 16'hFFF0;                     // Run 33: x region wraps past 64 Ki words
        11: spa[5][31:16] = 16'h1E00;                    // Run 33: y region past an 8 192-word scratchpad
        default: ;
      endcase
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
      v_ready = 1;
      sb_ready = (ybp == 0) || (($urandom % 100) >= ybp);
      for (int s = 0; s < NP; s++) d_rresp[2*s +: 2] = rresp[s];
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
      if (sb_we && sb_ready && err_cyc >= 0) yafter++;
      if (sb_we && sb_ready) for (int k = 0; k < 4; k++) begin
        int a, r; longint v, e; a = sb_addr + 16 * k; v = $signed(sb_wdata[36*k +: 36]);
        r = (a >= 16'h8000) ? a - 16'h8000 : a; e = $signed(ey[r]);
        ywr[a]++;
        if (v != e) begin err++; if (err < 8) $display("y[%0d] (scratchpad %h) = %0d exp %0d", r, a, v, e); end
      end
      if (stream && v_valid && v_ready) begin
        if (v_data !== efifo[nv]) begin err++; if (err < 6) $display("VU word %0d mismatch", nv); end
        nv++;
      end
      if (err_o && err_cyc < 0) err_cyc = cyc;
      if (irq) nirq++;
      if (job_done) njd++;
      @(posedge clk);
      bfm_update();
      cyc++;
      @(negedge clk);
      if (!busy && cyc > 4) begin if (cyc_done < 0) cyc_done = cyc; idle_n++; if (idle_n == 3) finished = 1; end
    end
    if (!finished) begin err++; $display("TIMEOUT at cycle %0d", cyc); end
    if (!experr && err_o) begin err++; $display("error flag set"); end
    if (experr && !err_o) begin err++; $display("error flag NOT set"); end
    for (int k = 0; k < 12; k++) begin stat_sel = k; #0.1; ctr[k] = stat_data; end
    if (bad != 0) begin
      if (ctr[5] != 0 || ctr[2] != 0) begin err++; $display("BAD %0d: %0d reads / %0d beats issued", bad, ctr[5], ctr[2]); end
      if (pw != 0) begin err++; $display("BAD %0d: %0d plan writes", bad, pw); end
      for (int r = 0; r < 65536; r++) if (ywr[r] != 0) begin err++; if (err < 10) $display("BAD %0d: y written at %0d", bad, r); end
      if (ctr[11] != 0) begin err++; $display("BAD %0d: JOBS %0d", bad, ctr[11]); end
      if (nirq != 1) begin err++; $display("irq pulses %0d", nirq); end
    end else if (rerr_port >= 0) begin
      if (ctr[2] != gbeats) begin err++; $display("RERR: BEATS_TOTAL %0d exp %0d (responses must drain)", ctr[2], gbeats); end
      if (yafter > 1) begin err++; $display("RERR: %0d y writes after the error", yafter); end
      if (ctr[11] != 1) begin err++; $display("RERR: JOBS %0d exp 1 (chain must stop)", ctr[11]); end
      if (nirq != 1) begin err++; $display("irq pulses %0d", nirq); end
    end else if (!stream) begin
      for (int j = 0; j < jobs; j++) for (int r = 0; r < desc[1][31:16] * 1024; r++)
        if (ywr[j * 16'h8000 + r] != 1) begin err++; if (err < 10) $display("y row %0d of job %0d written %0d times", r, j, ywr[j * 16'h8000 + r]); end
    end else if (nv != 4 * desc[1]) begin err++; $display("VU words %0d exp %0d", nv, 4 * desc[1]); end
    if (experr) ; else begin
    if (ctr[2] != jobs * gbeats) begin err++; $display("BEATS_TOTAL %0d exp %0d", ctr[2], jobs * gbeats); end
    if (ctr[3] != ctr[2]) begin err++; $display("BEATS_PLANNED %0d != BEATS_TOTAL %0d", ctr[3], ctr[2]); end
    if (ctr[5] != jobs * n_rd) begin err++; $display("AXI_TXN %0d exp %0d", ctr[5], jobs * n_rd); end
    if (ctr[11] != jobs || njd != jobs) begin err++; $display("JOBS %0d / pulses %0d exp %0d", ctr[11], njd, jobs); end
    if (nirq != 1) begin err++; $display("irq pulses %0d", nirq); end
    end
    err += bfm_err;
    $display("tb_core23 %s YBP %0d BAD %0d RERR %0d PF %0d FAULT %0d/%0d seed %0d LAT %0d-%0d jobs %0d: %0d cycles, first_tier %0d, first_plan %0d, CYC_BUSY %0d CYC_FRONT %0d BEATS %0d PLANNED %0d TXN %0d STALL_DRAM %0d STALL_SCALE %0d SLICE_IDLE %0d, util %0d %%, %0d mismatches -> %s",
             cdir, ybp, bad, rerr_port, PFP, FAULT, FAULT_CTL, seed0, lmin, lmax, jobs, cyc_done, first_tier, first_pw, ctr[0], ctr[1], ctr[2], ctr[3], ctr[5], ctr[6], ctr[7], ctr[8],
             (ctr[0] > 0) ? (100 * ctr[2]) / (4 * ctr[0]) : 0, err, err ? "FAIL" : "PASS");
    if (csv != "") begin
      fcsv = $fopen(csv, "a");
      $fwrite(fcsv, "%s,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%s\n", cdir, ybp, bad, rerr_port, PFP, FAULT, FAULT_CTL, seed0, lmin, lmax, jobs,
              cyc_done, first_tier, first_pw, ctr[0], ctr[1], ctr[2], ctr[5], ctr[6], ctr[7], ctr[8], err ? "FAIL" : "PASS");
      $fclose(fcsv);
    end
    $finish;
  end
endmodule
