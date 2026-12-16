// Run 26: Run-22 tb_engine + parameter ORDP (rtl/bs_dispatch.sv ORD: 1 = largest unit first once the plan is
// complete). With ORDP != 0 the per-port order check becomes "tiles non-decreasing on a port" (units of one tile may
// come in any order); every other check is unchanged (each unit exactly once per tile, contiguous reads, y rows).
// CSV / ATT rows carry ORD after PF.
// Run 22: Run-21 tb_engine + parameter PFP (AGU next-entry prefetch, rtl/bs_agu.sv PF) + a per-slice, per-cycle
// attribution of every port cycle (+ATT=<csv>): beat | lane stall | data in flight | entry pipeline (FETCH..PREP/ISSUE
// with nothing outstanding) | ping-pong window | plan not written yet | claim latency | slice finished. All checks as Run 21.
// Run 21: testbench for RTL blocks 3-6 (rtl/bs_engine.sv = bs_replay + 4 x bs_lanes + bs_reduce).
// Everything from the Plan RAM to y_tile is RTL now; the testbench only models the planner write stream (golden Plan
// RAM words at a random rate +PW %), the front-end's x / tier writes (before start), and the HP ports (Run-12
// randomised AXI read-slave BFM). tiles_done comes from the RTL reduce.
// Checks (normal modes): every read address / length = golden agu16() (reads.hex), each unit's reads contiguous on one
// port, every unit claimed exactly once per tile, units on a port in increasing order, no read of a unit before its
// group_end entry was written, ping-pong window (a beat of tile tau enters the lanes only while tau <= tiles_done + 1),
// router error flag, every y_tile row written exactly once and equal to the golden y.hex (36-b y_int), tiles in order.
// STREAM (+STREAM=<dir>): read k on port k mod 4 = reads.hex, every VU word = vufifo.hex (as Run 20).
// Usage: vvp tb_engine +CASE=<dir> [+EXP=<dir with reads.hex>] [+PW= +SEED= +PAR= +PRV= +LMIN= +LMAX= +OUT= +CSV=]
//        planted RTL faults: iverilog -Ptb_engine.FAULT=<1..10>
`timescale 1ns/1ps
module tb_engine;
  parameter int FAULT = 0;
  parameter int OUTP  = 16;
  parameter int PFP   = 0;
  parameter int ORDP  = 0;
  localparam int MAXW = 1 << 19, MAXD = 4096, MAXE = 8192, MAXRD = 65536, MAXR = 8192, MAXU = 64, MAXT = 8;
  logic [127:0] mem [0:MAXW-1];
  `include "axi_rd_bfm.svh"
  logic clk = 0, rst_n = 0;
  always #2 clk = ~clk;                         // 250 MHz
  logic        start = 0, promo = 0; logic [1:0] mode; logic [15:0] d_in, n_tiles, tiles_done;
  logic [31:0] n0b, n1b, scb, st_start = 0, st_nreads = 0;
  logic        x_we = 0; logic [11:0] x_wa = 0; logic [9:0] x_wd = 0;
  logic        p_valid = 0, p_ready; logic [31:0] p_word = 0;
  logic [3:0]  d_arvalid, d_arready = 0, d_rvalid = 0, d_rready, d_rlast = 0;
  logic [159:0] d_araddr; logic [31:0] d_arlen; logic [511:0] d_rdata = 0;
  logic        v_valid, v_ready = 0, d_done, d_err, y_valid; logic [511:0] v_data; logic [31:0] pr_wait;
  logic [15:0] y_tau; logic [9:0] y_row; logic [143:0] y_data; logic [127:0] stall_c, beat_c;
  bs_engine #(.FAULT(FAULT), .OUT(OUTP), .PF(PFP), .ORD(ORDP)) dut (
    .clk, .rst_n, .start, .mode, .promo_en(promo), .d_in, .n_tiles, .n0_base(n0b), .n1_base(n1b), .sc_base(scb),
    .st_start, .st_nreads, .x_we, .x_wa, .x_wd, .x_we4(1'b0), .x_wa4(10'd0), .x_wd4(40'd0), .p_valid, .p_ready, .p_word, .p_empty(1'b0),
    .arvalid(d_arvalid), .arready(d_arready), .araddr(d_araddr), .arlen(d_arlen),
    .rvalid(d_rvalid), .rready(d_rready), .rdata(d_rdata), .rlast(d_rlast),
    .v_valid, .v_ready, .v_data, .y_valid, .y_ready(1'b1), .y_tau, .y_row, .y_data, .tiles_done,
    .done(d_done), .err(d_err), .pr_wait, .stall_cnt(stall_c), .beat_cnt(beat_c));

  logic [31:0] desc [0:7]; logic [7:0] xm [0:MAXD-1]; logic [3:0] etier [0:MAXD-1]; logic [31:0] eplan [0:MAXE-1];
  logic [47:0] ey [0:MAXR-1]; logic [95:0] erd [0:MAXRD-1]; logic [63:0] esr [0:MAXRD-1]; logic [511:0] efifo [0:4*MAXRD-1];
  int n_plan = 0, n_rd = 0, nu = 0, err = 0, p_pw = 50, p_vu = 100, stream = 0;
  int rd_first [MAXRD], ustart [MAXU], uend_w [MAXU], ufa [MAXT*MAXU], ufi [MAXT*MAXU], nuf = 0;
  int sp [NP], last_ug [NP], claimed [MAXT][MAXU], ywr [MAXR];
  longint beats = 0, first_ar = -1, plan_done_cyc = -1, last_beat = 0, last_y = 0, sbeats [NP];
  int nv = 0, nar = 0, ny = 0, sk [NP], pw_i = 0, seed0, last_ytau = 0;
  string cdir, edir, sdir, csv;
  function automatic longint ad(int i); return longint'(erd[i][39:0]); endfunction

  task automatic check_ar(int s, longint a, int len);
    int i;
    nar++; if (first_ar < 0) first_ar = cyc;
    if (stream) begin
      i = sk[s]; sk[s] += 4;
      if (i >= st_nreads || esr[i][39:0] != a || len != 16) begin err++; if (err < 6) $display("STREAM AR port %0d: %h len %0d, exp read %0d %h", s, a, len, i, esr[i][39:0]); end
    end else begin
      if (sp[s] < 0) begin
        int t, u, ug;
        i = -1; for (int q = 0; q < nuf; q++) if (ufa[q] == a) i = ufi[q];
        if (i < 0) begin err++; if (err < 6) $display("port %0d: read %h is not the first read of any unit", s, a); i = 0; end
        t = erd[i][95:80]; u = erd[i][79:64]; ug = t * nu + u;
        if (claimed[t][u]) begin err++; if (err < 6) $display("unit t%0d u%0d claimed twice", t, u); end
        claimed[t][u] = 1;
        if (ORDP != 0) begin
          if (t < last_ug[s] / nu) begin err++; if (err < 6) $display("port %0d: tile %0d after tile %0d", s, t, last_ug[s] / nu); end
        end else if (ug <= last_ug[s]) begin err++; if (err < 6) $display("port %0d: unit order %0d after %0d", s, ug, last_ug[s]); end
        last_ug[s] = ug;
        if (t == 0 && (uend_w[u] < 0)) begin err++; if (err < 6) $display("unit %0d read before its plan entries were written", u); end
      end else i = sp[s] + 1;
      if (i >= n_rd || ad(i) != a || erd[i][55:48] + 1 != len) begin
        err++; if (err < 6) $display("port %0d: read %h len %0d, expected #%0d %h len %0d", s, a, len, i, ad(i), erd[i][55:48] + 1);
      end
      sp[s] = erd[i][40] ? -1 : i;
    end
  endtask

  // ---- Run 22 attribution (normal modes): category per slice per cycle
  longint att [NP][8]; longint arb [NP]; string attf; integer fatt;
  wire [3:0] a_st [NP]; wire [4:0] a_out [NP];
  assign a_st[0] = dut.u_rep.g_slice[0].u_agu.st; assign a_out[0] = dut.u_rep.g_slice[0].u_agu.outst;
  assign a_st[1] = dut.u_rep.g_slice[1].u_agu.st; assign a_out[1] = dut.u_rep.g_slice[1].u_agu.outst;
  assign a_st[2] = dut.u_rep.g_slice[2].u_agu.st; assign a_out[2] = dut.u_rep.g_slice[2].u_agu.outst;
  assign a_st[3] = dut.u_rep.g_slice[3].u_agu.st; assign a_out[3] = dut.u_rep.g_slice[3].u_agu.outst;
  task automatic attribute();
    logic act, has_unit, win; int c;
    act = dut.u_rep.u_disp.active;
    has_unit = act && (dut.u_rep.u_disp.cu < dut.u_rep.u_disp.nu) && (dut.u_rep.u_disp.ctau < dut.u_rep.u_disp.nt);
    win = has_unit && !(dut.u_rep.u_disp.ctau <= tiles_done + 16'd1);
    for (int s = 0; s < NP; s++) begin
      if (dut.o_valid[s] && dut.o_ready[s]) c = 0;
      else if (dut.o_valid[s]) c = 1;
      else if (a_out[s] != 0) c = 2;
      else if (a_st[s] >= 1 && a_st[s] <= 5) c = 3;
      else if (a_st[s] == 0 && win) c = 4;
      else if (a_st[s] == 0 && act && (dut.u_rep.u_disp.cu >= dut.u_rep.u_disp.nu)) c = 5;
      else if (a_st[s] == 0 && act) c = 6;
      else c = 7;
      att[s][c]++;
      // AR side: cycles the AGU spends in FETCH / WAIT / LOAD (entry change) while it could issue (outstanding < OUT)
      if (a_st[s] >= 1 && a_st[s] <= 3 && a_out[s] < OUTP) arb[s]++;
    end
  endtask
  integer fcsv;
  initial begin
    int limit, finished; longint prog, last_prog; prog = 0; last_prog = 0;
    bfm_args(); seed0 = seed; void'($value$plusargs("PW=%d", p_pw)); void'($value$plusargs("PVU=%d", p_vu));
    for (int s = 0; s < NP; s++) begin sp[s] = -1; last_ug[s] = -1; sbeats[s] = 0; sk[s] = s; arb[s] = 0; for (int c = 0; c < 8; c++) att[s][c] = 0; end
    for (int t = 0; t < MAXT; t++) for (int u = 0; u < MAXU; u++) claimed[t][u] = 0;
    for (int r = 0; r < MAXR; r++) ywr[r] = 0;
    if ($value$plusargs("STREAM=%s", sdir)) begin
      stream = 1; cdir = sdir;
      $readmemh({sdir, "/desc.hex"}, desc); $readmemh({sdir, "/ddr.hex"}, mem); $readmemh({sdir, "/reads.hex"}, esr);
      $readmemh({sdir, "/vufifo.hex"}, efifo);
      mode = 2; st_nreads = desc[1]; st_start = desc[2]; d_in = 0; n_tiles = 0; n0b = 0; n1b = 0; scb = 0;
    end else begin
      if (!$value$plusargs("CASE=%s", cdir)) cdir = "../../2026-12-12_run20_rtl_replay/vectors/shift/syn_m1_d256";
      if (!$value$plusargs("EXP=%s", edir)) edir = cdir;
      $readmemh({cdir, "/desc.hex"}, desc); $readmemh({cdir, "/x.hex"}, xm); $readmemh({cdir, "/ddr.hex"}, mem);
      $readmemh({cdir, "/tiers.hex"}, etier); $readmemh({cdir, "/plan.hex"}, eplan); $readmemh({cdir, "/y.hex"}, ey);
      for (int i = 0; i < MAXRD; i++) erd[i] = 'x;
      $readmemh({edir, "/reads.hex"}, erd);
      mode = desc[0][1:0]; promo = desc[0][2]; d_in = desc[1][15:0]; n_tiles = desc[1][31:16]; n0b = desc[2]; n1b = desc[3]; scb = desc[4];
      begin int stop, f; stop = 0; f = 1;
        for (int e = 0; e < MAXE; e++) if (!stop) begin n_plan++; if (eplan[e][6]) stop = 1; end
        for (int e = 0; e < n_plan; e++) begin if (f) begin ustart[nu] = e; uend_w[nu] = -1; end f = eplan[e][7]; if (f) nu++; end
      end
      for (int i = 0; i < MAXRD; i++) if (n_rd == i && erd[i][0] !== 1'bx) begin
        rd_first[i] = (i == 0) || erd[(i > 0) ? i-1 : 0][40]; if (rd_first[i]) begin ufa[nuf] = erd[i][31:0]; ufi[nuf] = i; nuf++; end n_rd++; end
    end
    void'($value$plusargs("CSV=%s", csv));
    repeat (3) @(negedge clk); rst_n = 1;
    // front-end stand-in: write x and the tier code of every column into the slices' x RAMs
    if (!stream) for (int j = 0; j < d_in; j++) begin x_we = 1; x_wa = j; x_wd = {etier[j][1:0], xm[j]}; @(negedge clk); end
    x_we = 0;
    @(negedge clk); start = 1; @(negedge clk); start = 0;
    bfm_reset(); cyc = 0; limit = stream ? 40 * st_nreads * 16 + 20000 : 50 * n_rd * 16 + 100000; finished = 0;
    while (!finished && cyc < limit && cyc - last_prog < 20000) begin
      if (beats + nar + nv + ny != prog) begin prog = beats + nar + nv + ny; last_prog = cyc; end
      p_valid = !stream && (pw_i < n_plan) && (rnd100() < p_pw); p_word = eplan[pw_i];
      for (int s = 0; s < NP; s++) begin arvalid[s] = d_arvalid[s]; araddr[s] = d_araddr[40*s +: 40]; arlen[s] = d_arlen[8*s +: 8]; end
      bfm_drive();
      for (int s = 0; s < NP; s++) begin d_arready[s] = arready[s]; d_rvalid[s] = rvalid[s]; d_rdata[128*s +: 128] = rdata[s]; d_rlast[s] = rlast[s]; end
      v_ready = (rnd100() < p_vu);
      #0.5;
      for (int s = 0; s < NP; s++) rready[s] = d_rready[s];
      if (p_valid) begin
        if (eplan[pw_i][7]) begin int fd; fd = 0; for (int u = 0; u < nu; u++) if (!fd && uend_w[u] < 0) begin uend_w[u] = cyc; fd = 1; end end
        pw_i++; if (pw_i == n_plan) plan_done_cyc = cyc;
      end
      for (int s = 0; s < NP; s++) if (d_arvalid[s] && d_arready[s]) check_ar(s, d_araddr[40*s +: 40], d_arlen[8*s +: 8] + 1);
      // beats entering the lanes (RTL handshake inside the DUT): ping-pong window
      for (int s = 0; s < NP; s++) if (dut.o_valid[s] && dut.o_ready[s]) begin
        int t; t = dut.o_tau[12*s +: 12]; beats++; sbeats[s]++; last_beat = cyc;
        if (t > tiles_done + 1) begin err++; if (err < 6) $display("port %0d: beat of tile %0d with tiles_done %0d", s, t, tiles_done); end
      end
      if (!stream) attribute();
      if (y_valid) begin
        ny++; last_y = cyc;
        if (y_tau < last_ytau) begin err++; if (err < 6) $display("y tile %0d after tile %0d", y_tau, last_ytau); end
        last_ytau = y_tau;
        for (int k = 0; k < 4; k++) begin
          int r; longint v, e; r = y_tau * 1024 + y_row + 16 * k;
          v = $signed(y_data[36*k +: 36]); e = $signed(ey[r]);
          ywr[r]++;
          if (v != e) begin err++; if (err < 8) $display("y[%0d] (tile %0d row %0d) = %0d exp %0d", r, y_tau, y_row + 16 * k, v, e); end
        end
      end
      if (v_valid && v_ready) begin
        if (v_data !== efifo[nv]) begin err++; if (err < 6) $display("VU word %0d mismatch", nv); end
        nv++;
      end
      @(posedge clk);
      bfm_update();
      cyc++;
      if (stream) finished = (nv == 4 * st_nreads) && d_done;
      else finished = d_done && (tiles_done == n_tiles) && (nar == n_rd);
      @(negedge clk);
    end
    if (!finished) begin err++; $display("TIMEOUT at cycle %0d (reads %0d/%0d, VU words %0d, y beats %0d, tiles_done %0d)", cyc, nar, n_rd, nv, ny, tiles_done); end
    if (d_err) begin err++; $display("router error flag set"); end
    if (!stream) begin
      for (int t = 0; t < n_tiles; t++) for (int u = 0; u < nu; u++) if (!claimed[t][u]) begin err++; if (err < 8) $display("unit t%0d u%0d never claimed", t, u); end
      for (int r = 0; r < n_tiles * 1024; r++) if (ywr[r] != 1) begin err++; if (err < 8) $display("y[%0d] written %0d times", r, ywr[r]); end
    end
    err += bfm_err;
    begin longint st; st = stall_c[31:0] + stall_c[63:32] + stall_c[95:64] + stall_c[127:96];
    $display("tb_engine %s PF %0d ORD %0d FAULT %0d seed %0d PW %0d LAT %0d-%0d OUT %0d: %0d reads, %0d beats, %0d cycles, util %0d %%, first_ar %0d, plan_done %0d, last_beat %0d, last_y %0d, pr_wait %0d, stall_scale %0d, slice beats %0d/%0d/%0d/%0d, %0d mismatches -> %s",
             cdir, PFP, ORDP, FAULT, seed0, p_pw, lmin, lmax, max_out, nar, stream ? 16 * nar : beats, cyc,
             stream ? (100 * nv) / cyc : (100 * beats) / (4 * cyc), first_ar, plan_done_cyc, last_beat, last_y, pr_wait, st,
             sbeats[0], sbeats[1], sbeats[2], sbeats[3], err, err ? "FAIL" : "PASS");
    if (csv != "") begin
      fcsv = $fopen(csv, "a");
      $fwrite(fcsv, "%s,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%s\n", cdir, PFP, ORDP, FAULT, seed0, p_pw, lmin, lmax, max_out,
              nar, stream ? 16 * nar : beats, cyc, first_ar, plan_done_cyc, last_beat, last_y, pr_wait, st, sbeats[0], sbeats[1], sbeats[2], sbeats[3],
              err ? "FAIL" : "PASS");
      $fclose(fcsv);
    end end
    if (!stream && $value$plusargs("ATT=%s", attf)) begin
      fatt = $fopen(attf, "a");
      $fwrite(fatt, "%s,%0d,%0d,%0d,%0d,%0d,%0d,%0d", cdir, PFP, ORDP, seed0, lmin, lmax, max_out, cyc);
      for (int c = 0; c < 8; c++) $fwrite(fatt, ",%0d", att[0][c] + att[1][c] + att[2][c] + att[3][c]);
      $fwrite(fatt, ",%0d,%s\n", arb[0] + arb[1] + arb[2] + arb[3], err ? "FAIL" : "PASS");
      $fclose(fatt);
    end
    $finish;
  end
endmodule
