// Run 31: RTL block 11 - LM-head pass 2 (refine unit): the K rows chosen by the top-K tracker (bs_topk) are
// recomputed at INT8 from the row-major head copy, scaled to fp32 logits (A3 §7.5 final scale) and the token is
// picked (greedy, or Gumbel: argmax fp32(z * 1/T) + g * 2^-11). Golden: sim/2026-12-10_run16_whole_token/headspec.py
// (pass2, final_scale, greedy) and model/golden/bitsieve_a3.py (vu_gumbel_pick, refine_reads / refine_image of Run 31).
//
// Row-major copy layout (A3 §5, Run 31): Q region, row r at q_base + 1024 r (1 024 INT8 q = 16 t + r, column order);
// scale region, row r at sc_base + 16 r ({S_i fp16 [79:64], s8 group 7 .. 0 [63:0]}, rest 0).
// Read schedule (the KV-stream contract of A3 §6.4 applied per row): for list entry k (row r), slice c (= HP port c)
// reads Q chunk c (256 B, ARLEN 15, 2 scale groups 2c, 2c+1); slice k mod 4 first reads the row's scale beat (ARLEN 0).
// Every read is 16-B aligned and never crosses 4 KB. Single AXI ID per port (in-order R), <= OUT outstanding reads.
//
// Pipeline: list intake (row FIFO + per-slice request FIFOs + Gumbel lane for g) -> 4 slices (AR issue, R beats ->
// 16 INT8 MACs per beat -> 2 group sums per row) -> stage A (row order: y2 = sum_g s8_g * P_g, one 9 x 22 multiply
// per cycle) -> stage B (fp32: c = (s_x 2^-4) S_i, z = fp32(y2) c, [t = z 1/T, sc = t + g 2^-11], compare) ->
// result words {row, z} in list order + token.
// fp32 operators: RNE, flush-to-zero results (A3 §7.5); behavioural single-cycle functions here (Vivado: replace by
// pipelined Floating-Point operators in the same mode; stage B has 5 cycles per row, ports deliver a row per >= 16).
// FAULT (planted, negative controls): 1 slice-2 x word index + 1   2 group 0 closed one beat late   3 i2f truncates
// 4 fmul truncates   5 ties -> higher row   6 g scaled by 2^-10   7 slice c reads Q chunk 3 - c   8 s8 groups reversed
// 9 fp16 subnormal S_i flushed to zero (71 % of the real head's S_i are fp16 subnormals: the conversion must be exact)
module bs_refine #(
  parameter int S     = 4,
  parameter int OUT   = 16,                 // outstanding reads per port (BFM / HP limit)
  parameter int RF    = 24,                 // rows in flight (list intake -> stage B)
  parameter int FAULT = 0,
  parameter     ROM_FILE = "bs_gumbel_rom.hex"
) (
  input  logic             clk,
  input  logic             rst_n,
  input  logic             start,           // pulse; configuration below is static while busy
  input  logic [10:0]      n_rows,          // K (1 .. 1024)
  input  logic [31:0]      q_base,          // byte offset, 1 KB aligned
  input  logic [31:0]      sc_base,         // byte offset, 16-B aligned
  input  logic [31:0]      sx,              // fp32 s_x of the token (x = q8(h_final))
  input  logic [31:0]      invt,            // fp32 1/T (Gumbel mode)
  input  logic             gumbel_en,
  input  logic [13:0]      tok,
  input  logic [22*16-1:0] rk,              // Speck32/64 round keys (bs_gnu_ks of bs_gumbel)
  // x buffer: 1 024 INT8 as 64 words of 16 B (word w = x[16w .. 16w+15], byte j at [8j +: 8])
  input  logic             x_we,
  input  logic [5:0]       x_addr,
  input  logic [127:0]     x_wdata,
  // row list (tracker order)
  input  logic             rl_valid,
  output logic             rl_ready,
  input  logic [17:0]      rl_row,
  // 4 AXI read ports (HP0..3)
  output logic [S-1:0]     arvalid,
  input  logic [S-1:0]     arready,
  output logic [S*32-1:0]  araddr,
  output logic [S*4-1:0]   arlen,
  input  logic [S-1:0]     rvalid,
  output logic [S-1:0]     rready,
  input  logic [S*128-1:0] rdata,
  input  logic [S-1:0]     rlast,
  input  logic [S*2-1:0]   rresp,
  // results: one word per row in list order {[49:32] row, [31:0] z fp32}
  output logic             z_valid,
  input  logic             z_ready,
  output logic [63:0]      z_word,
  output logic             busy,
  output logic             done,            // pulse after the last result word
  output logic             err,             // sticky: RRESP != OKAY seen
  output logic [17:0]      tok_row,         // picked row (valid from done until the next start)
  output logic [31:0]      best_sc,         // its score (z, or fp32(z/T) + g 2^-11)
  output logic [31:0]      best_z,
  output logic [31:0]      cyc_run          // cycles from start to done (monitor)
);
  // ======================= fp32 helpers (RNE, FTZ) =======================
  function automatic logic [31:0] f_mul(input logic [31:0] a, input logic [31:0] b);
    logic        sg; logic [9:0] e; logic [47:0] p; logic [23:0] m; logic g, st, up; logic [24:0] mr;
    sg = a[31] ^ b[31];
    if (a[30:23] == 8'd0 || b[30:23] == 8'd0) f_mul = {sg, 31'd0};
    else begin
      p = {1'b1, a[22:0]} * {1'b1, b[22:0]};
      e = {2'b0, a[30:23]} + {2'b0, b[30:23]} - 10'd127;
      if (p[47]) begin m = p[47:24]; g = p[23]; st = |p[22:0]; e = e + 10'd1; end
      else       begin m = p[46:23]; g = p[22]; st = |p[21:0]; end
      up = (FAULT == 4) ? 1'b0 : (g && (st || m[0]));
      mr = {1'b0, m} + {24'd0, up};
      if (mr[24]) begin mr = mr >> 1; e = e + 10'd1; end
      if (e[9] || e == 10'd0) f_mul = {sg, 31'd0};                     // FTZ (also exponent underflow)
      else if (e >= 10'd255)  f_mul = {sg, 8'hFF, 23'd0};              // overflow (not expected)
      else                    f_mul = {sg, e[7:0], mr[22:0]};
    end
  endfunction
  function automatic logic [31:0] f_add(input logic [31:0] a, input logic [31:0] b);
    logic [31:0] x, y; logic [7:0] d; logic [26:0] mx, my, sh; logic [27:0] s; logic [9:0] e; logic sg; logic up;
    logic [4:0] lz; logic [26:0] n; integer i; logic f;
    if (a[30:23] == 8'd0) x = 32'd0; else x = a;
    if (b[30:23] == 8'd0) y = 32'd0; else y = b;
    if (y[30:0] > x[30:0]) begin logic [31:0] t; t = x; x = y; y = t; end     // |x| >= |y|
    if (y[30:0] == 31'd0) f_add = (x[30:0] == 31'd0) ? {x[31] & y[31], 31'd0} : x;
    else begin
      d  = x[30:23] - y[30:23];
      mx = {1'b1, x[22:0], 3'b000}; my = {1'b1, y[22:0], 3'b000};
      if (d >= 8'd27) sh = 27'd1;                                     // all sticky
      else begin sh = my >> d; if ((my & ((27'd1 << d) - 27'd1)) != 27'd0) sh[0] = 1'b1; end
      sg = x[31]; e = {2'b0, x[30:23]};
      if (x[31] == y[31]) s = {1'b0, mx} + {1'b0, sh};
      else                s = {1'b0, mx} - {1'b0, sh};
      if (s == 28'd0) f_add = 32'd0;                                  // exact cancellation -> +0 (RNE)
      else begin
        if (s[27]) begin n = s[27:1]; n[0] = s[1] | s[0]; e = e + 10'd1; end
        else begin
          lz = 5'd0; f = 1'b0;
          for (i = 26; i >= 0; i = i - 1) if (!f && s[i]) begin lz = 5'(26 - i); f = 1'b1; end
          n = s[26:0] << lz; e = e - {5'd0, lz};
        end
        up = n[2] && (n[1] || n[0] || n[3]);
        begin logic [24:0] mr; mr = {1'b0, n[26:3]} + {24'd0, up};
          if (mr[24]) begin mr = mr >> 1; e = e + 10'd1; end
          if (e[9] || e == 10'd0) f_add = {sg, 31'd0};
          else if (e >= 10'd255) f_add = {sg, 8'hFF, 23'd0};
          else f_add = {sg, e[7:0], mr[22:0]};
        end
      end
    end
  endfunction
  // signed 40-b integer -> fp32 RNE; ex = extra exponent offset (added, may be negative: exact 2^ex scaling)
  function automatic logic [31:0] f_i2f(input logic signed [39:0] v, input integer ex);
    logic sg; logic [39:0] m; integer p, i; logic f; logic [63:0] w; logic [23:0] mt; logic g, st, up; logic [24:0] mr; integer e;
    sg = v[39]; m = sg ? (~v + 40'd1) : v;
    if (m == 40'd0) f_i2f = 32'd0;
    else begin
      p = 0; f = 1'b0;
      for (i = 39; i >= 0; i = i - 1) if (!f && m[i]) begin p = i; f = 1'b1; end
      w = {24'd0, m} << (63 - p);                                    // leading one at bit 63
      mt = w[63:40]; g = w[39]; st = |w[38:0];
      up = (FAULT == 3) ? 1'b0 : (g && (st || mt[0]));
      mr = {1'b0, mt} + {24'd0, up}; e = p + 127 + ex;
      if (mr[24]) begin mr = mr >> 1; e = e + 1; end
      if (e <= 0) f_i2f = {sg, 31'd0};
      else        f_i2f = {sg, 8'(e), mr[22:0]};
    end
  endfunction
  function automatic logic [31:0] f_h2f(input logic [15:0] h);    // fp16 -> fp32 (exact)
    logic [19:0] w; integer p, i; logic f;
    if (h[14:10] == 5'd0) begin
      if (h[9:0] == 10'd0 || FAULT == 9) f_h2f = {h[15], 31'd0};       // FAULT 9: fp16 subnormals flushed
      else begin                                                    // subnormal fp16: m * 2^-24 = 1.f * 2^(p-24)
        p = 0; f = 1'b0;
        for (i = 9; i >= 0; i = i - 1) if (!f && h[i]) begin p = i; f = 1'b1; end
        w = {10'd0, h[9:0]} << (10 - p);                             // leading one at bit 10
        f_h2f = {h[15], 8'(p - 24 + 127), w[9:0], 13'd0};
      end
    end else if (h[14:10] == 5'h1F) f_h2f = {h[15], 8'hFF, h[9:0], 13'd0};
    else f_h2f = {h[15], 8'({3'd0, h[14:10]} + 8'd112), h[9:0], 13'd0};
  endfunction
  function automatic logic [32:0] f_key(input logic [31:0] a);    // total order key, -0 == +0
    logic [31:0] b; b = (a[30:0] == 31'd0) ? 32'd0 : a;
    f_key = b[31] ? {1'b0, ~b} : {1'b1, b};
  endfunction

  // ======================= control =======================
  logic        run;
  logic [10:0] n_in, n_out;                 // rows accepted from the list / result words accepted
  logic [5:0]  inflight;                    // rows accepted - rows finished in stage B
  logic [31:0] sxq;                         // fp32 s_x * 2^-4
  logic [31:0] cyc;
  logic        b_fin;                       // stage B emitted a word this cycle
  wire         all_in = (n_in == n_rows);
  // per-slice request FIFOs (row, has_scale): 4 entries
  logic [18:0] rq [0:S-1][0:3];
  logic [2:0]  rq_n [0:S-1]; logic [1:0] rq_h [0:S-1], rq_t [0:S-1];
  logic [S-1:0] rq_pop;
  logic        rq_full;
  always_comb begin rq_full = 1'b0; for (int c = 0; c < S; c++) if (rq_n[c] == 3'd4) rq_full = 1'b1; end
  assign rl_ready = run && !all_in && (inflight < RF) && !rq_full;
  wire   take = rl_valid && rl_ready;
  // row FIFO (row ids in list order, for stage A) and g FIFO (Gumbel lane output)
  logic [17:0] rowf [0:31]; logic [4:0] rowf_h, rowf_t; logic [5:0] rowf_n;
  logic [16:0] gf   [0:31]; logic [4:0] gf_h, gf_t;   logic [5:0] gf_n;
  logic        a_pop;                       // stage A takes a row
  // Gumbel lane: g for {TOK, row}, 30 cycles later (DBG output aligned with the key stage)
  logic [16:0] lane_g; logic [29:0] lv;
  bs_gnu_lane #(.CARRY(0), .DBG(1), .ROM_FILE(ROM_FILE)) u_lane (
    .clk, .en(1'b1), .rk, .blk({tok, rl_row}), .y_in(36'd0), .gs_in(18'd0), .gsh_in(5'd0), .gon(1'b0),
    .key(), .d_v(), .d_idx(), .d_g(lane_g), .d_n());
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) lv <= '0; else lv <= {lv[28:0], take};
  end
  wire lane_out = lv[29];

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      run <= 1'b0; busy <= 1'b0; done <= 1'b0; n_in <= '0; n_out <= '0; inflight <= '0; sxq <= '0; cyc <= '0; cyc_run <= '0;
      rowf_h <= '0; rowf_t <= '0; rowf_n <= '0; gf_h <= '0; gf_t <= '0; gf_n <= '0;
      for (int c = 0; c < S; c++) begin rq_n[c] <= '0; rq_h[c] <= '0; rq_t[c] <= '0; end
    end else begin
      done <= 1'b0;
      if (start && !busy) begin
        run <= 1'b1; busy <= 1'b1; n_in <= '0; n_out <= '0; inflight <= '0; cyc <= 32'd1;
        sxq <= f_mul(sx, 32'h3D80_0000);                               // s_x * 2^-4 (one rounding, as the golden)
        rowf_h <= '0; rowf_t <= '0; rowf_n <= '0; gf_h <= '0; gf_t <= '0; gf_n <= '0;
      end else if (run) begin
        cyc <= cyc + 32'd1;
        if (b_fin && n_out + 11'd1 == n_rows) begin run <= 1'b0; busy <= 1'b0; done <= 1'b1; cyc_run <= cyc; end
        if (b_fin) n_out <= n_out + 11'd1;
      end
      if (take) begin
        n_in <= n_in + 11'd1;
        rowf[rowf_t] <= rl_row; rowf_t <= rowf_t + 5'd1;
        for (int c = 0; c < S; c++) begin
          rq[c][rq_t[c]] <= {(n_in[1:0] == 2'(c)), rl_row}; rq_t[c] <= rq_t[c] + 2'd1;
        end
      end
      inflight <= inflight + {5'd0, take} - {5'd0, b_fin};
      rowf_n   <= rowf_n + {5'd0, take} - {5'd0, a_pop};
      if (a_pop) rowf_h <= rowf_h + 5'd1;
      if (lane_out) begin gf[gf_t] <= lane_g; gf_t <= gf_t + 5'd1; end
      gf_n <= gf_n + {5'd0, lane_out} - {5'd0, a_pop};
      if (a_pop) gf_h <= gf_h + 5'd1;
      for (int c = 0; c < S; c++) begin
        rq_n[c] <= rq_n[c] + {2'd0, take} - {2'd0, rq_pop[c]};
        if (rq_pop[c]) rq_h[c] <= rq_h[c] + 2'd1;
      end
    end
  end

  // ======================= slices =======================
  logic [S*80-1:0] sc_hd; logic [S*44-1:0] pf_hd;   // FIFO heads per slice
  logic [S-1:0] sc_ne, pf_ne;                         // FIFO not empty
  logic [S-1:0] sc_pop_v, pf_pop_v;
  logic [S-1:0] err_v;
  genvar gc;
  generate for (gc = 0; gc < S; gc++) begin : g_sl
    // ---- x words of this slice (Q chunk gc = columns 256 gc .. 256 gc + 255) ----
    logic [127:0] xw [0:15];
    always_ff @(posedge clk) if (x_we && x_addr[5:4] == 2'(gc)) xw[x_addr[3:0]] <= x_wdata;
    // ---- AR issue ----
    logic        ph;                         // 0: next AR is the scale read (if the entry has one), 1: the Q read
    logic [4:0]  outst;                      // reads issued - rlast received
    logic        kq [0:31]; logic [4:0] kq_h, kq_t;   // kind FIFO: 1 = Q read, 0 = scale read
    wire  [18:0] ent = rq[gc][rq_h[gc]];
    wire         has = (rq_n[gc] != 3'd0);
    wire         do_sc = has && ent[18] && !ph;
    wire  [1:0]  chunk = (FAULT == 7) ? 2'(3 - gc) : 2'(gc);
    assign arvalid[gc] = has && (outst < OUT);
    assign araddr[32*gc +: 32] = do_sc ? (sc_base + {10'd0, ent[17:0], 4'd0}) : (q_base + {4'd0, ent[17:0], chunk, 8'd0});
    assign arlen[4*gc +: 4] = do_sc ? 4'd0 : 4'd15;
    wire   ar_hs = arvalid[gc] && arready[gc];
    assign rq_pop[gc] = ar_hs && !do_sc;
    wire   r_hs = rvalid[gc] && rready[gc];
    wire   r_kind = kq[kq_h];
    always_ff @(posedge clk or negedge rst_n) begin
      if (!rst_n) begin ph <= 1'b0; outst <= '0; kq_h <= '0; kq_t <= '0; end
      else begin
        if (ar_hs) begin ph <= do_sc; kq[kq_t] <= !do_sc; kq_t <= kq_t + 5'd1; end
        outst <= outst + {4'd0, ar_hs} - {4'd0, r_hs && rlast[gc]};
        if (r_hs && rlast[gc]) kq_h <= kq_h + 5'd1;
      end
    end
    // ---- R beats: rready only while both output FIFOs have room for what is in the pipeline ----
    logic [79:0] scf [0:3]; logic [2:0] sc_n; logic [1:0] sc_h, sc_t;
    logic [43:0] pf  [0:3]; logic [2:0] pf_n; logic [1:0] pf_h, pf_t;
    assign sc_hd[80*gc +: 80] = scf[sc_h]; assign pf_hd[44*gc +: 44] = pf[pf_h];
    assign sc_ne[gc] = (sc_n != 3'd0);     assign pf_ne[gc] = (pf_n != 3'd0);
    assign rready[gc] = (pf_n <= 3'd2) && (sc_n <= 3'd2);
    assign err_v[gc] = r_hs && (rresp[2*gc +: 2] != 2'd0);
    logic [3:0]  bcnt;                       // Q beat index within the read
    logic        v1, k1; logic [3:0] b1; logic [127:0] d1, x1;
    always_ff @(posedge clk or negedge rst_n) begin
      if (!rst_n) begin bcnt <= '0; v1 <= 1'b0; end
      else begin
        v1 <= r_hs && r_kind; k1 <= r_kind;
        if (r_hs && r_kind) begin
          b1 <= bcnt; d1 <= rdata[128*gc +: 128];
          x1 <= xw[(FAULT == 1 && gc == 2) ? (bcnt + 4'd1) : bcnt];
          bcnt <= bcnt + 4'd1;
        end
      end
    end
    // stage 1 -> 2: 16 products (8 b x 8 b signed), registered
    logic signed [15:0] pr [0:15]; logic v2; logic [3:0] b2;
    always_ff @(posedge clk or negedge rst_n) begin
      if (!rst_n) v2 <= 1'b0;
      else begin
        v2 <= v1; b2 <= b1;
        for (int j = 0; j < 16; j++) pr[j] <= $signed(d1[8*j +: 8]) * $signed(x1[8*j +: 8]);
      end
    end
    // stage 2: adder tree + group accumulators; push {P_g1, P_g0} after beat 15
    logic signed [19:0] bs;
    always_comb begin bs = '0; for (int j = 0; j < 16; j++) bs = bs + 20'(pr[j]); end
    logic signed [21:0] acc, g0;
    wire  close0 = (FAULT == 2) ? (b2 == 4'd8) : (b2 == 4'd7);
    wire  open1  = (FAULT == 2) ? (b2 == 4'd9) : (b2 == 4'd8);
    wire  pf_push = v2 && (b2 == 4'd15);
    wire  sc_push = r_hs && !r_kind;
    always_ff @(posedge clk or negedge rst_n) begin
      if (!rst_n) begin acc <= '0; pf_n <= '0; pf_h <= '0; pf_t <= '0; sc_n <= '0; sc_h <= '0; sc_t <= '0; end
      else begin
        if (v2) begin
          if (b2 == 4'd0 || open1) acc <= 22'(bs); else acc <= acc + 22'(bs);
          if (close0) g0 <= acc + 22'(bs);
        end
        if (pf_push) begin pf[pf_t] <= {acc + 22'(bs), g0}; pf_t <= pf_t + 2'd1; end
        pf_n <= pf_n + {2'd0, pf_push} - {2'd0, pf_pop_v[gc]};
        if (pf_pop_v[gc]) pf_h <= pf_h + 2'd1;
        if (sc_push) begin scf[sc_t] <= rdata[128*gc +: 80]; sc_t <= sc_t + 2'd1; end
        sc_n <= sc_n + {2'd0, sc_push} - {2'd0, sc_pop_v[gc]};
        if (sc_pop_v[gc]) sc_h <= sc_h + 2'd1;
      end
    end
  end endgenerate

  // ======================= stage A: y2 = sum_g s8_g * P_g (row order) =======================
  logic [1:0]  ka;                          // list index mod 4 of the next row (selects the scale slice)
  logic        a_busy; logic [3:0] a_i;
  logic signed [21:0] ap [0:7]; logic [7:0] as8 [0:7]; logic [15:0] aS; logic [17:0] arow; logic [16:0] ag;
  logic signed [35:0] aacc;
  logic        ab_full;                      // A -> B register occupied
  logic signed [35:0] by2; logic [15:0] bS; logic [17:0] brow; logic [16:0] bg;
  logic        pf_all, sc_ok;
  wire  [79:0] sc_sel = sc_hd[80*ka +: 80];
  always_comb begin
    pf_all = &pf_ne;
    sc_ok = sc_ne[ka];
  end
  assign a_pop = run && !a_busy && pf_all && sc_ok && (rowf_n != 6'd0) && (gf_n != 6'd0);
  always_comb begin
    pf_pop_v = '0; sc_pop_v = '0;
    if (a_pop) begin pf_pop_v = {S{1'b1}}; sc_pop_v[ka] = 1'b1; end
  end
  logic a_hand;                              // stage A result moves to the A -> B register
  assign a_hand = a_busy && (a_i == 4'd8) && !ab_full;
  logic b_take;
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin ka <= '0; a_busy <= 1'b0; a_i <= '0; ab_full <= 1'b0; end
    else begin
      if (start && !busy) ka <= '0;
      if (a_pop) begin
        a_busy <= 1'b1; a_i <= '0; aacc <= '0; ka <= ka + 2'd1;
        for (int c = 0; c < S; c++) begin
          ap[2*c]   <= $signed(pf_hd[44*c +: 22]);
          ap[2*c+1] <= $signed(pf_hd[44*c + 22 +: 22]);
        end
        for (int g = 0; g < 8; g++) as8[g] <= (FAULT == 8) ? sc_sel[8*(7-g) +: 8] : sc_sel[8*g +: 8];
        aS <= sc_sel[79:64]; arow <= rowf[rowf_h]; ag <= gf[gf_h];
      end else if (a_busy && a_i != 4'd8) begin
        aacc <= aacc + 36'($signed({1'b0, as8[a_i[2:0]]}) * ap[a_i[2:0]]);
        a_i <= a_i + 4'd1;
      end
      if (a_hand) begin a_busy <= 1'b0; by2 <= aacc; bS <= aS; brow <= arow; bg <= ag; end
      ab_full <= (ab_full && !b_take) || a_hand;
    end
  end

  // ======================= stage B: fp32 final scale, Gumbel score, pick =======================
  logic [2:0]  bst;                          // 0 idle, 1 c / a, 2 z, 3 t, 4 sc, 5 emit
  logic [31:0] fa, fc, fz, ft, fsc, fg;
  logic [17:0] row_b;
  logic        have;                         // a best row exists
  logic [32:0] bkey;
  assign b_take = (bst == 3'd0) && ab_full;
  assign z_valid = (bst == 3'd5);
  assign z_word  = {14'd0, row_b, fz};
  assign b_fin   = z_valid && z_ready;
  wire  [32:0] nkey = f_key(fsc);
  wire         better = !have || (nkey > bkey) || (nkey == bkey && ((FAULT == 5) ? (row_b > tok_row) : (row_b < tok_row)));
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin bst <= '0; have <= 1'b0; tok_row <= '0; best_sc <= '0; best_z <= '0; bkey <= '0; err <= 1'b0; end
    else begin
      if (start && !busy) begin have <= 1'b0; err <= 1'b0; end
      if (|err_v) err <= 1'b1;
      case (bst)
        3'd0: if (b_take) begin
                fa <= f_i2f(40'(by2), 0); fc <= f_mul(sxq, f_h2f(bS)); row_b <= brow;
                fg <= f_i2f(40'($signed(bg)), (FAULT == 6) ? -10 : -11);
                bst <= 3'd1;
              end
        3'd1: begin fz <= f_mul(fa, fc); bst <= 3'd2; end
        3'd2: begin ft <= f_mul(fz, invt); bst <= gumbel_en ? 3'd3 : 3'd4; if (!gumbel_en) fsc <= fz; end
        3'd3: begin fsc <= f_add(ft, fg); bst <= 3'd4; end
        3'd4: begin
                if (better) begin have <= 1'b1; bkey <= nkey; tok_row <= row_b; best_sc <= fsc; best_z <= fz; end
                bst <= 3'd5;
              end
        3'd5: if (z_ready) bst <= 3'd0;
        default: bst <= 3'd0;
      endcase
    end
  end
endmodule
