// Full-chain engine check for one vector case: front-end -> planner -> AGU (4 KB split) -> router -> 64 lanes ->
// group-end drain (acc0<<4 + acc1) * s8 -> per-slice partial y -> tile-end reduce.  Usage: vvp tb_engine +CASE=<dir>
`timescale 1ns/1ps
module tb_engine;
  import bs_ref_pkg::*;
  localparam int MAXW = 262144, MAXD = 4096, MAXE = 8192, MAXA = 65536, MAXR = 8192;
  logic [31:0]  desc [0:7];
  logic [7:0]   xm   [0:MAXD-1];
  logic [127:0] mem  [0:MAXW-1];
  logic [15:0]  ehist [0:14];
  logic [15:0]  escan [0:3];
  logic [3:0]   etier [0:MAXD-1];
  logic [31:0]  eplan [0:MAXE-1];
  logic [63:0]  eagu  [0:MAXA-1];
  logic [39:0]  eacc  [0:32*1024-1];
  logic [47:0]  eyp   [0:4*1024-1];
  logic [47:0]  ey    [0:MAXR-1];
  int tiers [MAXD];
  int p_reg [MAXE], p_sc [MAXE], p_nc [MAXE], p_ge [MAXE], p_la [MAXE];
  int H [15];
  int np = 0, err = 0;
  int mode, promo, theta, d_in, n_tiles, ng, N0b, N1b, SCb, Nh, Na;
  longint ypart [4][1024];
  int acc0 [16][64], acc1 [16][64], sgn [16][64], s8 [1024];
  longint beats = 0, txns = 0;

  task automatic push(input int reg_, input int sc, input int nc);
    p_reg[np] = reg_; p_sc[np] = sc; p_nc[np] = nc; p_ge[np] = 0; p_la[np] = 0; np++;
  endtask

  task automatic scan(input int N, output int bfull, output int r);
    int cum, stop; cum = 0; bfull = 15; stop = 0;
    for (int b = 14; b >= 0; b--) begin
      if (!stop) begin
        if (cum + H[b] <= N) begin cum += H[b]; bfull = b; end else stop = 1;
      end
    end
    r = N - cum;
  endtask

  task automatic runs(input int g, input int reg_, input int need_hi, input int th);
    int j, s, have, rs, re;
    j = 0; have = 0;
    while (j < 128) begin
      if (!(need_hi ? tiers[g*128+j] == 2 : tiers[g*128+j] > 0)) j++;
      else begin
        s = j;
        while (j < 128 && (need_hi ? tiers[g*128+j] == 2 : tiers[g*128+j] > 0)) j++;
        if (have && s - re <= th) re = j;
        else begin if (have) push(reg_, g*128 + rs, re - rs); rs = s; re = j; have = 1; end
      end
    end
    if (have) push(reg_, g*128 + rs, re - rs);
  endtask

  initial begin
    string dir;
    int bh, rh, ba, ra, ah, aa, ai, ui, grp0;
    if (!$value$plusargs("CASE=%s", dir)) dir = "../vectors/syn_m1_d256";
    $readmemh({dir, "/desc.hex"}, desc);   $readmemh({dir, "/x.hex"}, xm);
    $readmemh({dir, "/ddr.hex"}, mem);     $readmemh({dir, "/fe_hist.hex"}, ehist);
    $readmemh({dir, "/fe_scan.hex"}, escan); $readmemh({dir, "/tiers.hex"}, etier);
    $readmemh({dir, "/plan.hex"}, eplan);  $readmemh({dir, "/agu.hex"}, eagu);
    $readmemh({dir, "/acc_t0.hex"}, eacc); $readmemh({dir, "/ypart_t0.hex"}, eyp);
    $readmemh({dir, "/y.hex"}, ey);
    mode = desc[0][1:0]; promo = desc[0][2]; theta = desc[0][5:3];
    d_in = desc[1][15:0]; n_tiles = desc[1][31:16]; ng = d_in / 128;
    N0b = desc[2]; N1b = desc[3]; SCb = desc[4]; Nh = desc[7][12:0]; Na = desc[7][28:16];
    // ---------------- front-end
    for (int b = 0; b < 15; b++) H[b] = 0;
    for (int j = 0; j < d_in; j++) H[lod_bin(abs8(xm[j]))]++;
    for (int b = 0; b < 15; b++) if (H[b] != ehist[b]) err++;
    scan(Nh, bh, rh); scan(Na, ba, ra);
    if (mode != 3 && (bh != escan[0] || rh != escan[1] || ba != escan[2] || ra != escan[3])) begin err++; $display("scan mismatch"); end
    ah = rh; aa = ra;
    for (int j = 0; j < d_in; j++) begin
      int bn, hi, an; bn = lod_bin(abs8(xm[j]));
      hi = (bn >= bh); if (!hi && bn == bh - 1 && ah > 0) begin hi = 1; ah--; end
      an = (bn >= ba); if (!an && bn == ba - 1 && aa > 0) begin an = 1; aa--; end
      tiers[j] = (mode == 3) ? 1 : (mode == 0) ? (an ? 1 : 0) : (hi ? 2 : (an ? 1 : 0));
      if (tiers[j] != etier[j]) err++;
    end
    // ---------------- planner + coalescer
    for (int g = 0; g < ng; g++) begin
      int any, first; any = 0; first = np;
      for (int j = 0; j < 128; j++) if (tiers[g*128+j] > 0) any = 1;
      if (any) push(0, g, 0);
      runs(g, 1, 0, theta);
      if (mode == 1) runs(g, 2, 1, 0);
      if (np > first) p_ge[np-1] = 1;
    end
    if (np) p_la[np-1] = 1;
    for (int e = 0; e < np; e++) begin
      logic [31:0] w; w = {p_reg[e][1:0], p_sc[e][11:0], p_nc[e][7:0], 2'b11, p_ge[e][0], p_la[e][0], 6'b0};
      if (w !== eplan[e]) begin err++; if (err < 5) $display("plan %0d: %h exp %h", e, w, eplan[e]); end
    end
    // ---------------- replay: AGU + router + lanes + drain + reduce
    ai = 0;
    for (int tau = 0; tau < n_tiles; tau++) begin
      for (int s = 0; s < 4; s++) for (int i = 0; i < 1024; i++) ypart[s][i] = 0;
      ui = 0; grp0 = 0;
      for (int e0 = 0; e0 < np; ) begin                       // one unit = one scale group
        int e1, sl, g; e1 = e0; while (!p_ge[e1]) e1++;
        sl = eagu[ai][63:62]; g = p_sc[e0];
        for (int b = 0; b < 16; b++) for (int l = 0; l < 64; l++) begin acc0[b][l] = 0; acc1[b][l] = 0; sgn[b][l] = 0; end
        for (int e = e0; e <= e1; e++) begin
          longint a; int n;
          if (p_reg[e] == 0) begin a = SCb + tau*ng*1024 + p_sc[e]*1024; n = 1024; end
          else begin a = ((p_reg[e] == 1) ? N0b : N1b) + tau*d_in*512 + p_sc[e]*512; n = p_nc[e]*512; end
          while (n > 0) begin
            int k, nb; longint exp_a;
            k = 4096 - (a % 4096); if (k > n) k = n; nb = k / 16;
            exp_a = eagu[ai][39:0];
            if (exp_a != a || eagu[ai][47:40] != nb - 1 || eagu[ai][49:48] != p_reg[e] || eagu[ai][61:50] != tau || eagu[ai][63:62] != sl) begin
              err++; if (err < 5) $display("agu %0d: addr %h len %0d exp %h", ai, a, nb, eagu[ai]); end
            ai++; txns++;
            for (int q = 0; q < nb; q++) begin
              logic [127:0] w; longint ad; w = mem[(a >> 4) + q]; ad = a + 16*q; beats++;
              if (p_reg[e] == 0) begin
                int off; off = ad - (SCb + tau*ng*1024);
                for (int m = 0; m < 16; m++) s8[(off % 1024) + m] = w[8*m +: 8];
              end else begin
                int off, j, pl, b, keep, pt, x;
                off = ad - (((p_reg[e] == 1) ? N0b : N1b) + tau*d_in*512);
                j = off / 512; pl = (off % 512) / 256; b = (off % 256) / 16;
                keep = (p_reg[e] == 1) ? (tiers[j] > 0 || promo) : (tiers[j] == 2);
                if (keep) begin
                  pt = (p_reg[e] == 1) ? pl : 2 + pl; x = $signed(xm[j]);
                  for (int l = 0; l < 64; l++) begin
                    int c, aid, so;
                    lane(pt, w[2*l +: 2], x, sgn[b][l], c, aid, so);
                    sgn[b][l] = so;
                    if (aid) acc1[b][l] += c; else acc0[b][l] += c;
                  end
                end
              end
              a = a; // keep a as burst start
            end
            a += k; n -= k;
          end
        end
        // group end: bank swap + drain
        for (int b = 0; b < 16; b++) for (int l = 0; l < 64; l++) begin
          int i; longint av; i = 64*b + l;
          if (tau == 0) begin
            if ($signed(eacc[ui*1024+i][39:20]) != acc0[b][l] || $signed(eacc[ui*1024+i][19:0]) != acc1[b][l]) begin
              err++; if (err < 5) $display("acc g%0d row %0d: %0d %0d exp %h", g, i, acc0[b][l], acc1[b][l], eacc[ui*1024+i]); end
          end
          av = (longint'(acc0[b][l]) <<< 4) + acc1[b][l];
          ypart[sl][i] += longint'(s8[i]) * av;
        end
        ui++; e0 = e1 + 1;
      end
      for (int i = 0; i < 1024; i++) begin
        longint y; y = ypart[0][i] + ypart[1][i] + ypart[2][i] + ypart[3][i];
        if (tau == 0) for (int s = 0; s < 4; s++) if (ypart[s][i] != $signed(eyp[s*1024+i])) err++;
        if (y != $signed(ey[tau*1024+i])) begin err++; if (err < 5) $display("y[%0d] = %0d exp %0d", tau*1024+i, y, $signed(ey[tau*1024+i])); end
      end
    end
    $display("tb_engine %s: mode M%0d d_in %0d tiles %0d plan %0d entries, %0d AXI reads, %0d beats, %0d mismatches -> %s",
             dir, mode, d_in, n_tiles, np, txns, beats, err, err ? "FAIL" : "PASS");
    $finish;
  end
endmodule
