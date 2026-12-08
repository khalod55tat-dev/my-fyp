// Run 12: clocked 4-slice read path under randomised AXI back-pressure.
// Replays one Run-8 full-chain vector case through 4 HP-port AXI masters (16-beat reads, <= OUT outstanding, A3 §6.3)
// against the randomised read-slave BFM (axi_rd_bfm.svh): random ARREADY, random latency, random RVALID gaps, random
// RREADY from the lanes, and the STALL_SCALE rule (a group may not end while the slice's previous drain (256 cycles) runs).
// Slices follow the golden dispatcher's assignment (forced-assignment mode, FORMAT.md). Checks: issued reads = golden
// agu16() list (axi16.hex), in-order beats per port, RLAST position, BFM protocol checks, group-end accumulators (tile 0),
// per-slice partial y (tile 0), reduced y (all tiles). Usage: vvp tb_engine_axi +CASE=<run8 case dir> +AX=<axi16 dir>
//   [+SEED= +PAR= +PRV= +PRR= +LMIN= +LMAX= +OUT= +FAULT=]
`timescale 1ns/1ps
module tb_engine_axi;
  import bs_ref_pkg::*;
  localparam int MAXW = 262144, MAXD = 4096, MAXE = 8192, MAXA = 65536, MAXR = 8192, MAXRD = 32768, RL = 16384;
  logic [127:0] mem [0:MAXW-1];
  `include "axi_rd_bfm.svh"
  logic [31:0]  desc [0:7];
  logic [7:0]   xm   [0:MAXD-1];
  logic [3:0]   etier [0:MAXD-1];
  logic [31:0]  eplan [0:MAXE-1];
  logic [63:0]  eagu  [0:MAXA-1];
  logic [63:0]  eax   [0:MAXRD-1];
  logic [39:0]  eacc  [0:32*1024-1];
  logic [47:0]  eyp   [0:4*1024-1];
  logic [47:0]  ey    [0:MAXR-1];
  int p_rr = 90, seed0;
  string cname;
  int mode, d_in, n_tiles, ng, N0b, N1b, SCb, np_ = 0, err = 0;
  int p_reg [MAXE], p_sc [MAXE], p_nc [MAXE], p_ge [MAXE];
  // per-slice read lists
  longint rl_addr [NP][RL];
  int rl_nb [NP][RL], rl_reg [NP][RL], rl_tau [NP][RL], rl_ui [NP][RL], rl_end [NP][RL], n_rl [NP];
  int ptr_ar [NP], ptr_rd [NP], bir [NP], drain [NP];
  int acc0 [NP][16][64], acc1 [NP][16][64], sgn [NP][16][64], s8 [NP][1024];
  longint ypart [NP][8][1024];
  longint beats = 0, stall_scale = 0, busy_port [NP];

  function automatic int tier(int j); return etier[j]; endfunction

  task automatic consume(input int s, input logic [127:0] w);
    int k, tau; longint ad; k = ptr_rd[s]; tau = rl_tau[s][k]; ad = rl_addr[s][k] + 16 * bir[s]; beats++;
    if (rl_reg[s][k] == 0) begin
      int off; off = ad - (SCb + tau * ng * 1024);
      for (int m = 0; m < 16; m++) s8[s][(off % 1024) + m] = w[8*m +: 8];
    end else begin
      int off, j, pl, b, keep, pt, x;
      off = ad - (((rl_reg[s][k] == 1) ? N0b : N1b) + tau * d_in * 512);
      j = off / 512; pl = (off % 512) / 256; b = (off % 256) / 16;
      keep = (rl_reg[s][k] == 1) ? (tier(j) > 0 || desc[0][2]) : (tier(j) == 2);
      if (keep) begin
        pt = (rl_reg[s][k] == 1) ? pl : 2 + pl; x = $signed(xm[j]);
        for (int l = 0; l < 64; l++) begin
          int c, aid, so;
          lane(pt, w[2*l +: 2], x, sgn[s][b][l], c, aid, so); sgn[s][b][l] = so;
          if (aid) acc1[s][b][l] += c; else acc0[s][b][l] += c;
        end
      end
    end
  endtask

  task automatic group_end(input int s);
    int k, tau, ui; k = ptr_rd[s]; tau = rl_tau[s][k]; ui = rl_ui[s][k];
    for (int b = 0; b < 16; b++) for (int l = 0; l < 64; l++) begin
      int i; longint av; i = 64*b + l;
      if (tau == 0 && ($signed(eacc[ui*1024+i][39:20]) != acc0[s][b][l] || $signed(eacc[ui*1024+i][19:0]) != acc1[s][b][l])) begin
        err++; if (err < 5) $display("acc unit %0d row %0d mismatch", ui, i); end
      av = (longint'(acc0[s][b][l]) <<< 4) + acc1[s][b][l];
      ypart[s][tau][i] += longint'(s8[s][i]) * av;
      acc0[s][b][l] = 0; acc1[s][b][l] = 0; sgn[s][b][l] = 0;
    end
    drain[s] = 256;
  endtask

  initial begin
    string dir, axd; int ai, xi, done, limit;
    if (!$value$plusargs("CASE=%s", dir)) dir = "../../2026-12-06_run8_golden_vectors/vectors/syn_m1_d256";
    if (!$value$plusargs("AX=%s", axd)) axd = "../vectors/engine_axi16/syn_m1_d256";
    bfm_args(); seed0 = seed; void'($value$plusargs("PRR=%d", p_rr));
    $readmemh({dir, "/desc.hex"}, desc);  $readmemh({dir, "/x.hex"}, xm);   $readmemh({dir, "/ddr.hex"}, mem);
    $readmemh({dir, "/tiers.hex"}, etier); $readmemh({dir, "/plan.hex"}, eplan); $readmemh({dir, "/agu.hex"}, eagu);
    $readmemh({dir, "/acc_t0.hex"}, eacc); $readmemh({dir, "/ypart_t0.hex"}, eyp); $readmemh({dir, "/y.hex"}, ey);
    $readmemh({axd, "/axi16.hex"}, eax);
    mode = desc[0][1:0]; d_in = desc[1][15:0]; n_tiles = desc[1][31:16]; ng = d_in / 128;
    N0b = desc[2]; N1b = desc[3]; SCb = desc[4];
    // plan (verified against the front-end + planner by Run 8's tb_engine)
    for (int e = 0; e < MAXE; e++) begin
      if (np_ == e) begin
        p_reg[e] = eplan[e][31:30]; p_sc[e] = eplan[e][29:18]; p_nc[e] = eplan[e][17:10]; p_ge[e] = eplan[e][7]; np_++;
        if (eplan[e][6]) e = MAXE;
      end
    end
    // ---------------- build the per-slice read lists (AGU, 4 KB split, 16-beat reads) and check them against agu16()
    for (int s = 0; s < NP; s++) begin n_rl[s] = 0; ptr_ar[s] = 0; ptr_rd[s] = 0; bir[s] = 0; drain[s] = 0; busy_port[s] = 0;
      for (int t = 0; t < 8; t++) for (int i = 0; i < 1024; i++) ypart[s][t][i] = 0;
      for (int b = 0; b < 16; b++) for (int l = 0; l < 64; l++) begin acc0[s][b][l] = 0; acc1[s][b][l] = 0; sgn[s][b][l] = 0; end end
    ai = 0; xi = 0;
    for (int tau = 0; tau < n_tiles; tau++) begin
      int ui; ui = 0;
      for (int e0 = 0; e0 < np_; ) begin
        int e1, sl; e1 = e0; while (!p_ge[e1]) e1++;
        sl = eagu[ai][63:62];
        for (int e = e0; e <= e1; e++) begin
          longint a; int n;
          if (p_reg[e] == 0) begin a = SCb + tau*ng*1024 + p_sc[e]*1024; n = 1024; end
          else begin a = ((p_reg[e] == 1) ? N0b : N1b) + tau*d_in*512 + p_sc[e]*512; n = p_nc[e]*512; end
          while (n > 0) begin
            int k, nb; k = 4096 - (a % 4096); if (k > n) k = n; nb = k / 16;
            if (eagu[ai][39:0] != a || eagu[ai][47:40] != nb - 1) begin err++; $display("agu piece %0d mismatch", ai); end
            ai++;
            while (nb > 0) begin
              int q, m; q = (nb > 16) ? 16 : nb; m = n_rl[sl];
              rl_addr[sl][m] = a; rl_nb[sl][m] = q; rl_reg[sl][m] = p_reg[e]; rl_tau[sl][m] = tau; rl_ui[sl][m] = ui; rl_end[sl][m] = 0;
              if (eax[xi] !== {sl[1:0], tau[11:0], p_reg[e][1:0], 8'(q - 1), a[39:0]}) begin
                err++; if (err < 5) $display("axi16 %0d: %h exp %h", xi, {sl[1:0], tau[11:0], p_reg[e][1:0], 8'(q - 1), a[39:0]}, eax[xi]); end
              xi++; n_rl[sl]++; a += 16 * q; n -= 16 * q; nb -= q;
            end
          end
        end
        rl_end[sl][n_rl[sl] - 1] = 1; ui++; e0 = e1 + 1;
      end
    end
    // ---------------- clocked replay
    bfm_reset(); done = 0; limit = 50 * (xi * 16) + 100000;
    while (!done && cyc < limit) begin
      for (int s = 0; s < NP; s++) begin
        arvalid[s] = (ptr_ar[s] < n_rl[s]) && (q_n[s] < max_out);
        araddr[s] = rl_addr[s][ptr_ar[s]]; arlen[s] = rl_nb[s][ptr_ar[s]] - 1;
      end
      bfm_drive();
      for (int s = 0; s < NP; s++) begin
        int k, last; k = ptr_rd[s];
        last = (k < n_rl[s]) && (bir[s] == rl_nb[s][k] - 1) && rl_end[s][k];
        rready[s] = (rnd100() < p_rr) && !(last && drain[s] > 0);
        if (rvalid[s] && last && drain[s] > 0) stall_scale++;
        if (rvalid[s] && rready[s]) begin
          busy_port[s]++;
          if (k >= n_rl[s] || rtag[s] != k) begin err++; if (err < 5) $display("slice %0d: beat of read %0d, expected %0d", s, rtag[s], k); end
          if (rlast[s] != (bir[s] == rl_nb[s][k] - 1)) begin err++; if (err < 5) $display("slice %0d read %0d: RLAST at beat %0d", s, k, bir[s]); end
          if (k < n_rl[s]) begin
            consume(s, rdata[s]);
            if (bir[s] == rl_nb[s][k] - 1) begin
              if (rl_end[s][k]) group_end(s);
              bir[s] = 0; ptr_rd[s]++;
            end else bir[s]++;
          end
        end
      end
      for (int s = 0; s < NP; s++) if (arvalid[s] && arready[s]) ptr_ar[s]++;
      bfm_update();
      for (int s = 0; s < NP; s++) if (drain[s] > 0) drain[s]--;
      cyc++;
      done = 1; for (int s = 0; s < NP; s++) if (ptr_rd[s] < n_rl[s]) done = 0;
    end
    if (!done) begin err++; $display("TIMEOUT at cycle %0d", cyc); end
    // ---------------- reduce + compare
    for (int tau = 0; tau < n_tiles; tau++) for (int i = 0; i < 1024; i++) begin
      longint y; y = ypart[0][tau][i] + ypart[1][tau][i] + ypart[2][tau][i] + ypart[3][tau][i];
      if (tau == 0) for (int s = 0; s < 4; s++) if (ypart[s][0][i] != $signed(eyp[s*1024+i])) err++;
      if (y != $signed(ey[tau*1024+i])) begin err++; if (err < 8) $display("y[%0d] = %0d exp %0d", tau*1024+i, y, $signed(ey[tau*1024+i])); end
    end
    err += bfm_err;
    cname = dir; for (int c = 0; c < dir.len(); c++) if (dir[c] == "/") cname = dir.substr(c + 1, dir.len() - 1);
    $display("tb_engine_axi %s seed %0d PAR %0d PRV %0d PRR %0d LAT %0d-%0d OUT %0d FAULT %0d: %0d reads, %0d beats, %0d cycles, port util %0d %%, stall_scale %0d, %0d mismatches -> %s",
             cname, seed0, p_ar, p_rv, p_rr, lmin, lmax, max_out, fault, xi, beats, cyc,
             (100 * beats) / (4 * cyc), stall_scale, err, err ? "FAIL" : "PASS");
    $finish;
  end
endmodule
