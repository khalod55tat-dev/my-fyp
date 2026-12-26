// bs_lanes.sv -- BitSieve A3.1 operand table + 64 lanes + scale stage (drain) + partial-y buffers, one replay slice
// (A3 §6.5, §6.6), RTL block 5-6 (Run 21, 2026-12-13; lane pipeline Run 33).
//
//   router beats (SC / operand, labelled) --> [accept: x RAM read] --> S1: x bank select --> SA: operand bus {0,x,2x,3x}
//   registered, keep decision --> SB: 64 x (decode LUT, 4:1 select, <<2, XOR for -) into a 17-b operand register
//   --> SC: ONE 25-b add per lane (old word + operand, the carry-in for - and the P-plane 4-bit offset are folded
//   into the operand), write acc[bank][beat] --> at group end: bank swap + drain.
//   One accumulator per row holds a = 16*acc0 + acc1 directly (v4, Run 21): P-plane contributions enter 4 bits up.
//   Run 33 (2026-12-22): one adder per lane + 2 pipeline stages, adopted from the Opus 5.6 review prototype
//   (sim/2026-12-22_review_opus56/bs_lanes_review.sv). The Run-21..32 lane described 2 adds + a carry add per lane
//   (Yosys 11 286 -> 7 769 LUT per slice [est]); +2 cycles of latency per group end, every result bit-exact.
//   drain (256 cycles, 4 rows/cycle, 4 multipliers = 4 DSP48): y_par[row] += s8[row] * a
//   partial y: 2 parities (tile parity, ping-pong) x 4 banks (one per multiplier) x 256 x 36 b; one read port for the reduce.
//
// Memories (all written by whole 64-lane words, so every lane uses the same address):
//   x RAM     4096 x {tier[1:0], x[7:0]}, registered read (BRAM18); written by the front-end tier stage (here: x_we).
//   acc       32 words ({bank, beat}) x 64 lanes x 24 b, 1 write + 2 async reads (lane RMW, drain) -> LUTRAM
//             (v1 had acc0 + acc1 at 20 b each: 40 b per row; 24 b covers the analytic worst case of 23 b).
//   fresh flags 2 x 16 (bank, beat): a word not yet written in this group reads as 0 (no clearing pass).
//   sign latch 16 x 64 flops (P0 sets it, P1 of the same column uses it 16 beats later).
//   s8 buffer 4 banks x 32 words ({bank, beat}) x 128 b (LUTRAM): SC beat with rows 16w..16w+15 -> bank w mod 4.
//   partial y 2 x 4 x 256 x 36 b (8 x RAMB18 SDP); a parity's content is valid only after its first drain in that tile
//   (yval flag), so the reduce needs no clearing pass either.
// Stall rule (STALL_SCALE): a group-end beat is held while the previous drain still runs (the bank it will swap to
// is not empty yet).
// Run 41 (2026-12-26): input hs (tile height h = 1024 >> hs, descriptor w6[27:26]): a unit drains h/4 addresses
// (beats 0 .. h/64 - 1); everything else is unchanged because rows, beats and banks are already indexed from 0.
// FAULT (verification only): 7 = P1 ignores the latched sign, 8 = drain uses the s8 byte of the next row,
//                            9 = partial y never "fresh" (adds onto the tile-2 leftovers).
`timescale 1ns/1ps
module bs_lanes #(
  parameter int FAULT = 0
) (
  input  logic          clk,
  input  logic          rst_n,
  input  logic          start,         // matrix start
  input  logic          promo_en,
  input  logic [1:0]    hs = 2'd0,      // Run 41: tile height h = 1024 >> hs (drain h/4 cycles)
  // x / tier write port (front-end)
  input  logic          x_we,
  input  logic [11:0]   x_wa,
  input  logic [9:0]    x_wd,          // {tier[1:0], x[7:0]}
  // Run 22: 4-column write port (the front-end's pass-2 tier word: columns 4*x_wa4 + k, k = 0..3, in x_wd4[10k +: 10])
  input  logic          x_we4,
  input  logic [9:0]    x_wa4,
  input  logic [39:0]   x_wd4,
  // labelled beats from the router
  input  logic          i_valid,
  output logic          i_ready,
  input  logic [1:0]    i_kind,        // 0 SC, 1 operand
  input  logic [127:0]  i_data,
  input  logic [1:0]    i_pt,          // 0 P0, 1 P1, 2 R0, 3 R1
  input  logic [11:0]   i_col,
  input  logic [3:0]    i_beat,
  input  logic [9:0]    i_row,         // SC: first row of the 16 s8 bytes
  input  logic [11:0]   i_tau,
  input  logic          i_gend,
  // drain-done event (one per unit) to the reduce
  output logic          dd_valid,
  output logic [11:0]   dd_tau,
  // reduce read port: parity, row-in-bank (data the next cycle, 4 rows: row = 64*rr_addr[7:4] + 16*k + rr_addr[3:0])
  input  logic          rr_en,
  input  logic          rr_par,
  input  logic [7:0]    rr_addr,
  output logic [4*36-1:0] rr_data,
  input  logic          rr_clr,        // reduce finished parity rr_par: its partial y is free again
  // status
  output logic          busy,
  output logic [31:0]   stall_cnt,
  output logic [31:0]   beat_cnt
);
  localparam int L = 64, AW = 24, YW = 36;   // v4: one 24-b accumulator a = 16*acc0 + acc1 per row
  wire [7:0] dlast = (FAULT == 17) ? 8'd255 : (8'd255 >> hs);   // FAULT 17 (Run 41): drain always 256 addresses           // Run 41: last drain address (h/4 - 1)

  // ---------------- x / tier RAM (registered read). Run 22: 4 banks of 1024 x 10 b (bank = column mod 4), so the
  // front-end can write a whole 4-column tier word per cycle (x_we4); the 1-column port x_we is kept for testbenches.
  logic [9:0] xb0 [0:1023], xb1 [0:1023], xb2 [0:1023], xb3 [0:1023];
  logic [9:0] xq0, xq1, xq2, xq3;         // registered read of every bank (so each bank maps to one RAMB18)
  logic [9:0] xr;
  logic [1:0] xcs;                        // registered column mod 4: selects the bank after the read register
  always_ff @(posedge clk) begin
    if (x_we4 || (x_we && x_wa[1:0] == 2'd0)) xb0[x_we4 ? x_wa4 : x_wa[11:2]] <= x_we4 ? x_wd4[9:0]   : x_wd;
    if (x_we4 || (x_we && x_wa[1:0] == 2'd1)) xb1[x_we4 ? x_wa4 : x_wa[11:2]] <= x_we4 ? x_wd4[19:10] : x_wd;
    if (x_we4 || (x_we && x_wa[1:0] == 2'd2)) xb2[x_we4 ? x_wa4 : x_wa[11:2]] <= x_we4 ? x_wd4[29:20] : x_wd;
    if (x_we4 || (x_we && x_wa[1:0] == 2'd3)) xb3[x_we4 ? x_wa4 : x_wa[11:2]] <= x_we4 ? x_wd4[39:30] : x_wd;
    xq0 <= xb0[i_col[11:2]]; xq1 <= xb1[i_col[11:2]]; xq2 <= xb2[i_col[11:2]]; xq3 <= xb3[i_col[11:2]];
    xcs <= i_col[1:0];
  end
  always_comb case (xcs) 2'd0: xr = xq0; 2'd1: xr = xq1; 2'd2: xr = xq2; default: xr = xq3; endcase

  // ---------------- accept stage
  logic draining, dpend;                 // drain running / about to start
  logic fire;
  assign i_ready = !(i_gend && (draining || dpend));
  assign fire    = i_valid && i_ready;
  logic        s1_v, s1_sc, s1_ge; logic [127:0] s1_d; logic [1:0] s1_pt; logic [3:0] s1_b; logic [9:0] s1_row; logic [11:0] s1_tau;
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin s1_v <= 1'b0; s1_sc <= 1'b0; s1_ge <= 1'b0; s1_d <= '0; s1_pt <= '0; s1_b <= '0; s1_row <= '0; s1_tau <= '0; end
    else begin
      s1_v <= fire && !start;
      if (fire) begin s1_sc <= (i_kind == 2'd0); s1_ge <= i_gend; s1_d <= i_data; s1_pt <= i_pt; s1_b <= i_beat; s1_row <= i_row; s1_tau <= i_tau; end
    end
  end

  // ---------------- review variant: S1 (x bank mux) -> SA (operand bus, code) -> SB (decode, select) -> SC (one adder RMW)
  logic a_v,a_sc,a_ge,a_keep; logic [127:0] a_d; logic [1:0] a_pt; logic [3:0] a_b; logic [9:0] a_row; logic [11:0] a_tau;
  logic signed [9:0] ax1, ax2, ax3;
  logic b_v,b_sc,b_ge,b_keep; logic [127:0] b_d; logic [3:0] b_b; logic [9:0] b_row; logic [11:0] b_tau;
  wire signed [7:0] x8 = xr[7:0]; wire [1:0] tier = xr[9:8];
  wire signed [9:0] x1 = {{2{x8[7]}}, x8}; wire signed [9:0] x2 = {x8[7], x8, 1'b0};
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin a_v <= 1'b0; b_v <= 1'b0; end else begin a_v <= s1_v && !start; b_v <= a_v && !start; end
  always_ff @(posedge clk) begin
    a_sc <= s1_sc; a_ge <= s1_ge; a_d <= s1_d; a_pt <= s1_pt; a_b <= s1_b; a_row <= s1_row; a_tau <= s1_tau;
    a_keep <= (s1_pt[1] == 1'b0) ? ((tier != 2'd0) || promo_en) : (tier == 2'd2);
    ax1 <= x1; ax2 <= x2; ax3 <= x1 + x2;
    b_sc <= a_sc; b_ge <= a_ge; b_d <= a_d; b_b <= a_b; b_row <= a_row; b_tau <= a_tau; b_keep <= a_keep;
  end
  logic abank;
  logic [L*AW-1:0] accm [0:31];
  logic [15:0] fr0 [0:1];
  logic [L-1:0] sgn [0:15];
  wire [4:0] wadr = {abank, b_b};
  wire [L*AW-1:0] aold = accm[wadr];
  wire  wfresh = fr0[abank][b_b];
  logic [L*AW-1:0] anew;
  logic [L-1:0]    snew;
  wire  [L-1:0]    sold = sgn[a_b];
  genvar gl;
  generate for (gl = 0; gl < L; gl++) begin : g_lane
    logic [1:0] code, sel; logic neg, shl2; logic signed [9:0] v; logic signed [11:0] cs;
    logic [16:0] dr; logic nr; logic [AW:0] sm;                       // registered operand (17 b incl. 4 fill bits) and carry-in
    always_comb begin
      code = a_d[2*gl +: 2]; snew[gl] = code[1];
      case (a_pt)
        2'd0: begin sel = {1'b0, code[0]}; neg = code[1]; shl2 = 1'b1; end
        2'd1: begin sel = code; neg = (FAULT == 7) ? 1'b0 : sold[gl]; shl2 = 1'b0; end
        2'd2: begin sel = (code == 2'd2) ? 2'd2 : {1'b0, code != 2'd0}; neg = code[1]; shl2 = 1'b1; end
        default: begin sel = code; neg = 1'b0; shl2 = 1'b0; end
      endcase
      case (sel) 2'd0: v = '0; 2'd1: v = ax1; 2'd2: v = ax2; default: v = ax3; endcase
      cs = (shl2 ? {v, 2'b00} : {{2{v[9]}}, v}) ^ {12{neg}};
    end
    always_ff @(posedge clk) begin dr <= a_pt[1] ? {{5{cs[11]}}, cs} : {cs[11], cs, {4{neg}}}; nr <= neg; end
    always_comb begin
      sm = {(wfresh ? aold[AW*gl +: AW] : {AW{1'b0}}), 1'b1} + {{(AW-17){dr[16]}}, dr, nr};
      anew[AW*gl +: AW] = sm[AW:1];
    end
  end endgenerate
  always_ff @(posedge clk) begin
    if (b_v && !b_sc && b_keep) accm[wadr] <= anew;
    if (a_v && !a_sc && a_pt == 2'd0) sgn[a_b] <= snew;
  end

  // ---------------- s8 buffer (written by SC beats into the accumulating bank)
  logic [127:0] s8m0 [0:31], s8m1 [0:31], s8m2 [0:31], s8m3 [0:31];
  wire [5:0] s8w = b_row[9:4];           // 16-row word index 0..63
  always_ff @(posedge clk) if (b_v && b_sc) begin
    case (s8w[1:0])
      2'd0: s8m0[{abank, s8w[5:2]}] <= b_d;
      2'd1: s8m1[{abank, s8w[5:2]}] <= b_d;
      2'd2: s8m2[{abank, s8w[5:2]}] <= b_d;
      default: s8m3[{abank, s8w[5:2]}] <= b_d;
    endcase
  end

  // ---------------- bank swap, fresh flags, drain control
  logic        dbank; logic [11:0] dtau; logic [7:0] dc;    // drain bank, tile, counter
  logic [1:0]  yval;                                         // partial y parity holds data of the current tile
  logic        dfresh;
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      abank <= 1'b0; fr0[0] <= '0; fr0[1] <= '0; 
      draining <= 1'b0; dpend <= 1'b0; dbank <= 1'b0; dtau <= '0; dc <= '0; yval <= '0; dfresh <= 1'b0;
    end else if (start) begin
      abank <= 1'b0; fr0[0] <= '0; fr0[1] <= '0; 
      draining <= 1'b0; dpend <= 1'b0; dc <= '0; yval <= '0;
    end else begin
      if (fire && i_gend) dpend <= 1'b1;
      if (b_v && !b_sc && b_keep) fr0[abank][b_b] <= 1'b1;
      if (b_v && b_ge) begin                               // the group-end beat is written this cycle: swap, start the drain
        abank <= ~abank; dbank <= abank; dtau <= b_tau; dpend <= 1'b0; draining <= 1'b1; dc <= '0;
        dfresh <= (FAULT == 9) ? 1'b0 : !yval[b_tau[0]];
        yval[b_tau[0]] <= 1'b1;
      end else if (draining) begin
        dc <= dc + 8'd1;
        if (dc == dlast) begin
          draining <= 1'b0;
          fr0[dbank] <= '0;                // the drained bank reads as zero again
        end
      end
      if (rr_clr) yval[rr_par] <= 1'b0;
    end
  end

  // ---------------- drain pipeline: D0 read acc / s8 (async), D1 a, s8 registered + y read, D2 product, D3 y write
  // cycle dc: beat b = dc[7:4], lane of multiplier k = 16k + dc[3:0], row = 64b + 16k + dc[3:0], bank address = dc
  wire [4:0]  dra = {dbank, dc[7:4]};
  wire [L*AW-1:0] d0w = accm[dra];
  wire [127:0] s8r [0:3];
  assign s8r[0] = s8m0[dra]; assign s8r[1] = s8m1[dra]; assign s8r[2] = s8m2[dra]; assign s8r[3] = s8m3[dra];
  logic        e1_v, e2_v, e3_v; logic [7:0] e1_a, e2_a, e3_a; logic e1_p, e2_p, e3_p, e1_f, e2_f, e3_f;
  logic [11:0] e1_t, e2_t, e3_t;
  logic signed [24:0] e1_av [0:3];
  logic        [7:0]  e1_s8 [0:3];
  logic signed [32:0] e2_pr [0:3];
  genvar gk;
  generate for (gk = 0; gk < 4; gk++) begin : g_mul
    wire [3:0] m = dc[3:0];
    // 24 Dec 2026: 16:1 mux over words cut out at fixed offsets (idea from the BitSieve-FPGA-LLM-Decoding drain study); a
    // variable part-select with stride 24 infers a multiply-and-shift network. A case, not an array of 16 words:
    // same logic, and Icarus runs it up to 20 % faster.
    logic signed [AW-1:0] dwd;
    always_comb case (m)
      4'd0: dwd = $signed(d0w[AW*(16*gk + 0) +: AW]);
      4'd1: dwd = $signed(d0w[AW*(16*gk + 1) +: AW]);
      4'd2: dwd = $signed(d0w[AW*(16*gk + 2) +: AW]);
      4'd3: dwd = $signed(d0w[AW*(16*gk + 3) +: AW]);
      4'd4: dwd = $signed(d0w[AW*(16*gk + 4) +: AW]);
      4'd5: dwd = $signed(d0w[AW*(16*gk + 5) +: AW]);
      4'd6: dwd = $signed(d0w[AW*(16*gk + 6) +: AW]);
      4'd7: dwd = $signed(d0w[AW*(16*gk + 7) +: AW]);
      4'd8: dwd = $signed(d0w[AW*(16*gk + 8) +: AW]);
      4'd9: dwd = $signed(d0w[AW*(16*gk + 9) +: AW]);
      4'd10: dwd = $signed(d0w[AW*(16*gk + 10) +: AW]);
      4'd11: dwd = $signed(d0w[AW*(16*gk + 11) +: AW]);
      4'd12: dwd = $signed(d0w[AW*(16*gk + 12) +: AW]);
      4'd13: dwd = $signed(d0w[AW*(16*gk + 13) +: AW]);
      4'd14: dwd = $signed(d0w[AW*(16*gk + 14) +: AW]);
      default: dwd = $signed(d0w[AW*(16*gk + 15) +: AW]);
    endcase
    wire signed [AW-1:0] a0 = fr0[dbank][dc[7:4]] ? dwd : '0;
    wire [3:0] mb = (FAULT == 8) ? m + 4'd1 : m;
    always_ff @(posedge clk) begin
      e1_av[gk] <= {a0[AW-1], a0};
      e1_s8[gk] <= s8r[gk][8*mb +: 8];
      e2_pr[gk] <= e1_av[gk] * $signed({1'b0, e1_s8[gk]});
    end
  end endgenerate
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin e1_v <= 0; e2_v <= 0; e3_v <= 0; e1_a <= 0; e2_a <= 0; e3_a <= 0; e1_p <= 0; e2_p <= 0; e3_p <= 0;
      e1_f <= 0; e2_f <= 0; e3_f <= 0; e1_t <= 0; e2_t <= 0; e3_t <= 0; end
    else begin
      e1_v <= draining && !start; e1_a <= dc; e1_p <= dtau[0]; e1_f <= dfresh; e1_t <= dtau;
      e2_v <= e1_v; e2_a <= e1_a; e2_p <= e1_p; e2_f <= e1_f; e2_t <= e1_t;
      e3_v <= e2_v; e3_a <= e2_a; e3_p <= e2_p; e3_f <= e2_f; e3_t <= e2_t;
    end
  end

  // ---------------- partial y: 2 parities x 4 banks x 256 x 36 b, one write (drain) + one read (drain RMW or reduce)
  // The drain reads its parity at e1 (data at e2), the product is ready at e2 -> sum and write at e2 -> e3? Keep it
  // simple: read address at e1 (dc of e1), data valid at e2 together with the product, write y_old + p at the e2 edge.
  logic [YW-1:0] yrd [0:1][0:3];
  genvar gp, gq;
  generate for (gp = 0; gp < 2; gp++) begin : g_par
    for (gq = 0; gq < 4; gq++) begin : g_bank
      logic [YW-1:0] ym [0:255];
      wire [7:0] ra = (e1_v && e1_p == gp) ? e1_a : rr_addr;
      wire [YW-1:0] yo = e2_f ? '0 : yrd[gp][gq];
      always_ff @(posedge clk) begin
        yrd[gp][gq] <= ym[ra];
        if (e2_v && e2_p == gp) ym[e2_a] <= yo + {{(YW-33){e2_pr[gq][32]}}, e2_pr[gq]};
      end
    end
  end endgenerate
  logic          rr_q; logic rr_pq;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin rr_q <= 1'b0; rr_pq <= 1'b0; end else begin rr_q <= rr_en; rr_pq <= rr_par; end
  assign rr_data = yval[rr_pq] ? {yrd[rr_pq][3], yrd[rr_pq][2], yrd[rr_pq][1], yrd[rr_pq][0]} : '0;

  // drain done: the last product of the unit is written at the e2 edge of dc = 255
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin dd_valid <= 1'b0; dd_tau <= '0; stall_cnt <= '0; beat_cnt <= '0; end
    else begin
      dd_valid <= e2_v && (e2_a == dlast); dd_tau <= e2_t;
      if (start) begin stall_cnt <= '0; beat_cnt <= '0; end
      else begin
        if (i_valid && !i_ready) stall_cnt <= stall_cnt + 32'd1;
        if (fire) beat_cnt <= beat_cnt + 32'd1;
      end
    end
  end
  assign busy = s1_v || a_v || b_v || draining || dpend || e1_v || e2_v || e3_v;
endmodule
