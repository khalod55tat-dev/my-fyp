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
// fp32 operators: RNE, flush-to-zero results (A3 §7.5). Run 36: stage B is a free-running 18-cycle pipeline of
// registered operators (bs_fp_mul 3, bs_fp_i2f 4, bs_fp_add 7 cycles; module definitions at the end of this file) with an
// 8-entry result FIFO and credits (no stall enable); the Run-31 single-cycle functions (41 LUT levels) are gone.
// 24 Dec 2026: every small FIFO memory (rowf, gf, rq, kq, scf, pf) is written in its own clocked block without the
// asynchronous reset, so synthesis maps it to LUTRAM; before, those writes sat in reset blocks and became flip-flops
// with 32:1 read muxes (found with the BitSieve-FPGA-LLM-Decoding S05 router change).
// FAULT (planted, negative controls): 1 slice-2 x word index + 1   2 group 0 closed one beat late   3 i2f truncates
// 4 fmul truncates   5 ties -> higher row   6 g scaled by 2^-10   7 slice c reads Q chunk 3 - c   8 s8 groups reversed
// 9 fp16 subnormal S_i flushed to zero (71 % of the real head's S_i are fp16 subnormals: the conversion must be exact)
// Run 36: 10 stage-B credit check off (result FIFO overruns under result back-pressure)   11 g delay line one cycle short
// (11 is not observable: stage A holds by2 / bS / bg for >= 9 cycles per row, so a skew < 9 cycles reads the same row)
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
  // Run 36: f_mul / f_add / f_i2f (single-cycle, 41 LUT levels in stage B) replaced by the pipelined operators
  // bs_fp_mul / bs_fp_add / bs_fp_i2f below (bit-exact; the old functions are kept as the reference in
  // sim/2026-12-24_run36_refine_pipe/sv/fp_ref_funcs.svh). s_x * 2^-4 is an exact exponent subtraction (f_q4).
  function automatic logic [31:0] f_q4(input logic [31:0] a);    // = f_mul(a, 2^-4) for every a (FTZ, RNE)
    f_q4 = (a[30:23] <= 8'd4) ? {a[31], 31'd0} : {a[31], a[30:23] - 8'd4, a[22:0]};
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
  assign rl_ready = run && !all_in && (inflight < 6'(RF)) && !rq_full;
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

  always_ff @(posedge clk) begin                                       // FIFO memories (no reset)
    if (take) begin
      rowf[rowf_t] <= rl_row;
      for (int c = 0; c < S; c++) rq[c][rq_t[c]] <= {(n_in[1:0] == 2'(c)), rl_row};
    end
    if (lane_out) gf[gf_t] <= lane_g;
  end

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      run <= 1'b0; busy <= 1'b0; done <= 1'b0; n_in <= '0; n_out <= '0; inflight <= '0; sxq <= '0; cyc <= '0; cyc_run <= '0;
      rowf_h <= '0; rowf_t <= '0; rowf_n <= '0; gf_h <= '0; gf_t <= '0; gf_n <= '0;
      for (int c = 0; c < S; c++) begin rq_n[c] <= '0; rq_h[c] <= '0; rq_t[c] <= '0; end
    end else begin
      done <= 1'b0;
      if (start && !busy) begin
        run <= 1'b1; busy <= 1'b1; n_in <= '0; n_out <= '0; inflight <= '0; cyc <= 32'd1;
        sxq <= f_q4(sx);                                               // s_x * 2^-4 (= the golden's one rounding: exact)
        rowf_h <= '0; rowf_t <= '0; rowf_n <= '0; gf_h <= '0; gf_t <= '0; gf_n <= '0;
      end else if (run) begin
        cyc <= cyc + 32'd1;
        if (b_fin && n_out + 11'd1 == n_rows) begin run <= 1'b0; busy <= 1'b0; done <= 1'b1; cyc_run <= cyc; end
        if (b_fin) n_out <= n_out + 11'd1;
      end
      if (take) begin
        n_in <= n_in + 11'd1;
        rowf_t <= rowf_t + 5'd1;
        for (int c = 0; c < S; c++) rq_t[c] <= rq_t[c] + 2'd1;
      end
      inflight <= inflight + {5'd0, take} - {5'd0, b_fin};
      rowf_n   <= rowf_n + {5'd0, take} - {5'd0, a_pop};
      if (a_pop) rowf_h <= rowf_h + 5'd1;
      if (lane_out) gf_t <= gf_t + 5'd1;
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
    assign arvalid[gc] = has && (outst < 5'(OUT));
    assign araddr[32*gc +: 32] = do_sc ? (sc_base + {10'd0, ent[17:0], 4'd0}) : (q_base + {4'd0, ent[17:0], chunk, 8'd0});
    assign arlen[4*gc +: 4] = do_sc ? 4'd0 : 4'd15;
    wire   ar_hs = arvalid[gc] && arready[gc];
    assign rq_pop[gc] = ar_hs && !do_sc;
    wire   r_hs = rvalid[gc] && rready[gc];
    wire   r_kind = kq[kq_h];
    always_ff @(posedge clk) if (ar_hs) kq[kq_t] <= !do_sc;
    always_ff @(posedge clk or negedge rst_n) begin
      if (!rst_n) begin ph <= 1'b0; outst <= '0; kq_h <= '0; kq_t <= '0; end
      else begin
        if (ar_hs) begin ph <= do_sc; kq_t <= kq_t + 5'd1; end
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
    always_ff @(posedge clk) begin
      if (pf_push) pf[pf_t] <= {acc + 22'(bs), g0};
      if (sc_push) scf[sc_t] <= rdata[128*gc +: 80];
    end
    always_ff @(posedge clk or negedge rst_n) begin
      if (!rst_n) begin acc <= '0; pf_n <= '0; pf_h <= '0; pf_t <= '0; sc_n <= '0; sc_h <= '0; sc_t <= '0; end
      else begin
        if (v2) begin
          if (b2 == 4'd0 || open1) acc <= 22'(bs); else acc <= acc + 22'(bs);
          if (close0) g0 <= acc + 22'(bs);
        end
        if (pf_push) pf_t <= pf_t + 2'd1;
        pf_n <= pf_n + {2'd0, pf_push} - {2'd0, pf_pop_v[gc]};
        if (pf_pop_v[gc]) pf_h <= pf_h + 2'd1;
        if (sc_push) sc_t <= sc_t + 2'd1;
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

  // ======================= stage B: fp32 final scale, Gumbel score, pick (Run 36: pipelined) =======================
  // Free-running pipeline (no stall enable): a row enters at b_take (t0) only if the output FIFO has a credit for it.
  //   t0+1  hS = fp16 -> fp32 (S_i)                          t0+4  fa = fp32(y2), fc = sxq * hS, fg = fp32(g) 2^-11
  //   t0+7  fz = fa * fc                                     t0+10 ft = fz * 1/T
  //   t0+17 fs = ft + fg (Gumbel) or fz (greedy)             t0+18 key / compare / pick, result word -> FIFO
  localparam int BQ = 8;                     // output FIFO entries = credits (rows in stage B + words not yet taken)
  logic [3:0]  bcred;                        // rows in stage B + FIFO entries
  assign b_take = ab_full && ((FAULT == 10) || (bcred < 4'(BQ)));   // FAULT 10: credit check off
  logic [31:0] hS, fa, fc, fz, ft, fg, fs_add;
  logic [31:0] fg_d [0:5];                   // fg t0+4 -> t0+10
  logic [31:0] fz_d [0:9];                   // fz t0+7 -> t0+17
  logic [17:0] row_d [0:16];                 // brow t0 -> t0+17
  logic [16:0] vb;                           // valid t0 -> t0+17
  always_ff @(posedge clk) begin
    hS <= f_h2f(bS);
    fg_d[0] <= fg; for (int i = 1; i < 6; i++) fg_d[i] <= fg_d[i-1];
    fz_d[0] <= fz; for (int i = 1; i < 10; i++) fz_d[i] <= fz_d[i-1];
    row_d[0] <= brow; for (int i = 1; i < 17; i++) row_d[i] <= row_d[i-1];
  end
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) vb <= '0; else vb <= {vb[15:0], b_take};
  end
  bs_fp_i2f #(.EX(0), .FAULT(FAULT))                         u_ia (.clk, .v(40'(by2)),          .y(fa));
  bs_fp_i2f #(.EX((FAULT == 6) ? -10 : -11), .FAULT(FAULT)) u_ig (.clk, .v(40'($signed(bg))),  .y(fg));
  bs_fp_mul #(.FAULT(FAULT)) u_mc (.clk, .a(sxq), .b(hS),   .y(fc));
  bs_fp_mul #(.FAULT(FAULT)) u_mz (.clk, .a(fa),  .b(fc),   .y(fz));
  bs_fp_mul #(.FAULT(FAULT)) u_mt (.clk, .a(fz),  .b(invt), .y(ft));
  bs_fp_add                  u_ad (.clk, .a(ft),  .b((FAULT == 11) ? fg_d[4] : fg_d[5]), .y(fs_add));  // FAULT 11: g one cycle early
  // key stage (t0+17 -> t0+18)
  logic        k_v; logic [32:0] k_key; logic [31:0] k_sc, k_z; logic [17:0] k_row;
  wire  [31:0] fs = gumbel_en ? fs_add : fz_d[9];
  always_ff @(posedge clk) begin k_key <= f_key(fs); k_sc <= fs; k_z <= fz_d[9]; k_row <= row_d[16]; end
  always_ff @(posedge clk or negedge rst_n) begin if (!rst_n) k_v <= 1'b0; else k_v <= vb[16]; end
  // compare / pick (t0+18) and the output FIFO
  logic        have;                         // a best row exists
  logic [32:0] bkey;
  logic [49:0] zf [0:BQ-1]; logic [2:0] zf_h, zf_t; logic [3:0] zf_n;
  assign z_valid = (zf_n != 4'd0);
  assign z_word  = {14'd0, zf[zf_h]};
  assign b_fin   = z_valid && z_ready;
  wire         better = !have || (k_key > bkey) || (k_key == bkey && ((FAULT == 5) ? (k_row > tok_row) : (k_row < tok_row)));
  always_ff @(posedge clk) if (k_v) zf[zf_t] <= {k_row, k_z};
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin have <= 1'b0; tok_row <= '0; best_sc <= '0; best_z <= '0; bkey <= '0; err <= 1'b0;
                      bcred <= '0; zf_h <= '0; zf_t <= '0; zf_n <= '0; end
    else begin
      if (start && !busy) begin have <= 1'b0; err <= 1'b0; end
      if (|err_v) err <= 1'b1;
      if (k_v && better) begin have <= 1'b1; bkey <= k_key; tok_row <= k_row; best_sc <= k_sc; best_z <= k_z; end
      if (k_v) zf_t <= zf_t + 3'd1;
      if (b_fin) zf_h <= zf_h + 3'd1;
      zf_n  <= zf_n  + {3'd0, k_v}    - {3'd0, b_fin};
      bcred <= bcred + {3'd0, b_take} - {3'd0, b_fin};
    end
  end
endmodule

// ---------------------------------------------------------------------------------------------------------------------
// Run 36: pipelined fp32 operators of the A3 §7.5 mode (RNE, flush-to-zero inputs and results, no FMA) for the
// bs_refine stage B. Free-running (no clock enable, no reset): the caller tracks validity with its own shift register.
// Bit-exact with the Run-31 single-cycle functions f_mul / f_i2f / f_add (sim/2026-12-24_run36_refine_pipe/sv/tb_fp_equiv.sv).
//   bs_fp_mul  latency 3: M1 product (DSP) + exponent sum | M2 normalise select, guard / sticky | M3 round, FTZ, pack
//   bs_fp_i2f  latency 4: I1 |v| | I2 leading-zero count | I3 normalise shift, guard / sticky | I4 round, pack
//   bs_fp_add  latency 7: A1 FTZ + magnitude swap | A2 exponent difference | A3 align + sticky | A4 add / sub |
//                         A5 leading-zero count | A6 normalise shift | A7 round, pack
// ---------------------------------------------------------------------------------------------------------------------
module bs_fp_mul #(parameter int FAULT = 0) (     // FAULT 4: no rounding increment (truncate)
  input  logic        clk,
  input  logic [31:0] a, b,
  output logic [31:0] y
);
  logic        s1, z1; logic [9:0] e1; logic [47:0] p1;
  logic        s2, z2, u2; logic [9:0] e2; logic [23:0] m2;
  always_ff @(posedge clk) begin
    // M1
    s1 <= a[31] ^ b[31];
    z1 <= (a[30:23] == 8'd0) || (b[30:23] == 8'd0);
    e1 <= {2'b0, a[30:23]} + {2'b0, b[30:23]} - 10'd127;
    p1 <= {1'b1, a[22:0]} * {1'b1, b[22:0]};
    // M2
    s2 <= s1; z2 <= z1;
    if (p1[47]) begin m2 <= p1[47:24]; e2 <= e1 + 10'd1; u2 <= (FAULT == 4) ? 1'b0 : (p1[23] && ((|p1[22:0]) || p1[24])); end
    else        begin m2 <= p1[46:23]; e2 <= e1;         u2 <= (FAULT == 4) ? 1'b0 : (p1[22] && ((|p1[21:0]) || p1[23])); end
  end
  // M3
  logic [24:0] mr; logic [9:0] e3; logic [22:0] f3;
  always_comb begin
    mr = {1'b0, m2} + {24'd0, u2};
    e3 = e2 + {9'd0, mr[24]};
    f3 = mr[24] ? mr[23:1] : mr[22:0];
  end
  always_ff @(posedge clk) begin
    if (z2 || e3[9] || e3 == 10'd0) y <= {s2, 31'd0};
    else if (e3 >= 10'd255)        y <= {s2, 8'hFF, 23'd0};
    else                           y <= {s2, e3[7:0], f3};
  end
endmodule

module bs_fp_i2f #(parameter int EX = 0, parameter int FAULT = 0) (   // y = fp32(v * 2^EX); FAULT 3: truncate
  input  logic               clk,
  input  logic signed [39:0] v,
  output logic [31:0]        y
);
  logic        s1; logic [39:0] m1;
  logic        s2, n2; logic [39:0] m2; logic [5:0] lz2;
  logic        s3, n3, g3, t3; logic [23:0] t3m; logic signed [10:0] e3;
  // leading-zero count as a flat one-hot encoder (a priority loop maps to a 40-deep mux chain, cf. Run 19)
  logic [5:0]  lz; logic [39:0] oh;
  always_comb begin
    for (int i = 0; i < 40; i++) oh[i] = m1[i] && !(|(m1 & ({40{1'b1}} << (i + 1))));
    for (int k = 0; k < 6; k++) begin
      lz[k] = 1'b0;
      for (int i = 0; i < 40; i++) if ((((39 - i) >> k) & 1) != 0) lz[k] = lz[k] | oh[i];
    end
  end
  always_ff @(posedge clk) begin
    // I1
    s1 <= v[39]; m1 <= v[39] ? (~v + 40'd1) : v;
    // I2
    s2 <= s1; n2 <= |m1; m2 <= m1; lz2 <= lz;
  end
  logic [39:0] sh;
  always_comb sh = m2 << lz2;                                          // leading one at bit 39
  always_ff @(posedge clk) begin
    // I3
    s3 <= s2; n3 <= n2;
    t3m <= sh[39:16]; g3 <= sh[15]; t3 <= |sh[14:0];
    e3 <= 11'sd166 + 11'(EX) - $signed({5'd0, lz2});                   // p + 127 + EX, p = 39 - lz
  end
  // I4
  logic up; logic [24:0] mr; logic signed [11:0] e4;
  always_comb begin
    up = (FAULT == 3) ? 1'b0 : (g3 && (t3 || t3m[0]));
    mr = {1'b0, t3m} + {24'd0, up};
    e4 = 12'(e3) + {11'd0, mr[24]};
  end
  always_ff @(posedge clk) begin
    if (!n3)            y <= 32'd0;
    else if (e4 <= 0)   y <= {s3, 31'd0};
    else                y <= {s3, e4[7:0], mr[24] ? mr[23:1] : mr[22:0]};
  end
endmodule

module bs_fp_add (
  input  logic        clk,
  input  logic [31:0] a, b,
  output logic [31:0] y
);
  // A1: flush denormal inputs, |x| >= |y|
  logic [31:0] x1, y1, ax, by;
  always_comb begin
    ax = (a[30:23] == 8'd0) ? 32'd0 : a;
    by = (b[30:23] == 8'd0) ? 32'd0 : b;
  end
  always_ff @(posedge clk) begin
    if (by[30:0] > ax[30:0]) begin x1 <= by; y1 <= ax; end else begin x1 <= ax; y1 <= by; end
  end
  // A2: special case (y = 0), exponent difference
  logic        sp2, sg2, sb2; logic [31:0] spv2; logic [7:0] d2; logic [22:0] fx2, fy2; logic [7:0] ex2;
  always_ff @(posedge clk) begin
    sp2  <= (y1[30:0] == 31'd0);
    spv2 <= (x1[30:0] == 31'd0) ? {x1[31] & y1[31], 31'd0} : x1;
    d2   <= x1[30:23] - y1[30:23];
    sg2  <= x1[31]; sb2 <= (x1[31] != y1[31]);
    fx2  <= x1[22:0]; fy2 <= y1[22:0]; ex2 <= x1[30:23];
  end
  // A3: align the smaller operand (sticky in bit 0)
  logic [26:0] my, sh;
  always_comb begin
    my = {1'b1, fy2, 3'b000};
    if (d2 >= 8'd27) sh = 27'd1;
    else begin sh = my >> d2; if ((my & ((27'd1 << d2) - 27'd1)) != 27'd0) sh[0] = 1'b1; end
  end
  logic        sp3, sg3, sb3; logic [31:0] spv3; logic [26:0] mx3, sh3; logic [7:0] ex3;
  always_ff @(posedge clk) begin
    sp3 <= sp2; spv3 <= spv2; sg3 <= sg2; sb3 <= sb2; ex3 <= ex2;
    mx3 <= {1'b1, fx2, 3'b000}; sh3 <= sh;
  end
  // A4: add / subtract
  logic        sp4, sg4; logic [31:0] spv4; logic [27:0] s4; logic [7:0] ex4;
  always_ff @(posedge clk) begin
    sp4 <= sp3; spv4 <= spv3; sg4 <= sg3; ex4 <= ex3;
    s4 <= sb3 ? ({1'b0, mx3} - {1'b0, sh3}) : ({1'b0, mx3} + {1'b0, sh3});
  end
  // A5: leading-zero count (or the carry-out case)
  logic [4:0] lz; logic [26:0] oh;
  always_comb begin
    for (int i = 0; i < 27; i++) oh[i] = s4[i] && !(|(s4[26:0] & ({27{1'b1}} << (i + 1))));
    for (int k = 0; k < 5; k++) begin
      lz[k] = 1'b0;
      for (int i = 0; i < 27; i++) if ((((26 - i) >> k) & 1) != 0) lz[k] = lz[k] | oh[i];
    end
  end
  logic        sp5, sg5, c5, z5; logic [31:0] spv5; logic [27:0] s5; logic [4:0] lz5; logic [7:0] ex5;
  always_ff @(posedge clk) begin
    sp5 <= sp4; spv5 <= spv4; sg5 <= sg4; ex5 <= ex4; s5 <= s4;
    c5 <= s4[27]; z5 <= (s4 == 28'd0); lz5 <= lz;
  end
  // A6: normalise
  logic        sp6, sg6, z6; logic [31:0] spv6; logic [26:0] n6; logic [9:0] e6;
  always_ff @(posedge clk) begin
    sp6 <= sp5; spv6 <= spv5; sg6 <= sg5; z6 <= z5;
    if (c5) begin n6 <= {s5[27:2], s5[1] | s5[0]}; e6 <= {2'b0, ex5} + 10'd1; end
    else    begin n6 <= s5[26:0] << lz5;           e6 <= {2'b0, ex5} - {5'd0, lz5}; end
  end
  // A7: round to nearest even, FTZ, pack
  logic up; logic [24:0] mr; logic [9:0] e7;
  always_comb begin
    up = n6[2] && (n6[1] || n6[0] || n6[3]);
    mr = {1'b0, n6[26:3]} + {24'd0, up};
    e7 = e6 + {9'd0, mr[24]};
  end
  always_ff @(posedge clk) begin
    if (sp6)                         y <= spv6;
    else if (z6)                     y <= 32'd0;
    else if (e7[9] || e7 == 10'd0)   y <= {sg6, 31'd0};
    else if (e7 >= 10'd255)          y <= {sg6, 8'hFF, 23'd0};
    else                             y <= {sg6, e7[7:0], mr[24] ? mr[23:1] : mr[22:0]};
  end
endmodule
