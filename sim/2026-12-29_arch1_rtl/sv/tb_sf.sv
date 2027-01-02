// tb_sf.sv -- rtl/sf/bsf_engine against model/golden/bitsieve_sf.py: every plan word, every read beat, every y value of every token.
// AXI: S ports with random ARREADY / RVALID and latency; checks burst length, 4 KB rule and the 16-read limit.
// +CASE=<dir> [+SEED=] [+PAR= % ARREADY] [+PRV= % RVALID] [+LMIN= +LMAX= cycles] [+PY= % y_ready] [+TWICE] (same job again without reset)
`timescale 1ns/1ps
module tb_sf #(parameter int K = 4, parameter int XB = 9, parameter int LDSP = 0, parameter int FF = 0, parameter int FP = 0, parameter int FL = 0);
  localparam int S = 4, MEMW = 1 << 20, QD = 32;
  logic clk = 0, rst_n = 0, start = 0; always #2 clk = ~clk;
  logic [127:0] mem [0:MEMW-1]; logic [31:0] cfg [0:13], eplan [0:8191]; logic [4*K*XB-1:0] xm [0:1023]; logic [35:0] ey [0:8*8192-1];
  logic x_valid = 0, x_ready, y_valid, y_ready = 0, busy, done, err; logic [4*K*XB-1:0] x_data = '0;
  logic [S-1:0] arvalid, arready = 0, rvalid = 0, rready, rlast = 0; logic [S*40-1:0] araddr; logic [S*8-1:0] arlen; logic [S*128-1:0] rdata = 0;
  logic [15:0] y_tau; logic [9:0] y_row; logic [K*144-1:0] y_data;
  bsf_engine #(.K(K), .XB(XB), .LDSP(LDSP), .FF(FF), .FP(FP), .FL(FL)) dut (.clk, .rst_n, .start, .d_in(cfg[0][12:0]), .n_tiles(cfg[1][15:0]), .hs(cfg[2][1:0]), .budget(cfg[3][14:0]),
    .n0_base(cfg[4]), .n1_base(cfg[5]), .sc_base(cfg[6]), .x_sh(cfg[12][2*K-1:0]), .dense(cfg[13][0]), .st2(cfg[13][1]), .x_valid, .x_ready, .x_data, .arvalid, .arready, .araddr, .arlen, .rvalid, .rready, .rdata, .rlast,
    .y_valid, .y_ready, .y_tau, .y_row, .y_data, .busy, .done, .err);
  int qa [S][QD], qn [S][QD], qt [S][QD], hd [S], tl [S], bt [S];
  int cyc, bad, np, nb, nr, ny, seed, par, prv, lmin, lmax, py, xi, first_ar, jobs, t_done, idle_beats; string dir;
  function automatic int rnd(input int n); rnd = int'($unsigned($random(seed)) % n); endfunction
  function automatic int arg(input string f, input int d); int v; arg = $value$plusargs(f, v) ? v : d; endfunction
  task fail(input string m); begin bad++; if (bad < 8) $display("cycle %0d: %s", cyc, m); end endtask

  task job; int h, limit, nw; begin
    h = 1024 >> cfg[2]; np = 0; nb = 0; nr = 0; ny = 0; xi = 0; first_ar = -1; t_done = -1; nw = cfg[0] / 4; limit = 200000 + 40 * int'(cfg[8]);
    for (int s = 0; s < S; s++) begin hd[s] = 0; tl[s] = 0; bt[s] = 0; end
    @(negedge clk); start = 1; @(negedge clk); start = 0; cyc = 0;
    while (t_done < 0 && cyc < limit) begin
      x_valid = (xi < nw); x_data = xm[(xi < nw) ? xi : 0]; y_ready = (rnd(100) < py);
      for (int s = 0; s < S; s++) begin
        arready[s] = (rnd(100) < par) && (tl[s] - hd[s] < QD);
        if (!rvalid[s] && hd[s] != tl[s] && qt[s][hd[s] % QD] <= cyc && rnd(100) < prv) begin
          rvalid[s] = 1; rdata[128*s +: 128] = mem[qa[s][hd[s] % QD] + bt[s]]; rlast[s] = (bt[s] == qn[s][hd[s] % QD] - 1); end
      end
      #1;
      if (dut.p_valid && dut.p_ready) begin if (dut.p_word !== eplan[np]) fail($sformatf("plan %0d = %h exp %h", np, dut.p_word, eplan[np])); np++; end
      if (y_valid && y_ready) begin
        for (int m = 0; m < 4; m++) for (int k = 0; k < K; k++) begin int r; r = int'(y_tau) * h + int'(y_row) + 16 * m;
          if (y_data[144*k + 36*m +: 36] !== ey[r*K + k]) fail($sformatf("y token %0d row %0d = %h exp %h", k, r, y_data[144*k + 36*m +: 36], ey[r*K + k])); ny++; end
      end
      if (x_valid && x_ready) xi++;
      for (int s = 0; s < S; s++) begin
        if (arvalid[s] && arready[s]) begin int a, n; a = araddr[40*s +: 32]; n = arlen[8*s +: 8] + 1; nr++; if (first_ar < 0) first_ar = cyc;
          if (n > 16 || (a % 4096) + 16 * n > 4096 || a % 16 != 0) fail("AXI burst rule"); if (tl[s] - hd[s] >= 16) fail("more than 16 reads open");
          qa[s][tl[s] % QD] = a >> 4; qn[s][tl[s] % QD] = n; qt[s][tl[s] % QD] = cyc + lmin + rnd(lmax - lmin + 1); tl[s]++; end
      end
      if (done) t_done = cyc;
      begin logic [S-1:0] rf; rf = rvalid & rready;
        @(negedge clk);
        for (int s = 0; s < S; s++) if (rf[s]) begin nb++; rvalid[s] = 0; if (rlast[s]) begin hd[s]++; bt[s] = 0; end else bt[s]++; end
      end
      cyc++;
    end
    if (t_done < 0) fail("timeout"); if (err) fail("engine error flag");
    if (np != cfg[7]) fail($sformatf("%0d plan entries, expected %0d", np, cfg[7])); if (nb != cfg[8] || nr != cfg[9]) fail($sformatf("%0d beats %0d reads, expected %0d %0d", nb, nr, cfg[8], cfg[9]));
    if (ny != cfg[1] * h * K) fail($sformatf("%0d y values, expected %0d", ny, cfg[1] * h * K));
  end endtask
  initial begin
    void'($value$plusargs("CASE=%s", dir)); seed = arg("SEED=%d", 1); par = arg("PAR=%d", 100); prv = arg("PRV=%d", 100); lmin = arg("LMIN=%d", 60); lmax = arg("LMAX=%d", 90); py = arg("PY=%d", 100);
    cfg[12] = 0; cfg[13] = 0; $readmemh({dir, "/cfg.hex"}, cfg); $readmemh({dir, "/x.hex"}, xm); $readmemh({dir, "/ddr.hex"}, mem); if (cfg[7] != 0) $readmemh({dir, "/plan.hex"}, eplan); $readmemh({dir, "/y.hex"}, ey);
    repeat (4) @(negedge clk); rst_n = 1; bad = 0; jobs = $test$plusargs("TWICE") ? 2 : 1;
    for (int j = 0; j < jobs; j++) job();
    $display("tb_sf K %0d LDSP %0d faults %0d/%0d/%0d %s: %0d cycles, first read %0d, %0d beats, %0d y values, %0d errors -> %s", K, LDSP, FF, FP, FL, dir, t_done, first_ar, nb, ny, bad, (bad == 0) ? "PASS" : "FAIL"); $finish;
  end
endmodule
