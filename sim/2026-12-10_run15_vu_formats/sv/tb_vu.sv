// Run 15 (2026-12-10 AM): independent SystemVerilog reference of the A3 VU element ops (A3 §7.5) and a token-level check.
// Written from the spec text, not from the Python: IEEE fp32 multiply / add with round-to-nearest-even and flush-to-zero,
// int <-> fp32 conversion, the three SFU ROMs (rcp, rsqrt, exp2), the lane-ordered sum, RMSNorm, INT8 quantiser, RoPE,
// SiLU*mul, final scale and the block-wise online-softmax attention with INT8 QK and UINT8 P*s_v AV.
// Each step of the token case is recomputed from the golden input of that step and compared bit for bit with the golden
// output (vectors/token_L<l>_p299/); the SFU vectors (vectors/sfu/) are checked exhaustively.
// usage: iverilog -g2012 -o tb_vu tb_vu.sv && vvp -n tb_vu +CASE=../vectors/token_L13_p299 +SFU=../vectors/sfu [+FAULT=n]
//   FAULT 1: fmul truncates instead of RNE; 2: vsum adds sequentially (no lane order); 3: RoPE sign error;
//         4: exp2 without the linear term; 5: P*s_v quantised by truncation.  Each must FAIL.
module tb_vu #(parameter int P = 299);          // Run 16: P is a parameter (iverilog -Ptb_vu.P=<pos>)
  localparam int NP = P + 1;
  int FAULT = 0, errs = 0, nchk = 0, KSM = 0;
  string C, S;

  // ---------------------------------------------------------------- fp32 primitives (RNE, FTZ)
  function automatic logic [31:0] fmul(input logic [31:0] a, input logic [31:0] b);
    logic s; logic [47:0] p; logic [23:0] m; logic g, st; logic [24:0] mr; int e;
    s = a[31] ^ b[31];
    if (a[30:23] == 0 || b[30:23] == 0) return {s, 31'b0};
    p = {1'b1, a[22:0]} * {1'b1, b[22:0]}; e = int'(a[30:23]) + int'(b[30:23]) - 127;
    if (p[47]) begin m = p[47:24]; g = p[23]; st = |p[22:0]; e = e + 1; end
    else begin m = p[46:23]; g = p[22]; st = |p[21:0]; end
    mr = (FAULT == 1) ? {1'b0, m} : {1'b0, m} + (g & (st | m[0]));
    if (mr[24]) begin mr = mr >> 1; e = e + 1; end
    if (e <= 0) return {s, 31'b0};
    if (e >= 255) return {s, 8'hFF, 23'b0};
    return {s, e[7:0], mr[22:0]};
  endfunction

  function automatic logic [31:0] fadd(input logic [31:0] a0, input logic [31:0] b0);
    logic [31:0] a, b; logic [50:0] mx, my, r, full; int d, e, k; logic st, g, s; logic [23:0] m; logic [24:0] mr;
    if (a0[30:23] == 0 && b0[30:23] == 0) return {a0[31] & b0[31], 31'b0};
    if (a0[30:23] == 0) return b0;
    if (b0[30:23] == 0) return a0;
    if (b0[30:0] > a0[30:0]) begin a = b0; b = a0; end else begin a = a0; b = b0; end
    d = int'(a[30:23]) - int'(b[30:23]);
    mx = {1'b0, 1'b1, a[22:0], 26'b0}; full = {1'b0, 1'b1, b[22:0], 26'b0};
    if (d > 50) begin my = 0; st = 1; end
    else begin my = full >> d; st = (d == 0) ? 1'b0 : |(full & ((51'd1 << d) - 1)); end
    my[0] = my[0] | st;
    r = (a[31] == b[31]) ? mx + my : mx - my;
    if (r == 0) return 32'h0;
    s = a[31]; e = int'(a[30:23]);
    k = 50; while (!r[k]) k = k - 1;
    if (k == 50) begin st = r[0]; r = r >> 1; r[0] = r[0] | st; e = e + 1; end
    else begin r = r << (49 - k); e = e - (49 - k); end
    m = r[49:26]; g = r[25]; st = |r[24:0];
    mr = {1'b0, m} + (g & (st | m[0]));
    if (mr[24]) begin mr = mr >> 1; e = e + 1; end
    if (e <= 0) return {s, 31'b0};
    if (e >= 255) return {s, 8'hFF, 23'b0};
    return {s, e[7:0], mr[22:0]};
  endfunction
  function automatic logic [31:0] fsub(input logic [31:0] a, input logic [31:0] b); return fadd(a, {~b[31], b[30:0]}); endfunction

  function automatic logic [31:0] i2f(input longint n);
    logic s; logic [63:0] mag; int k, sh; logic [23:0] m; logic g, st; logic [24:0] mr; int e;
    if (n == 0) return 32'h0;
    s = n < 0; mag = s ? -n : n;
    k = 63; while (!mag[k]) k = k - 1;
    e = 127 + k;
    if (k <= 23) begin m = mag << (23 - k); mr = {1'b0, m}; end
    else begin sh = k - 23; m = mag >> sh; g = mag[sh - 1]; st = (sh > 1) ? |(mag & ((64'd1 << (sh - 1)) - 1)) : 1'b0;
      mr = {1'b0, m} + (g & (st | m[0])); if (mr[24]) begin mr = mr >> 1; e = e + 1; end end
    return {s, e[7:0], mr[22:0]};
  endfunction

  function automatic longint f2i(input logic [31:0] a);       // RNE
    int e, sh; logic [23:0] m; longint ip; logic g, st;
    if (a[30:23] == 0) return 0;
    e = int'(a[30:23]) - 127; m = {1'b1, a[22:0]};
    if (e >= 23) ip = longint'(m) << (e - 23);
    else if (e < -1) ip = 0;
    else begin sh = 23 - e; ip = m >> sh; g = m[sh - 1]; st = (sh > 1) ? |(m & ((24'd1 << (sh - 1)) - 1)) : 1'b0;
      ip = ip + (g & (st | ip[0])); end
    return a[31] ? -ip : ip;
  endfunction
  function automatic longint ftrunc(input logic [31:0] a);    // |trunc(a)|
    int e; logic [23:0] m;
    if (a[30:23] == 0) return 0;
    e = int'(a[30:23]) - 127; m = {1'b1, a[22:0]};
    if (e < 0) return 0;
    if (e >= 23) return longint'(m) << (e - 23);
    return m >> (23 - e);
  endfunction
  function automatic logic ffrac(input logic [31:0] a);       // a has a non-zero fraction
    int e; logic [23:0] m;
    if (a[30:23] == 0) return 0;
    e = int'(a[30:23]) - 127; m = {1'b1, a[22:0]};
    if (e < 0) return 1; if (e >= 23) return 0;
    return |(m & ((24'd1 << (23 - e)) - 1));
  endfunction
  function automatic logic [31:0] ldexpf(input logic [31:0] y, input int n);
    int e; if (y[30:23] == 0) return {y[31], 31'b0};
    e = int'(y[30:23]) + n; if (e <= 0) return {y[31], 31'b0}; return {y[31], e[7:0], y[22:0]};
  endfunction
  function automatic logic [31:0] h2f(input logic [15:0] h);   // fp16 -> fp32 (exact, incl. fp16 subnormals)
    int e, k; logic [9:0] f;
    e = h[14:10]; f = h[9:0];
    if (e == 0) begin if (f == 0) return {h[15], 31'b0};
      k = 9; while (!f[k]) k = k - 1;                         // value = f * 2^-24
      return {h[15], 8'(127 - 24 + k), 23'(({13'b0, f} << (23 - k)) & 23'h7FFFFF)}; end
    return {h[15], 8'(e - 15 + 127), f, 13'b0};
  endfunction
  function automatic logic [15:0] f2h(input logic [31:0] a);   // fp32 -> fp16 RNE (normal fp16 range only)
    int e; logic [10:0] m; logic g, st; logic [11:0] mr;
    e = int'(a[30:23]) - 127 + 15; m = {1'b1, a[22:13]}; g = a[12]; st = |a[11:0];
    mr = {1'b0, m} + (g & (st | m[0])); if (mr[11]) begin mr = mr >> 1; e = e + 1; end
    if (e <= 0 || e >= 31) begin $display("tb_vu: f2h out of the normal fp16 range"); return 16'h0; end
    return {a[31], 5'(e), mr[9:0]};
  endfunction
  function automatic logic fgt(input logic [31:0] a, input logic [31:0] b);   // a > b
    if (a[31] != b[31]) return (a[30:0] | b[30:0]) != 0 && !a[31];
    return a[31] ? (a[30:0] < b[30:0]) : (a[30:0] > b[30:0]);
  endfunction
  localparam logic [31:0] ONE = 32'h3f800000, TWO = 32'h40000000, HALF = 32'h3f000000, ONEP5 = 32'h3fc00000;
  localparam logic [31:0] C127 = 32'h42fe0000, C255 = 32'h437f0000, C16TH = 32'h3d800000, C256 = 32'h43800000, C1_256 = 32'h3b800000;
  logic [31:0] INV127, INV255, LN2, NLOG2E, EPS, KSCL;            // fp32 constants of A3 §7.5 (RNE of the exact values)

  // ---------------------------------------------------------------- SFUs
  logic [31:0] rom_rcp [0:255], rom_rsq [0:255], rom_exp [0:255];
  function automatic logic [31:0] rcp(input logic [31:0] a);
    logic [31:0] r0; int e; e = int'(a[30:23]) - 127;
    r0 = ldexpf(rom_rcp[a[22:15]], -e);
    return fmul(r0, fsub(TWO, fmul(a, r0)));
  endfunction
  function automatic logic [31:0] rsqrt(input logic [31:0] a);
    logic [31:0] r0; int e, odd; e = int'(a[30:23]) - 127; odd = e & 1;
    r0 = ldexpf(rom_rsq[odd * 128 + a[22:16]], -((e - odd) / 2));
    return fmul(r0, fsub(ONEP5, fmul(fmul(a, HALF), fmul(r0, r0))));
  endfunction
  function automatic logic [31:0] exp2f(input logic [31:0] t);
    longint n, k; logic [31:0] f, y, d;
    if (t[31] && t[30:0] > 32'h42fc0000) return 32'h0;          // t < -126
    n = ftrunc(t); n = t[31] ? (ffrac(t) ? -n - 1 : -n) : n;        // floor (t <= 0)
    f = fsub(t, i2f(n));
    k = ftrunc(fmul(f, C256)); if (k > 255) k = 255;
    y = rom_exp[k];
    if (FAULT != 4) begin d = fsub(f, fmul(i2f(k), C1_256)); y = fmul(y, fadd(ONE, fmul(d, LN2))); end
    return ldexpf(y, int'(n));
  endfunction

  // ---------------------------------------------------------------- global buffers (Icarus: no ref ports / array args)
  localparam int NKV = 8 * NP * 128;
  logic [31:0] MA [0:6143], MO [0:6143], ME [0:6143], MG [0:1023], MH [0:1023], MH1 [0:1023], MQKV [0:4095], MGU [0:6143];
  logic [31:0] MX [0:2047], MSQ [0:15], MCS [0:63], MSN [0:63], MML [0:511], VS [0:255], ONE1 [0:0];
  logic [63:0] T64 [0:6143]; logic [7:0] T8 [0:NKV - 1]; logic [15:0] SH [0:6143], SKM [0:8 * NP - 1], SVM [0:8 * NP - 1];
  longint QI [0:6143], QE [0:6143], KM [0:NKV - 1], VMM [0:NKV - 1];
  logic [31:0] QS; logic [31:0] MSMC [0:2047], MSMI [0:1023];
  function automatic logic [31:0] vsum(input int n);          // lane-ordered sum of VS[0..n-1]
    logic [31:0] acc [16]; int nn, h, i, k;
    if (FAULT == 2) begin acc[0] = 0; for (i = 0; i < n; i++) acc[0] = fadd(acc[0], VS[i]); return acc[0]; end
    nn = (n + 15) / 16 * 16;
    for (i = 0; i < 16; i++) acc[i] = (i < n) ? VS[i] : 32'h0;
    for (k = 16; k < nn; k += 16) for (i = 0; i < 16; i++) acc[i] = fadd(acc[i], (k + i < n) ? VS[k + i] : 32'h0);
    for (h = 8; h >= 1; h /= 2) for (i = 0; i < h; i++) acc[i] = fadd(acc[i], acc[i + h]);
    return acc[0];
  endfunction
  task automatic rmsnorm(input int off, input int d);       // MO[off..] = rmsnorm(MA[off..]) with gamma MG[0..d-1]
    logic [31:0] r, a, dinv, ss; int i, k, h; logic [31:0] acc [16];
    // lane-ordered sum of squares (d = 1024 or 128)
    for (i = 0; i < 16; i++) acc[i] = fmul(MA[off + i], MA[off + i]);
    for (k = 16; k < d; k += 16) for (i = 0; i < 16; i++) acc[i] = fadd(acc[i], fmul(MA[off + k + i], MA[off + k + i]));
    if (FAULT == 2) begin acc[0] = 0; for (i = 0; i < d; i++) acc[0] = fadd(acc[0], fmul(MA[off + i], MA[off + i])); end
    else for (h = 8; h >= 1; h /= 2) for (i = 0; i < h; i++) acc[i] = fadd(acc[i], acc[i + h]);
    dinv = (d == 1024) ? 32'h3a800000 : 32'h3c000000;
    a = fadd(fmul(acc[0], dinv), EPS); r = rsqrt(a);
    for (i = 0; i < d; i++) MO[off + i] = fmul(fmul(MA[off + i], r), MG[i]);
  endtask
  task automatic q8(input int off, input int n);            // QI[off..] = q8(MA[off..]); QS = scale
    logic [31:0] m, k; longint t; int i;
    m = 0; for (i = 0; i < n; i++) if (MA[off + i][30:0] > m[30:0]) m = {1'b0, MA[off + i][30:0]};
    if (m == 0) begin QS = 0; for (i = 0; i < n; i++) QI[off + i] = 0; end
    else begin QS = fmul(m, INV127); k = fmul(rcp(m), C127);
      for (i = 0; i < n; i++) begin t = f2i(fmul(MA[off + i], k)); QI[off + i] = t > 127 ? 127 : (t < -127 ? -127 : t); end end
  endtask
  task automatic chk(input string what, input int n);       // MO vs ME
    int i, bad; bad = 0;
    for (i = 0; i < n; i++) if (MO[i] !== ME[i]) begin
      if (bad < 3) $display("  %s[%0d]: got %h exp %h", what, i, MO[i], ME[i]); bad++; end
    nchk += n; errs += bad; $display("tb_vu_step %-16s %6d values, %0d mismatches", what, n, bad);
  endtask
  task automatic chki(input string what, input int n);      // QI vs QE
    int i, bad; bad = 0;
    for (i = 0; i < n; i++) if (QI[i] != QE[i]) begin
      if (bad < 3) $display("  %s[%0d]: got %0d exp %0d", what, i, QI[i], QE[i]); bad++; end
    nchk += n; errs += bad; $display("tb_vu_step %-16s %6d values, %0d mismatches", what, n, bad);
  endtask
  task automatic ldE(input string f); $readmemh(f, ME); endtask
  task automatic ldQE(input string f, input int n);         // int8 file -> QE
    int i; $readmemh(f, T8, 0, n - 1); for (i = 0; i < n; i++) QE[i] = $signed(T8[i]);
  endtask
  function automatic logic [31:0] silu(input logic [31:0] g, input logic [31:0] u);
    logic [31:0] e, r, sg;
    e = exp2f(fmul({1'b0, g[30:0]}, NLOG2E)); r = rcp(fadd(ONE, e));
    sg = g[31] ? fmul(e, r) : r;
    return fmul(fmul(g, sg), u);
  endfunction
  task automatic fscale(input string yf, input string Sf, input logic [31:0] s, input int n);   // MO = final scale
    int i; logic [31:0] c;
    $readmemh(yf, T64, 0, n - 1); $readmemh(Sf, SH, 0, n - 1);
    for (i = 0; i < n; i++) begin c = fmul(fmul(s, C16TH), h2f(SH[i])); MO[i] = fmul(i2f($signed(T64[i][47:0]) ), c); end
  endtask
  task automatic rope(input int nh);                         // MO = rope(MA) with MCS / MSN
    int hh, i; logic [31:0] x1, x2;
    for (hh = 0; hh < nh; hh++) for (i = 0; i < 64; i++) begin
      x1 = MA[128 * hh + i]; x2 = MA[128 * hh + 64 + i];
      MO[128 * hh + i] = (FAULT == 3) ? fadd(fmul(x1, MCS[i]), fmul(x2, MSN[i])) : fsub(fmul(x1, MCS[i]), fmul(x2, MSN[i]));
      MO[128 * hh + 64 + i] = fadd(fmul(x2, MCS[i]), fmul(x1, MSN[i]));
    end
  endtask

  // ---------------------------------------------------------------- tests
  logic [31:0] SA [0:4095], SB [0:4095], SC_ [0:4095];
  task automatic sfu_tests();
    int i; int n; n = 4096;
    $readmemh({S, "/rcp_in.hex"}, SA); ldE({S, "/rcp_out.hex"}); for (i = 0; i < n; i++) MO[i] = rcp(SA[i]); chk("sfu_rcp", n);
    ldE({S, "/rsqrt_out.hex"}); for (i = 0; i < n; i++) MO[i] = rsqrt(SA[i]); chk("sfu_rsqrt", n);
    $readmemh({S, "/exp2_in.hex"}, SA); ldE({S, "/exp2_out.hex"}); for (i = 0; i < n; i++) MO[i] = exp2f(SA[i]); chk("sfu_exp2", n);
    $readmemh({S, "/silu_g.hex"}, SA); $readmemh({S, "/silu_u.hex"}, SB); ldE({S, "/silu_out.hex"});
    for (i = 0; i < n; i++) MO[i] = silu(SA[i], SB[i]); chk("silu_mul", n);
    $readmemh({S, "/fs_y.hex"}, T64); $readmemh({S, "/fs_sx.hex"}, SA); $readmemh({S, "/fs_S.hex"}, SH); ldE({S, "/fs_out.hex"});
    for (i = 0; i < n; i++) MO[i] = fmul(i2f($signed(T64[i])), fmul(fmul(SA[i], C16TH), h2f(SH[i]))); chk("final_scale", n);
  endtask


  // ---------------------------------------------------------------- Run 16: LM head pass 2 + greedy pick (A3 §6.6, §7.4 step 7)
  //   FAULT 6: pass 2 applies the group-0 s8 to every group (address error in the s8 read) -> must FAIL
  string HD; logic [63:0] TK [0:127]; logic [7:0] QR [0:131071]; logic [7:0] S8B [0:1023]; longint X8 [0:1023];
  task automatic head_tests();
    int i, k, g, j, best; longint acc, y2; logic [31:0] sx, c; logic [31:0] TOK [0:0];
    $readmemh({HD, "/h_last.hex"}, MH); $readmemh({HD, "/g_norm.hex"}, MG); ldE({HD, "/hn.hex"});
    for (i = 0; i < 1024; i++) MA[i] = MH[i]; rmsnorm(0, 1024); chk("rmsnorm_final", 1024);
    for (i = 0; i < 1024; i++) MA[i] = ME[i]; q8(0, 1024); ldQE({HD, "/xq.hex"}, 1024); chki("q8_head", 1024);
    for (i = 0; i < 1024; i++) X8[i] = QI[i];
    $readmemh({HD, "/sx.hex"}, ONE1); sx = QS; MO[0] = QS; ME[0] = ONE1[0]; chk("s_x_head", 1);
    $readmemh({HD, "/topk.hex"}, TK); $readmemh({HD, "/q8rows.hex"}, QR); $readmemh({HD, "/s8rows.hex"}, S8B);
    $readmemh({HD, "/Srows.hex"}, SH, 0, 127); $readmemh({HD, "/y2.hex"}, T64, 0, 127);
    for (k = 0; k < 128; k++) begin
      y2 = 0;
      for (g = 0; g < 8; g++) begin acc = 0;
        for (j = 0; j < 128; j++) acc += longint'($signed(QR[k * 1024 + g * 128 + j])) * X8[g * 128 + j];
        y2 += acc * longint'(S8B[k * 8 + ((FAULT == 6) ? 0 : g)]); end
      QI[k] = y2; QE[k] = $signed(T64[k]);
    end
    chki("pass2_y_int", 128);
    for (k = 0; k < 128; k++) begin c = fmul(fmul(sx, C16TH), h2f(SH[k])); MO[k] = fmul(i2f(QI[k]), c); end
    ldE({HD, "/z.hex"}); chk("pass2_logit", 128);
    best = 0;
    for (k = 1; k < 128; k++) if (fgt(MO[k], MO[best]) || (MO[k] == MO[best] && TK[k][57:40] < TK[best][57:40])) best = k;
    $readmemh({HD, "/token.hex"}, TOK); QI[0] = TK[best][57:40]; QE[0] = TOK[0]; chki("greedy_token", 1);
  endtask

  task automatic token_tests();
    int i, hh, j, p, kv, b0, b1, nb; logic [31:0] sx, s1;
    // ---- input RMSNorm + quantiser
    $readmemh({C, "/h_in.hex"}, MH); $readmemh({C, "/g_in.hex"}, MG); ldE({C, "/x.hex"});
    for (i = 0; i < 1024; i++) MA[i] = MH[i]; rmsnorm(0, 1024); chk("rmsnorm_in", 1024);
    for (i = 0; i < 1024; i++) MA[i] = ME[i]; q8(0, 1024); ldQE({C, "/xq.hex"}, 1024); chki("q8_x", 1024);
    $readmemh({C, "/sx.hex"}, ONE1); sx = ONE1[0]; MO[0] = QS; ME[0] = sx; chk("s_x", 1);
    // ---- final scale qkv, head norms, RoPE
    fscale({C, "/y_qkv.hex"}, {C, "/S_qkv.hex"}, sx, 4096); ldE({C, "/qkv.hex"}); chk("final_scale_qkv", 4096);
    for (i = 0; i < 4096; i++) MQKV[i] = ME[i];
    $readmemh({C, "/g_qn.hex"}, MG); for (i = 0; i < 2048; i++) MA[i] = MQKV[i];
    for (hh = 0; hh < 16; hh++) rmsnorm(128 * hh, 128); ldE({C, "/qn.hex"}); chk("rmsnorm_q", 2048);
    for (i = 0; i < 2048; i++) MX[i] = ME[i];
    $readmemh({C, "/g_kn.hex"}, MG); for (i = 0; i < 1024; i++) MA[i] = MQKV[2048 + i];
    for (hh = 0; hh < 8; hh++) rmsnorm(128 * hh, 128); ldE({C, "/kn.hex"}); chk("rmsnorm_k", 1024);
    $readmemh({C, "/cos.hex"}, MCS); $readmemh({C, "/sin.hex"}, MSN);
    for (i = 0; i < 1024; i++) MA[i] = ME[i]; rope(8);
    if (KSM) begin $readmemh({C, "/ksm_ic.hex"}, MSMI); for (i = 0; i < 1024; i++) MO[i] = fmul(MO[i], MSMI[i]); end
    ldE({C, "/kr.hex"}); chk(KSM ? "rope_k_smooth" : "rope_k", 1024);
    for (i = 0; i < 1024; i++) SC_[i] = ME[i];                            // k after RoPE
    for (i = 0; i < 2048; i++) MA[i] = MX[i]; rope(16);
    if (KSM) begin $readmemh({C, "/ksm_c.hex"}, MSMC); for (i = 0; i < 2048; i++) MO[i] = fmul(MO[i], MSMC[i]); end
    ldE({C, "/qr.hex"}); chk(KSM ? "rope_q_smooth" : "rope_q", 2048);
    // ---- q8 of q (per head); KV append (q8 + fp16 scale) of the new position
    for (i = 0; i < 2048; i++) MA[i] = ME[i];
    for (hh = 0; hh < 16; hh++) begin q8(128 * hh, 128); MSQ[hh] = QS; end
    ldQE({C, "/qi.hex"}, 2048); chki("q8_q", 2048); for (i = 0; i < 2048; i++) QE[i] = QI[i];   // keep q_int in QE? no: copy below
    for (i = 0; i < 2048; i++) MX[i] = MO[i];                             // (unused)
    begin longint qint [0:2047]; for (i = 0; i < 2048; i++) qint[i] = QI[i];
      ldE({C, "/sq.hex"}); for (i = 0; i < 16; i++) MO[i] = MSQ[i]; chk("s_q", 16);
      $readmemh({C, "/K.hex"}, T8); for (i = 0; i < NKV; i++) KM[i] = $signed(T8[i]);
      $readmemh({C, "/V.hex"}, T8); for (i = 0; i < NKV; i++) VMM[i] = $signed(T8[i]);
      $readmemh({C, "/sK.hex"}, SKM); $readmemh({C, "/sV.hex"}, SVM);
      // KV append check
      for (i = 0; i < 1024; i++) MA[i] = SC_[i];
      for (hh = 0; hh < 8; hh++) begin q8(128 * hh, 128); MO[hh] = {16'b0, f2h(QS)}; ME[hh] = {16'b0, SKM[hh * NP + P]}; end
      for (hh = 0; hh < 8; hh++) for (j = 0; j < 128; j++) QE[128 * hh + j] = KM[(hh * NP + P) * 128 + j];
      chki("kv_append_k", 1024); chk("kv_scale_k_f16", 8);
      for (i = 0; i < 1024; i++) MA[i] = MQKV[3072 + i];
      for (hh = 0; hh < 8; hh++) begin q8(128 * hh, 128); MO[hh] = {16'b0, f2h(QS)}; ME[hh] = {16'b0, SVM[hh * NP + P]}; end
      for (hh = 0; hh < 8; hh++) for (j = 0; j < 128; j++) QE[128 * hh + j] = VMM[(hh * NP + P) * 128 + j];
      chki("kv_append_v", 1024); chk("kv_scale_v_f16", 8);
      // ---- attention: online softmax in blocks of 256 (INT8 QK, UINT8 P*s_v AV)
      $readmemh({C, "/att_ml.hex"}, MML);
      begin logic [31:0] sc [0:NP - 1]; logic [31:0] w [0:255]; longint wq [0:255]; logic [31:0] ob [0:127]; logic [31:0] oo [0:127];
        logic [31:0] mm, mb, mn, l, lb, al, cq, wm, sw, kw, rl; longint dot, acc, t; logic [31:0] mlo [0:511];
        for (hh = 0; hh < 16; hh++) begin
          kv = hh / 2; cq = fmul(MSQ[hh], KSCL);
          for (p = 0; p < NP; p++) begin dot = 0; for (j = 0; j < 128; j++) dot += qint[128 * hh + j] * KM[(kv * NP + p) * 128 + j];
            sc[p] = fmul(fmul(i2f(dot), h2f(SKM[kv * NP + p])), cq); end
          nb = 0;
          for (b0 = 0; b0 < NP; b0 += 256) begin
            b1 = (b0 + 256 < NP) ? b0 + 256 : NP;
            mb = sc[b0]; for (p = b0 + 1; p < b1; p++) if (fgt(sc[p], mb)) mb = sc[p];
            mn = (b0 == 0) ? mb : (fgt(mb, mm) ? mb : mm);
            for (p = 0; p < 256; p++) VS[p] = (b0 + p < b1) ? exp2f(fsub(sc[b0 + p], mn)) : 32'h0;
            lb = vsum(b1 - b0);
            wm = 0; for (p = 0; p < b1 - b0; p++) begin w[p] = fmul(VS[p], h2f(SVM[kv * NP + b0 + p])); if (fgt(w[p], wm)) wm = w[p]; end
            if (wm == 0) begin sw = 0; for (p = 0; p < 256; p++) wq[p] = 0; end
            else begin sw = fmul(wm, INV255); kw = fmul(rcp(wm), C255);
              for (p = 0; p < b1 - b0; p++) begin
                t = (FAULT == 5) ? ftrunc(fmul(w[p], kw)) : f2i(fmul(w[p], kw)); wq[p] = t > 255 ? 255 : (t < 0 ? 0 : t); end end
            for (j = 0; j < 128; j++) begin acc = 0; for (p = 0; p < b1 - b0; p++) acc += wq[p] * VMM[(kv * NP + b0 + p) * 128 + j];
              ob[j] = fmul(i2f(acc), sw); end
            if (b0 == 0) begin l = lb; for (j = 0; j < 128; j++) oo[j] = ob[j]; end
            else begin al = exp2f(fsub(mm, mn)); l = fadd(fmul(l, al), lb); for (j = 0; j < 128; j++) oo[j] = fadd(fmul(oo[j], al), ob[j]); end
            mm = mn; mlo[(nb * 16 + hh) * 2] = mm; mlo[(nb * 16 + hh) * 2 + 1] = l; nb = nb + 1;
          end
          rl = rcp(l); for (j = 0; j < 128; j++) MO[128 * hh + j] = fmul(oo[j], rl);
        end
        for (i = 0; i < 2048; i++) MX[i] = MO[i];
        for (i = 0; i < 32 * nb; i++) begin MO[i] = mlo[i]; ME[i] = MML[i]; end chk("attn_m_l", 32 * nb);
        for (i = 0; i < 2048; i++) MO[i] = MX[i]; ldE({C, "/att.hex"}); chk("attention", 2048);
      end
    end
    // ---- o: quantise, final scale, residual
    for (i = 0; i < 2048; i++) MA[i] = ME[i]; q8(0, 2048); ldQE({C, "/aq.hex"}, 2048); chki("q8_attn", 2048);
    $readmemh({C, "/sa.hex"}, ONE1); s1 = ONE1[0]; MO[0] = QS; ME[0] = s1; chk("s_attn", 1);
    fscale({C, "/y_o.hex"}, {C, "/S_o.hex"}, s1, 1024); ldE({C, "/yo.hex"}); chk("final_scale_o", 1024);
    for (i = 0; i < 1024; i++) MO[i] = fadd(MH[i], ME[i]); ldE({C, "/h1.hex"}); chk("resid_add_1", 1024);
    for (i = 0; i < 1024; i++) MH1[i] = ME[i];
    // ---- MLP
    $readmemh({C, "/g_post.hex"}, MG); for (i = 0; i < 1024; i++) MA[i] = MH1[i]; rmsnorm(0, 1024); ldE({C, "/x2.hex"}); chk("rmsnorm_post", 1024);
    for (i = 0; i < 1024; i++) MA[i] = ME[i]; q8(0, 1024); ldQE({C, "/x2q.hex"}, 1024); chki("q8_x2", 1024);
    fscale({C, "/y_gu.hex"}, {C, "/S_gu.hex"}, QS, 6144); ldE({C, "/gu.hex"}); chk("final_scale_gu", 6144);
    for (i = 0; i < 6144; i++) MGU[i] = ME[i];
    for (i = 0; i < 3072; i++) MO[i] = silu(MGU[i], MGU[3072 + i]); ldE({C, "/m.hex"}); chk("silu_mul_tok", 3072);
    for (i = 0; i < 3072; i++) MA[i] = ME[i]; q8(0, 3072); ldQE({C, "/mq.hex"}, 3072); chki("q8_m", 3072);
    fscale({C, "/y_down.hex"}, {C, "/S_down.hex"}, QS, 1024); ldE({C, "/yd.hex"}); chk("final_scale_dn", 1024);
    for (i = 0; i < 1024; i++) MO[i] = fadd(MH1[i], ME[i]); ldE({C, "/h2.hex"}); chk("resid_add_2", 1024);
  endtask

  initial begin
    if (!$value$plusargs("CASE=%s", C)) C = "../vectors/token_L13_p299";
    if (!$value$plusargs("SFU=%s", S)) S = "../vectors/sfu";
    void'($value$plusargs("FAULT=%d", FAULT)); void'($value$plusargs("KSM=%d", KSM));
    INV127 = 32'h3c010204; INV255 = 32'h3b808081; LN2 = 32'h3f317218; NLOG2E = 32'hbfb8aa3b; EPS = 32'h358637bd; KSCL = 32'h3e0293ee;
    $readmemh({S, "/rom_rcp.hex"}, rom_rcp); $readmemh({S, "/rom_rsqrt.hex"}, rom_rsq); $readmemh({S, "/rom_exp2.hex"}, rom_exp);
    if ($value$plusargs("HEAD=%s", HD)) begin C = HD; sfu_tests(); head_tests(); end
    else begin sfu_tests(); token_tests(); end
    $display("tb_vu: %s FAULT=%0d %0d values checked, %0d mismatches: %s", C, FAULT, nchk, errs, errs == 0 ? "PASS" : "FAIL");
    $finish;
  end
endmodule
