// Run 20: testbench for RTL blocks 3-4 (rtl/bs_replay.sv = Plan RAM + bs_dispatch + 4 x (bs_agu + bs_router) + bs_stream_merge).
// The DUT drives 4 AXI HP read ports into the Run-12 randomised read-slave BFM (random ARREADY, latency, RVALID gaps;
// protocol checks: ARLEN <= 15, no 4 KB crossing, <= OUT outstanding). The planner is modelled by writing the golden
// Plan RAM words at a random rate (+PW %) from the start cycle, so replay overlaps the plan writes (A3 §6.1 item 5).
// The lanes / scale / reduce are behavioural here (bs_ref_pkg::lane, the Run-8/12 scoreboard): they consume the DUT's
// labelled beats with random ready (+PRR %) and the STALL_SCALE rule (a unit may not end while the slice's previous
// 256-cycle drain runs), and a tile counts as reduced 256 cycles after its last unit ended (tiles_done back to the DUT).
// Checks (normal modes): every read address/length = golden agu16() (reads.hex), each unit's reads contiguous on one
// port, every unit claimed exactly once per tile, units on a port in increasing order, no read of a unit before its
// group_end entry was written, every beat label (kind, plane type, column, beat, SC row, tile, group end) = the label
// derived from the read address, ping-pong window (beats of tile tau only while tau <= tiles_done + 1), router error
// flag, and the final y (all tiles) = golden y.hex. STREAM (+STREAM=<dir>): read k on port k mod 4 = reads.hex, every
// VU FIFO word = vufifo.hex. Usage:
//   vvp tb_replay +CASE=<dir with desc/x/ddr/tiers/plan/y.hex> [+EXP=<dir with reads.hex>] [+PW= +PRR= +SEED= +PAR=
//       +PRV= +LMIN= +LMAX= +OUT= +CSV=<file>]      or      vvp tb_replay +STREAM=<Run-12 stream dir> [+PVU=]
//   planted RTL faults: iverilog -Ptb_replay.FAULT=<1..6>
`timescale 1ns/1ps
module tb_replay;
  import bs_ref_pkg::*;
  parameter int FAULT = 0;
  parameter int OUTP  = 16;                    // RTL outstanding-read limit (run with the same +OUT for the BFM check)
  localparam int MAXW = 1 << 19, MAXD = 4096, MAXE = 8192, MAXRD = 65536, MAXR = 8192, MAXU = 64, MAXT = 8;
  logic [127:0] mem [0:MAXW-1];
  `include "axi_rd_bfm.svh"
  logic clk = 0, rst_n = 0;
  always #2 clk = ~clk;                         // 250 MHz
  // ---------------- DUT
  logic        start = 0; logic [1:0] mode; logic [15:0] d_in, n_tiles, tiles_done = 0;
  logic [31:0] n0b, n1b, scb, st_start = 0, st_nreads = 0;
  logic        p_valid = 0, p_ready; logic [31:0] p_word = 0;
  logic [3:0]  d_arvalid, d_arready = 0, d_rvalid = 0, d_rready, d_rlast = 0, d_ovalid, d_oready = 0, d_ogend;
  logic [159:0] d_araddr; logic [31:0] d_arlen; logic [511:0] d_rdata = 0, d_odata;
  logic [7:0]  d_okind, d_opt; logic [47:0] d_ocol, d_otau; logic [15:0] d_obeat; logic [39:0] d_orow;
  logic        v_valid, v_ready = 0, d_done, d_err; logic [511:0] v_data; logic [31:0] pr_wait;
  bs_replay #(.FAULT(FAULT), .OUT(OUTP)) dut (
    .clk, .rst_n, .start, .mode, .d_in, .n_tiles, .n0_base(n0b), .n1_base(n1b), .sc_base(scb), .st_start, .st_nreads,
    .p_valid, .p_ready, .p_word, .p_empty(1'b0), .tiles_done,   // Run 23: p_empty tied (planner modelled)
    .arvalid(d_arvalid), .arready(d_arready), .araddr(d_araddr), .arlen(d_arlen),
    .rvalid(d_rvalid), .rready(d_rready), .rdata(d_rdata), .rlast(d_rlast),
    .o_valid(d_ovalid), .o_ready(d_oready), .o_kind(d_okind), .o_data(d_odata), .o_pt(d_opt), .o_col(d_ocol),
    .o_beat(d_obeat), .o_row(d_orow), .o_tau(d_otau), .o_gend(d_ogend),
    .v_valid, .v_ready, .v_data, .done(d_done), .err(d_err), .pr_wait);

  // ---------------- vectors
  logic [31:0] desc [0:7]; logic [7:0] xm [0:MAXD-1]; logic [3:0] etier [0:MAXD-1]; logic [31:0] eplan [0:MAXE-1];
  logic [47:0] ey [0:MAXR-1]; logic [95:0] erd [0:MAXRD-1]; logic [63:0] esr [0:MAXRD-1]; logic [511:0] efifo [0:4*MAXRD-1];
  int n_plan = 0, n_rd = 0, ng, nu = 0, err = 0, p_rr = 90, p_pw = 50, p_vu = 100, stream = 0;
  int rd_first [MAXRD];                         // 1 = first read of its unit
  int ustart [MAXU], uend_w [MAXU];             // first plan entry of unit u; cycle its group_end entry was written (-1 = not yet)
  int ufa [MAXT*MAXU], ufi [MAXT*MAXU], nuf = 0;   // first read of each unit: address (low 32 b), index in erd
  // per-slice tracking
  int sp [NP], last_ug [NP], iqb [NP][64], iqh [NP], iqt [NP], bb [NP], drain [NP];
  int claimed [MAXT][MAXU], udone [MAXT], tfin [MAXT];
  int acc0 [NP][16][64], acc1 [NP][16][64], sgn [NP][16][64], s8 [NP][1024];
  longint yacc [MAXR];
  longint beats = 0, stall_scale = 0, first_ar = -1, plan_done_cyc = -1, red_end = 0, sbeats [NP];
  int nv = 0, nar = 0, sk [NP], pw_i = 0, seed0;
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
      if (!rd_first[i]) begin err++; if (err < 6) $display("port %0d: read %0d (%h) is not the first of a unit", s, i, a); end
      t = erd[i][95:80]; u = erd[i][79:64]; ug = t * nu + u;
      if (claimed[t][u]) begin err++; if (err < 6) $display("unit t%0d u%0d claimed twice", t, u); end
      claimed[t][u] = 1;
      if (ug <= last_ug[s]) begin err++; if (err < 6) $display("port %0d: unit order %0d after %0d", s, ug, last_ug[s]); end
      last_ug[s] = ug;
      if (t == 0 && (uend_w[u] < 0)) begin err++; if (err < 6) $display("unit %0d read before its plan entries were written", u); end
    end else i = sp[s] + 1;
    if (i >= n_rd || ad(i) != a || erd[i][55:48] + 1 != len) begin
      err++; if (err < 6) $display("port %0d: read %h len %0d, expected #%0d %h len %0d", s, a, len, i, ad(i), erd[i][55:48] + 1);
    end
    sp[s] = erd[i][40] ? -1 : i;
    iqb[s][iqt[s] % 64] = i; iqt[s]++;
    end
  endtask

  task automatic group_end(int s, int t);
    for (int b = 0; b < 16; b++) for (int l = 0; l < 64; l++) begin
      int r; longint av, sv; r = 64 * b + l;
      av = (longint'(acc0[s][b][l]) <<< 4) + acc1[s][b][l]; sv = s8[s][r];
      yacc[t * 1024 + r] = yacc[t * 1024 + r] + sv * av;
      acc0[s][b][l] = 0; acc1[s][b][l] = 0; sgn[s][b][l] = 0;
    end
    drain[s] = 256; udone[t]++;
    if (udone[t] == nu) begin tfin[t] = cyc; red_end = ((red_end > cyc) ? red_end : cyc) + 256; end
  endtask

  task automatic consume(int s);
    int i, t, reg_, len, kind, pt, col, bt, row, ge; longint a, off;
    logic [127:0] w; w = d_odata[128*s +: 128];
    beats++; sbeats[s]++;
    if (iqh[s] == iqt[s]) begin err++; if (err < 6) $display("port %0d: beat with no read", s); i = 0; end
    else i = iqb[s][iqh[s] % 64]; a = ad(i) + 16 * bb[s]; t = erd[i][95:80]; reg_ = erd[i][57:56]; len = erd[i][55:48] + 1;
    ge = erd[i][40] && (bb[s] == len - 1);
    if (t > tiles_done + 1) begin err++; if (err < 6) $display("port %0d: beat of tile %0d with tiles_done %0d", s, t, tiles_done); end
    if (d_otau[12*s +: 12] != t || d_ogend[s] != ge) begin err++; if (err < 6) $display("port %0d read %0d beat %0d: tau %0d gend %0d exp %0d %0d", s, i, bb[s], d_otau[12*s +: 12], d_ogend[s], t, ge); end
    if (reg_ == 0) begin
      off = a - (n0b * 0 + scb + t * ng * 1024); col = off / 1024; row = off % 1024;
      if (d_okind[2*s +: 2] != 0 || d_ocol[12*s +: 12] != col || d_orow[10*s +: 10] != row) begin
        err++; if (err < 6) $display("port %0d SC beat: kind %0d g %0d row %0d exp g %0d row %0d", s, d_okind[2*s +: 2], d_ocol[12*s +: 12], d_orow[10*s +: 10], col, row); end
      for (int m = 0; m < 16; m++) s8[s][d_orow[10*s +: 10] + m] = w[8*m +: 8];
    end else begin
      int keep, x;
      off = a - (((reg_ == 1) ? n0b : n1b) + t * d_in * 512); col = off / 512; pt = (reg_ == 2) * 2 + (off % 512) / 256; bt = (off % 256) / 16;
      if (d_okind[2*s +: 2] != 1 || d_opt[2*s +: 2] != pt || d_ocol[12*s +: 12] != col || d_obeat[4*s +: 4] != bt) begin
        err++; if (err < 6) $display("port %0d op beat: kind %0d pt %0d col %0d beat %0d exp pt %0d col %0d beat %0d", s, d_okind[2*s +: 2], d_opt[2*s +: 2], d_ocol[12*s +: 12], d_obeat[4*s +: 4], pt, col, bt); end
      // lanes use the DUT's labels (so a label error also shows in y)
      col = d_ocol[12*s +: 12]; pt = d_opt[2*s +: 2]; bt = d_obeat[4*s +: 4];
      keep = (pt < 2) ? (etier[col] > 0 || desc[0][2]) : (etier[col] == 2);
      if (keep) begin
        x = $signed(xm[col]);
        for (int l = 0; l < 64; l++) begin
          int c, aid, so;
          lane(pt, w[2*l +: 2], x, sgn[s][bt][l], c, aid, so); sgn[s][bt][l] = so;
          if (aid) acc1[s][bt][l] += c; else acc0[s][bt][l] += c;
        end
      end
    end
    if (d_ogend[s]) group_end(s, d_otau[12*s +: 12]);
    bb[s]++; if (bb[s] == len) begin bb[s] = 0; iqh[s]++; end
  endtask

  integer fcsv;
  initial begin
    int limit, finished; longint prog, last_prog; prog = 0; last_prog = 0;
    bfm_args(); seed0 = seed; void'($value$plusargs("PRR=%d", p_rr)); void'($value$plusargs("PW=%d", p_pw)); void'($value$plusargs("PVU=%d", p_vu));
    for (int s = 0; s < NP; s++) begin iqh[s] = 0; iqt[s] = 0; sp[s] = -1; last_ug[s] = -1; bb[s] = 0; drain[s] = 0; sbeats[s] = 0; sk[s] = s;
      for (int b = 0; b < 16; b++) for (int l = 0; l < 64; l++) begin acc0[s][b][l] = 0; acc1[s][b][l] = 0; sgn[s][b][l] = 0; end end
    for (int t = 0; t < MAXT; t++) begin udone[t] = 0; tfin[t] = -1; for (int u = 0; u < MAXU; u++) claimed[t][u] = 0; end
    for (int r = 0; r < MAXR; r++) yacc[r] = 0;
    if ($value$plusargs("STREAM=%s", sdir)) begin
      stream = 1; cdir = sdir;
      $readmemh({sdir, "/desc.hex"}, desc); $readmemh({sdir, "/ddr.hex"}, mem); $readmemh({sdir, "/reads.hex"}, esr);
      $readmemh({sdir, "/vufifo.hex"}, efifo);
      mode = 2; st_nreads = desc[1]; st_start = desc[2]; d_in = 0; n_tiles = 0; n0b = 0; n1b = 0; scb = 0;
    end else begin
      if (!$value$plusargs("CASE=%s", cdir)) cdir = "../vectors/shift/syn_m1_d256";
      if (!$value$plusargs("EXP=%s", edir)) edir = cdir;
      $readmemh({cdir, "/desc.hex"}, desc); $readmemh({cdir, "/x.hex"}, xm); $readmemh({cdir, "/ddr.hex"}, mem);
      $readmemh({cdir, "/tiers.hex"}, etier); $readmemh({cdir, "/plan.hex"}, eplan); $readmemh({cdir, "/y.hex"}, ey);
      for (int i = 0; i < MAXRD; i++) erd[i] = 'x;
      $readmemh({edir, "/reads.hex"}, erd);
      mode = desc[0][1:0]; d_in = desc[1][15:0]; n_tiles = desc[1][31:16]; ng = d_in / 128; n0b = desc[2]; n1b = desc[3]; scb = desc[4];
      begin int stop, f; stop = 0; f = 1;
        for (int e = 0; e < MAXE; e++) if (!stop) begin n_plan++; if (eplan[e][6]) stop = 1; end
        for (int e = 0; e < n_plan; e++) begin if (f) begin ustart[nu] = e; uend_w[nu] = -1; end f = eplan[e][7]; if (f) nu++; end
      end
      for (int i = 0; i < MAXRD; i++) if (n_rd == i && erd[i][0] !== 1'bx) begin
        rd_first[i] = (i == 0) || erd[(i > 0) ? i-1 : 0][40]; if (rd_first[i]) begin ufa[nuf] = erd[i][31:0]; ufi[nuf] = i; nuf++; end n_rd++; end
    end
    void'($value$plusargs("CSV=%s", csv));
    repeat (3) @(negedge clk); rst_n = 1; @(negedge clk); start = 1; @(negedge clk); start = 0;
    bfm_reset(); limit = stream ? 40 * st_nreads * 16 + 20000 : 50 * n_rd * 16 + 100000; finished = 0;
    while (!finished && cyc < limit && cyc - last_prog < 20000) begin
      if (beats + nar + nv != prog) begin prog = beats + nar + nv; last_prog = cyc; end
      // ---- at the negedge: drive the planner write, BFM, consumer readies
      p_valid = !stream && (pw_i < n_plan) && (rnd100() < p_pw); p_word = eplan[pw_i];
      for (int s = 0; s < NP; s++) begin arvalid[s] = d_arvalid[s]; araddr[s] = d_araddr[40*s +: 40]; arlen[s] = d_arlen[8*s +: 8]; end
      bfm_drive();
      for (int s = 0; s < NP; s++) begin
        d_arready[s] = arready[s]; d_rvalid[s] = rvalid[s]; d_rdata[128*s +: 128] = rdata[s]; d_rlast[s] = rlast[s];
        d_oready[s] = (rnd100() < p_rr) && !(d_ovalid[s] && d_ogend[s] && drain[s] > 0);
        if (d_ovalid[s] && d_ogend[s] && drain[s] > 0) stall_scale++;
      end
      v_ready = (rnd100() < p_vu);
      #0.5;
      for (int s = 0; s < NP; s++) rready[s] = d_rready[s];
      // ---- handshakes that happen at the coming posedge
      if (p_valid) begin
        if (eplan[pw_i][7]) begin int fd; fd = 0; for (int u = 0; u < nu; u++) if (!fd && uend_w[u] < 0) begin uend_w[u] = cyc; fd = 1; end end
        pw_i++; if (pw_i == n_plan) plan_done_cyc = cyc;
      end
      for (int s = 0; s < NP; s++) if (d_arvalid[s] && d_arready[s]) check_ar(s, d_araddr[40*s +: 40], d_arlen[8*s +: 8] + 1);
      for (int s = 0; s < NP; s++) if (d_ovalid[s] && d_oready[s]) consume(s);
      if (v_valid && v_ready) begin
        if (v_data !== efifo[nv]) begin err++; if (err < 6) $display("VU word %0d mismatch", nv); end
        nv++;
      end
      @(posedge clk);
      bfm_update();
      for (int s = 0; s < NP; s++) if (drain[s] > 0) drain[s]--;
      if (!stream && tiles_done < n_tiles && udone[tiles_done] == nu && cyc + 1 >= red_end) tiles_done = tiles_done + 1;
      cyc++;
      if (stream) finished = (nv == 4 * st_nreads) && d_done;
      else finished = d_done && (tiles_done == n_tiles) && (nar == n_rd);
      @(negedge clk);
    end
    if (!finished) begin
      for (int s = 0; s < NP; s++) $display("  slice %0d: agu st %0d outst %0d req %0d sp %0d iq %0d drain %0d ovalid %0d gend %0d", s,
        (s==0)?dut.g_slice[0].u_agu.st:(s==1)?dut.g_slice[1].u_agu.st:(s==2)?dut.g_slice[2].u_agu.st:dut.g_slice[3].u_agu.st,
        (s==0)?dut.g_slice[0].u_agu.outst:(s==1)?dut.g_slice[1].u_agu.outst:(s==2)?dut.g_slice[2].u_agu.outst:dut.g_slice[3].u_agu.outst,
        dut.dreq[s], sp[s], iqt[s]-iqh[s], drain[s], d_ovalid[s], d_ogend[s]);
      $display("  disp cu %0d nu %0d ctau %0d pdone %0d tiles_done %0d udone0 %0d udone1 %0d nu_tb %0d", dut.u_disp.cu, dut.u_disp.nu, dut.u_disp.ctau, dut.u_disp.pdone, tiles_done, udone[0], udone[1], nu);
    end
    if (!finished) begin err++; $display("TIMEOUT at cycle %0d (reads %0d/%0d, VU words %0d, tiles_done %0d)", cyc, nar, n_rd, nv, tiles_done); end
    if (d_err) begin err++; $display("router error flag set"); end
    if (!stream) begin
      for (int t = 0; t < n_tiles; t++) for (int u = 0; u < nu; u++) if (!claimed[t][u]) begin err++; if (err < 8) $display("unit t%0d u%0d never claimed", t, u); end
      for (int r = 0; r < n_tiles * 1024; r++) if (yacc[r] != $signed(ey[r])) begin err++; if (err < 8) $display("y[%0d] = %0d exp %0d", r, yacc[r], $signed(ey[r])); end
    end
    err += bfm_err;
    $display("tb_replay %s FAULT %0d seed %0d PW %0d PRR %0d LAT %0d-%0d OUT %0d: %0d reads, %0d beats, %0d cycles, util %0d %%, first_ar %0d, plan_done %0d, pr_wait %0d, stall_scale %0d, slice beats %0d/%0d/%0d/%0d, %0d mismatches -> %s",
             cdir, FAULT, seed0, p_pw, p_rr, lmin, lmax, max_out, nar, stream ? 16 * nar : beats, cyc,
             stream ? (100 * nv) / cyc : (100 * beats) / (4 * cyc), first_ar, plan_done_cyc, pr_wait, stall_scale,
             sbeats[0], sbeats[1], sbeats[2], sbeats[3], err, err ? "FAIL" : "PASS");
    if (csv != "") begin
      fcsv = $fopen(csv, "a");
      $fwrite(fcsv, "%s,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%s\n", cdir, FAULT, seed0, p_pw, p_rr, lmin, lmax,
              nar, stream ? 16 * nar : beats, cyc, first_ar, plan_done_cyc, pr_wait, stall_scale, sbeats[0], sbeats[1], sbeats[2], sbeats[3],
              err ? "FAIL" : "PASS");
      $fclose(fcsv);
    end
    $finish;
  end
endmodule
