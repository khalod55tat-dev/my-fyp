// tb_head48.sv -- rtl/sf/bsf_head (word-cluster LM head) against model/golden/bitsieve_sf.py: the chosen tiles, every read beat, every y value of every token.
// AXI: S ports with random ARREADY / RVALID and latency; checks burst length, 4 KB rule and the 16-read limit.
// +CASE=<dir> [+SEED=] [+PAR= % ARREADY] [+PRV= % RVALID] [+LMIN= +LMAX= cycles] [+PY= % y_ready] [+TWICE] (same job again without reset)
`timescale 1ns/1ps
module tb_head48 #(parameter int K = 4, parameter int XB = 9, parameter int FR = 0, parameter int FS = 0);
  localparam int S = 4, MEMW = 1 << 24, QD = 32;
  logic clk = 0, rst_n = 0, start = 0; always #2 clk = ~clk;
  logic [127:0] mem [0:MEMW-1]; logic [31:0] cfg [0:23]; logic [11:0] flg [0:4095]; logic f_clr = 0, f_we = 0, f_next = 0, f_busy; logic [10:0] f_tile = 0; logic [4*K*XB-1:0] xm [0:1023]; logic [35:0] ey [0:(1<<18)-1]; logic [11:0] sel [0:511]; int slot [512], rank [4096], nl, t_job2, t_list, y_first; logic l_valid; logic [11:0] l_tile;
  logic x_valid = 0, x_ready, y_valid, y_ready = 0, busy, done, err; logic [4*K*XB-1:0] x_data = '0;
  logic [S-1:0] arvalid, arready = 0, rvalid = 0, rready, rlast = 0; logic [S*40-1:0] araddr; logic [S*8-1:0] arlen; logic [S*128-1:0] rdata = 0;
  logic [15:0] y_tau; logic [9:0] y_row; logic [K*144-1:0] y_data;
  bsf_head #(.K(K), .XB(XB), .FR(FR), .FS(FS)) dut (.clk, .rst_n, .start, .d_in(cfg[0][12:0]), .used(cfg[1][K-1:0]), .w(cfg[2][8*K-1:0]), .n_cl(cfg[3][11:0]), .p_max(cfg[4][11:0]), .c_sh(cfg[19][3:0]), .c_bmax(cfg[20][4:0]),
    .f_clr, .f_we, .f_next, .f_tile, .f_bon(cfg[21][5:0]), .f_busy, .p_tiles(cfg[5][15:0]), .p_hs(cfg[6][1:0]), .p_n0(cfg[7]), .p_n1(cfg[8]), .p_sc(cfg[9]), .hs(cfg[10][1:0]), .budget(cfg[11][14:0]), .n0_base(cfg[12]), .n1_base(cfg[13]), .sc_base(cfg[14]),
    .x_valid, .x_ready, .x_data, .arvalid, .arready, .araddr, .arlen, .rvalid, .rready, .rdata, .rlast, .l_valid, .l_tile, .y_valid, .y_ready, .y_tau, .y_row, .y_data, .busy, .done, .err);
  int qa [S][QD], qn [S][QD], qt [S][QD], hd [S], tl [S], bt [S];
  int cyc, bad, np, nb, nr, ny, seed, par, prv, lmin, lmax, py, xi, first_ar, jobs, t_done, idle_beats; string dir;
  function automatic int rnd(input int n); rnd = int'($unsigned($random(seed)) % n); endfunction
  function automatic int arg(input string f, input int d); int v; arg = $value$plusargs(f, v) ? v : d; endfunction
  task fail(input string m); begin bad++; if (bad < 8) $display("cycle %0d: %s", cyc, m); end endtask

  task job; int h, limit, nw; begin
    h = 1024 >> cfg[10]; nl = 0; t_job2 = -1; t_list = -1; y_first = -1; np = cfg[18]; for (int i = 0; i < 4096; i++) rank[i] = -1; for (int i = 0; i < np; i++) rank[sel[i]] = i; nb = 0; nr = 0; ny = 0; xi = 0; first_ar = -1; t_done = -1; nw = cfg[0] / 2; limit = 200000 + 40 * int'(cfg[15]);
    for (int s = 0; s < S; s++) begin hd[s] = 0; tl[s] = 0; bt[s] = 0; end
    while (f_busy) @(negedge clk);
    f_next = 1; f_we = (cfg[23] != 0); for (int i = 0; i < cfg[23]; i++) begin f_tile = flg[cfg[22] + i][10:0]; @(negedge clk); end f_we = 0;
    @(negedge clk); start = 1; @(negedge clk); start = 0; cyc = 0;
    while (t_done < 0 && cyc < limit) begin
      x_valid = (xi < nw); x_data = xm[xi % (nw / 2)]; y_ready = (rnd(100) < py);
      for (int s = 0; s < S; s++) begin
        arready[s] = (rnd(100) < par) && (tl[s] - hd[s] < QD);
        if (!rvalid[s] && hd[s] != tl[s] && qt[s][hd[s] % QD] <= cyc && rnd(100) < prv) begin
          rvalid[s] = 1; rdata[128*s +: 128] = mem[qa[s][hd[s] % QD] + bt[s]]; rlast[s] = (bt[s] == qn[s][hd[s] % QD] - 1); end
      end
      #1;
      if (dut.st == 3) t_job2 = cyc;
      if (l_valid) begin if (nl < np) slot[nl] = l_tile; if (rank[l_tile] < 0) fail($sformatf("tile %0d is not in the golden list", l_tile)); nl++; t_list = cyc; end
      if (y_valid && y_ready) begin
        for (int m = 0; m < 4; m++) for (int k = 0; k < K; k++) begin int r; if (y_first < 0) y_first = cyc; r = rank[slot[int'(y_tau)]] * h + int'(y_row) + 16 * m;
          if (y_data[144*k + 36*m +: 36] !== ey[r*K + k] || r < 0) fail($sformatf("y token %0d row %0d = %h exp %h", k, r, y_data[144*k + 36*m +: 36], ey[r*K + k])); ny++; end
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
    while (f_busy) @(negedge clk);
    for (int i = 0; i < 512; i++) if (dut.u_s.fp[i] !== 4'd0) begin fail("a flag of this pass is still set"); break; end
    if (t_done < 0) fail("timeout"); if (err) fail("engine error flag");
    if (nl != np) fail($sformatf("%0d tiles listed, expected %0d", nl, np)); if (nb != cfg[15] || nr != cfg[16]) fail($sformatf("%0d beats %0d reads, expected %0d %0d", nb, nr, cfg[15], cfg[16]));
    if (ny != np * h * K) fail($sformatf("%0d y values, expected %0d", ny, np * h * K));
  end endtask
  initial begin
    void'($value$plusargs("CASE=%s", dir)); seed = arg("SEED=%d", 1); par = arg("PAR=%d", 100); prv = arg("PRV=%d", 100); lmin = arg("LMIN=%d", 60); lmax = arg("LMAX=%d", 90); py = arg("PY=%d", 100);
    $readmemh({dir, "/cfg.hex"}, cfg); $readmemh({dir, "/x.hex"}, xm); $readmemh({dir, "/ddr.hex"}, mem); $readmemh({dir, "/sel.hex"}, sel); $readmemh({dir, "/flag.hex"}, flg); $readmemh({dir, "/y.hex"}, ey);
    repeat (4) @(negedge clk); rst_n = 1; bad = 0; @(negedge clk); while (f_busy) @(negedge clk);
    f_we = 1; for (int i = 0; i < 400; i++) begin f_next = i[0]; f_tile = 11'(rnd(int'(cfg[3]))); @(negedge clk); end f_we = 0;      // flags of an older text, then cleared
    f_clr = 1; @(negedge clk); f_clr = 0; while (f_busy) @(negedge clk);
    f_next = 0; f_we = 1; for (int i = 0; i < cfg[22]; i++) begin f_tile = flg[i][10:0]; @(negedge clk); end f_we = 0; jobs = $test$plusargs("TWICE") ? 2 : 1;
    for (int j = 0; j < jobs; j++) job();
    $display("tb_head48 K %0d faults %0d/%0d %s: %0d cycles, job 2 at %0d, list complete %0d, first y %0d, %0d beats, %0d y values, %0d errors -> %s", K, FR, FS, dir, t_done, t_job2, t_list, y_first, nb, ny, bad, (bad == 0) ? "PASS" : "FAIL"); $finish;
  end
endmodule
