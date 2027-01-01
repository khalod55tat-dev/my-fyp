// One port's slice: planner (which 256 B planes to read), 64 lanes that add one 16-byte beat per cycle,
// and a drain that scales 8 rows per cycle while the next group is already being summed.
// bs_deal hands out the 128-column groups, so every slice keeps the whole activation vector.
module bs_slice #(parameter int K = 1, OUT = 8)(
  input  logic         clk, rstn, fresh_start, cache_en, launch,
  output logic [5:0]   sc_hits,
  input  logic [1:0]   d10, n10,                    // columns / 1024, records / 1024
  input  logic         a5, input logic [1:0] ctl, input logic [31:0] base,   // ctl: 0 steered, 1 all planes of used columns, 2 everything
  input  logic         xwe, input logic [9:0] xi, input logic [191:0] xv, 
  output logic         ask, input logic gnt, input logic [4:0] g, input logic g_tile, g_last, g_empty,
  output logic         rq_v, output logic [31:0] rq_a, input logic rq_r,
  input  logic         b_v, input logic [127:0] b_d, output logic b_r,
  output logic         last_ready,                  // everything but the last group is in the totals
  input  logic         e_v, e_end, input logic [7:0] e_a,       // row address {b, m} of the emission
  output logic         e_dv, output logic [4*K*37-1:0] e_d      // rows 64b+m+16j, j = 0..3
);
  localparam int C = 16 / K, LK = $clog2(K), WG = 3 + LK, LC = $clog2(C), TQ = 2 * OUT;
  // ================= activations and depths =================
  (* ram_style = "block" *) logic [191:0] xmem [0:192*K-1];
  localparam int XA = $clog2(192 * K);
  always_ff @(posedge clk) if (xwe) xmem[xi[XA-1:0]] <= xv;
  // ================= planner =================
  localparam logic [1:0] P_WAIT = 0, P_SCALE = 1, P_SCAN = 2, P_END = 3;
  logic [1:0] ps;
  logic tile, glast, gempty; logic [4:0] grp5;
  assign ask = ps == P_WAIT && !gnt;
  // Each slice keeps the scales it has received, tagged by physical group.
  // A fresh accepted command replaces the image, even at the same address.
  logic [23:0] valid_scale;
  wire [4:0] incoming = g + (g_tile ? {d10,3'b000} : 5'd0);
  wire reuse_scale = cache_en && !g_empty && valid_scale[incoming];
  always_ff @(posedge clk) begin
    if (!rstn || launch) sc_hits <= 0;
    else if (gnt && reuse_scale) sc_hits <= sc_hits + 1'b1;
  end
  logic [4:0] a_grp, b_grp, t_grp, r0_grp, owner [0:1];
  logic [1:0] burst;
  // word scan: s0 address, s1 memory output, s2 columns still to send
  logic scan_on; logic [WG-1:0] sw; logic [1:0] sp;
  logic s1_v, s1_last; logic [1:0] s1_p; logic [WG-1:0] s1_w; logic [191:0] s1_q;
  logic s2_v, s2_last; logic [1:0] s2_p; logic [WG-1:0] s2_w; logic [191:0] s2_q; logic [C-1:0] need, need1;
  logic [LC-1:0] pick;
  always_comb begin
    for (int c = 0; c < C; c++) begin
      need1[c] = ctl[1];
      // The controls read more but compute the same: act stays 0 for a plane that was not chosen.
      for (int k = 0; k < K; k++) need1[c] |= s1_q[12*(c*K+k)+9+:3] > (ctl[0] ? 3'd0 : {1'b0, s1_p});
    end
    pick = '0;
    for (int c = C - 1; c >= 0; c--) if (need[c]) pick = LC'(c);
  end
  // stage A (offset) and stage B (address) of the request pipe
  localparam logic [1:0] T_SCALE = 0, T_PLANE = 1, T_END = 2;
  logic a_v, b_vq, a_rdy, q_room;
  logic [1:0] a_t, b_t;
  logic [3:0] a_unit, unit; logic [19:0] a_off; logic [1:0] a_x, a_p, b_p; logic [9*K-1:0] a_act, b_act, act; logic a_last, a_empty, b_last, b_empty;
  logic [31:0] b_a;
  wire [3:0] n2 = {1'b0, n10, 1'b0};                              // records * 512 B in units of 256 KiB
  wire [3:0] dt = {2'b0, d10};
  wire [3:0] plane_unit = (a5 && s2_p[1] ? n2 : 4'd0) + (tile ? {dt[2:0], 1'b0} : 4'd0) + (s2_p[0] ? dt : 4'd0);
  wire [3:0] scale_unit = a5 ? {n2[2:0], 1'b0} : n2;
  wire [4:0] grp = grp5 + (tile ? {dt[1:0], 3'd0} : 5'd0);
  wire a_go = a_rdy;
  wire none_left = (need & (need - 1'b1)) == 0;
  wire s2_send = ps == P_SCAN && s2_v && need != 0;
  wire s2_done = s2_v && (need == 0 || (ps == P_SCAN && a_go && none_left));
  wire s2_load = !s2_v || s2_done;
  wire s1_load = !s1_v || s2_load;
  wire [3:0] pk = 4'(pick) << LK;                                 // first activation of the picked column
  always_comb for (int k = 0; k < K; k++)
    act[9*k+:9] = s2_q[12*(32'(pk)+k)+9+:3] > {1'b0, s2_p} ? s2_q[12*(32'(pk)+k)+:9] : 9'd0;
  assign a_rdy = !a_v || !b_vq || (q_room && (b_t == T_END || rq_r));
  wire b_fire = b_vq && q_room && (b_t == T_END || rq_r);
  wire b_rdy = !b_vq || b_fire;
  assign rq_v = b_vq && b_t != T_END && q_room;
  assign rq_a = b_a;
  always_ff @(posedge clk) begin
    if (s1_load) s1_q <= xmem[XA'({grp5, sw})];
    if (s1_load) begin s1_p <= sp; s1_w <= sw; s1_last <= &sw && sp == (a5 ? 2'd3 : 2'd1); end
    if (s2_load) begin s2_q <= s1_q; s2_p <= s1_p; s2_w <= s1_w; s2_last <= s1_last; end
    if (a_go) begin
      a_grp <= grp; a_p <= s2_p; a_act <= act; a_last <= glast; a_empty <= gempty; a_x <= 2'b00;
      if (ps == P_SCALE) begin a_t <= T_SCALE; a_unit <= scale_unit; a_off <= {5'd0, grp, burst, 8'd0}; end
      else if (ps == P_SCAN) begin
        a_t <= T_PLANE; a_unit <= plane_unit; a_off <= {grp5, s2_w, pick, 8'd0};
        a_x <= a5 ? {s2_p == 2'd1, s2_p == 2'd2} : 2'b00;         // R2's bank map: ^32768 on plane 1, ^16384 on plane 2
      end else a_t <= T_END;
    end
    if (b_rdy) begin
      b_grp <= a_grp; b_t <= a_t; b_p <= a_p; b_act <= a_act; b_last <= a_last; b_empty <= a_empty;
      b_a <= base + {10'd0, a_unit, 18'd0} + {12'd0, a_off ^ {4'd0, a_x, 14'd0}};
    end
    if (!rstn) begin
      ps <= P_WAIT; a_v <= 0; b_vq <= 0; s1_v <= 0; s2_v <= 0; scan_on <= 0; tile <= 0; grp5 <= 0; glast <= 0; gempty <= 0; burst <= 0; {sp, sw} <= '0; need <= '0;
    end else begin
      if (b_rdy) b_vq <= a_v;
      if (a_go) a_v <= ps == P_SCALE || s2_send || ps == P_END;
      if (s1_load) begin s1_v <= scan_on; if (scan_on) begin {sp, sw} <= {sp, sw} + 1'b1; if (&sw && sp == (a5 ? 2'd3 : 2'd1)) scan_on <= 0; end end
      if (s2_load) begin s2_v <= s1_v; need <= need1; end
      else if (s2_send && a_go) need <= need & (need - 1'b1);
      case (ps)
        P_WAIT: begin
          burst <= 0; {sp, sw} <= '0;
          if (gnt) begin
            grp5 <= g; tile <= g_tile; glast <= g_last; gempty <= g_empty;
            if (g_empty) ps <= P_END;                             // nothing left for this slice: only close the tile
            else begin ps <= reuse_scale ? P_SCAN : P_SCALE; scan_on <= 1; end
          end
        end
        P_SCALE: if (a_go) begin burst <= burst + 1'b1; if (burst == 3) ps <= P_SCAN; end
        P_SCAN: if (s2_v && s2_done && s2_last) ps <= P_END;
        P_END: if (a_go) ps <= P_WAIT;
        default: ps <= P_WAIT;
      endcase
    end
  end
  // ================= requests in flight, in order =================
  localparam int TW = 11 + 9 * K, QA = $clog2(TQ);
  logic [TW-1:0] tq [0:TQ-1]; logic [QA-1:0] twp, trp; logic [QA:0] tcnt;
  assign q_room = tcnt != (QA+1)'(TQ);
  logic t_v, t_last, t_empty; logic [1:0] t_t; logic [1:0] t_p; logic [9*K-1:0] t_x;
  logic fb, first; logic [1:0] busy, full, m_last, m_empty; logic [3:0] beat;
  assign b_r = t_v && t_t != T_END && !busy[fb];
  wire take = b_v && b_r;
  wire close = t_v && t_t == T_END && !busy[fb];
  wire t_done = (take && &beat) || close;
  wire t_load = (!t_v || t_done) && tcnt != 0;
  logic [1:0] free;
  logic [6:0] fpipe; logic [6:0] fbank;
  always_ff @(posedge clk) begin
    if (b_fire) tq[twp] <= {b_grp, b_t, b_p, b_last, b_empty, b_act};
    if (!t_v || t_done) {t_grp, t_t, t_p, t_last, t_empty, t_x} <= tq[trp];
    fbank <= {fbank[5:0], fb};
    if (close) begin owner[fb] <= t_grp; m_last[fb] <= t_last; m_empty[fb] <= t_empty; end
    if (!rstn) begin twp <= 0; trp <= 0; tcnt <= 0; t_v <= 0; beat <= 0; fb <= 0; first <= 1; busy <= 0; full <= 0; fpipe <= 0; end
    else begin
      if (b_fire) twp <= twp + 1'b1;
      if (t_load) trp <= trp + 1'b1;
      tcnt <= tcnt + (QA+1)'(b_fire) - (QA+1)'(t_load);
      if (!t_v || t_done) t_v <= t_load;
      if (take) beat <= beat + 1'b1;
      if (take && &beat && t_t == T_PLANE) first <= 0;
      fpipe <= {fpipe[5:0], close};
      if (close) begin busy[fb] <= 1; fb <= !fb; first <= 1; end
      if (fpipe[6]) full[fbank[6]] <= 1;                          // the last beat has left the adders
      for (int i = 0; i < 2; i++) if (free[i]) begin busy[i] <= 0; full[i] <= 0; end
    end
  end
  // ================= 64 lanes x K tokens: sum += (2*code-3) * x << (6-2*plane) =================
  logic r0_v, r0_s, r0_b, r0_f, r1_v, r1_b, r1_f, r2_v, r2_b, r3_v, r3_b;
  logic [3:0] r0_a, r1_a, r2_a, r3_a; logic [1:0] r0_bl; logic [1:0] r0_p; logic [9*K-1:0] r0_x; logic [127:0] r0_d, r1_d, r2_d;
  logic db; logic d0_v; logic [7:0] d0_a;                         // drain side
  always_ff @(posedge clk) begin
    r0_v <= rstn && take && t_t == T_PLANE; r0_s <= take && t_t == T_SCALE;
    r0_b <= fb; r0_f <= first; r0_a <= beat; r0_p <= t_p; r0_x <= t_x; r0_d <= b_d;
    r1_v <= rstn && r0_v; r1_b <= r0_b; r1_f <= r0_f; r1_a <= r0_a; r1_d <= r0_d;
    r2_v <= rstn && r1_v; r2_b <= r1_b; r2_a <= r1_a; r2_d <= r1_d;
    r3_v <= rstn && r2_v; r3_b <= r2_b; r3_a <= r2_a;
  end
  // scale bytes: 4 banks by row[5:4] so that rows m, m+16, m+32, m+48 are read together
  logic [1:0] sc_burst;
  always_ff @(posedge clk) if (!rstn || close) sc_burst <= 0; else if (take && t_t == T_SCALE && &beat) sc_burst <= sc_burst + 1'b1;
  always_ff @(posedge clk) begin
    r0_bl <= sc_burst;
    r0_grp <= t_grp;
    if (!rstn || fresh_start) valid_scale <= '0;
    else if (r0_s && &r0_bl && &r0_a) valid_scale[r0_grp] <= 1'b1;
  end
  logic [63:0] fac;                                               // 8 scale bytes for the drain
  logic d_empty;
  // Four synchronous 384 x 128 banks. The RAM output replaces the old
  // fac stage. Byte selection now takes place in the f2 register stage.
  logic [2:0] byte_q;
  logic empty_q;
  always_ff @(posedge clk) begin byte_q <= d0_a[2:0]; empty_q <= d_empty; end
  for (genvar j = 0; j < 4; j++) begin : scale
    (* ram_style = "block" *) logic [127:0] sc [0:383];
    logic [127:0] sq;
    always_ff @(posedge clk) begin
      if (r0_s && r0_a[1:0] == 2'(j)) sc[{r0_grp, r0_bl, r0_a[3:2]}] <= r0_d;
      if (d0_v && !d_empty) sq <= sc[{owner[db], d0_a[7:4]}];
    end
    assign fac[16*j+:8] = empty_q ? 8'd0 : sq[8*{1'b0, byte_q}+:8];
    assign fac[16*j+8+:8] = empty_q ? 8'd0 : sq[8*{1'b1, byte_q}+:8];
  end
  // drain pipe control
  logic d1_v, d2_v, d3_v, d4_v, d5_v, d1_f, d2_f, d3_f, d4_f, d1_e, d2_e, d3_e, d4_e, d5_e; logic [7:0] d1_a, d2_a, d3_a, d4_a, d5_a;
  logic firstw, own_run; logic [6:0] own_a;
  logic [63:0] f2;
  always_ff @(posedge clk) f2 <= fac;
  for (genvar k = 0; k < K; k++) begin : tok
    // corrections for D4: codes are m+8 on a grid of 32m+16, so subtract 16 * sum(x) and halve
    logic signed [15:0] xsum; logic signed [15:0] xs_b [0:1]; logic signed [23:0] corr;
    wire signed [8:0] tx = t_x[9*k+:9];
    always_ff @(posedge clk) begin
      if (close) begin xs_b[fb] <= xsum; xsum <= '0; end
      else if (!rstn) xsum <= '0;
      else if (take && &beat && t_t == T_PLANE && t_p == 0) xsum <= xsum + 16'(tx);
      corr <= a5 ? 24'sd0 : 24'(xs_b[db]) <<< 4;
    end
    logic signed [16:0] mag1, mag3;                               // x and 3x, already shifted by the plane
    wire signed [8:0] rx = r0_x[9*k+:9];
    wire signed [10:0] rx3 = 11'(rx) + $signed({rx[8], rx, 1'b0});
    always_ff @(posedge clk) begin
      mag1 <= 17'(rx) <<< {~r0_p, 1'b0}; mag3 <= 17'(rx3) <<< {~r0_p, 1'b0};
    end
    (* ram_style = "block" *) logic [295:0] totals [0:127];       // eight rows per word
    logic [295:0] t3, t4, t_new;
    for (genvar j = 0; j < 4; j++) begin : quarter
      (* keep = "true" *) logic signed [16:0] m1, m3;             // one copy per 16 lanes keeps the fan-out small
      always_ff @(posedge clk) begin m1 <= mag1; m3 <= mag3; end
      wire [383:0] dr;
      for (genvar m = 0; m < 16; m++) begin : lane
        localparam int L = 16 * j + m;
        (* ram_style = "distributed" *) logic [23:0] sums [0:31];
        logic [23:0] old; wire [23:0] nxt;
        assign dr[24*m+:24] = sums[{db, d0_a[7:4]}];
        bs_addsel add(.clk(clk), .old(old), .m1(m1), .m3(m3), .code(r2_d[2*L+:2]), .sum(nxt));
        always_ff @(posedge clk) begin
          old <= r1_f ? 24'd0 : sums[{r1_b, r1_a}];
          if (r3_v) sums[{r3_b, r3_a}] <= nxt;
        end
      end
      for (genvar h = 0; h < 2; h++) begin : half                // rows 64b + 16j + 8h + m[2:0]
        logic signed [23:0] v1, v2; logic signed [32:0] p3, p4; logic [36:0] t5;
        always_ff @(posedge clk) begin
          v1 <= dr[24*{1'(h), d0_a[2:0]}+:24];
          v2 <= a5 ? v1 : (v1 - corr) >>> 1;
          p3 <= v2 * $signed({1'b0, f2[8*(2*j+h)+:8]});
          p4 <= p3;
          t5 <= (d4_f ? 37'd0 : t4[37*(2*j+h)+:37]) + 37'(p4);
        end
        assign t_new[37*(2*j+h)+:37] = t5;
      end
      assign e_d[37*(j*K+k)+:37] = d5_a[3] ? t_new[37*(2*j+1)+:37] : t_new[37*(2*j)+:37];
    end
    always_ff @(posedge clk) begin
      t3 <= totals[{d2_a[7:4], d2_a[2:0]}]; t4 <= t3;
      if (d5_v && !d5_e) totals[{d5_a[7:4], d5_a[2:0]}] <= t_new;
    end
  end
  // ================= drain control =================
  assign d0_v = own_run || e_v;
  assign d0_a = e_v ? e_a : {own_a[6:3], 1'b0, own_a[2:0]};
  assign d_empty = m_empty[db];
  assign last_ready = full[db] && m_last[db] && !d1_v && !d2_v;
  wire own_end = own_run && &own_a;
  assign free = (own_end || e_end) ? (db ? 2'b10 : 2'b01) : 2'b00;
  assign e_dv = d5_v && d5_e;
  logic settle;
  always_ff @(posedge clk) begin
    d1_a <= d0_a; d2_a <= d1_a; d3_a <= d2_a; d4_a <= d3_a; d5_a <= d4_a;
    d1_f <= firstw; d2_f <= d1_f; d3_f <= d2_f; d4_f <= d3_f;
    d1_e <= e_v; d2_e <= d1_e; d3_e <= d2_e; d4_e <= d3_e; d5_e <= d4_e;
    if (!rstn) begin {d1_v, d2_v, d3_v, d4_v, d5_v} <= '0; own_run <= 0; own_a <= 0; db <= 0; firstw <= 1; settle <= 0; end
    else begin
      d1_v <= d0_v; d2_v <= d1_v; d3_v <= d2_v; d4_v <= d3_v; d5_v <= d4_v;
      settle <= full[db] && !own_run && !(own_end || e_end);      // one cycle for corr
      if (!own_run && settle && full[db] && !m_last[db]) begin own_run <= 1; own_a <= 0; end
      if (own_run) own_a <= own_a + 1'b1;
      if (own_end) begin own_run <= 0; db <= !db; firstw <= 0; settle <= 0; end
      if (e_end) begin db <= !db; firstw <= 1; settle <= 0; end
    end
  end
endmodule

// One lane: old + (2*code - 3) * x. Codes 0,1,2,3 are the digits -3,-1,1,3; m1 = x and m3 = 3x are shared.
// Five inputs per bit, so it fits one LUT plus carry per bit.
module bs_addsel(
  input  logic clk, input logic [23:0] old, input logic signed [16:0] m1, m3, input logic [1:0] code,
  output logic [23:0] sum
);
  wire signed [16:0] mag = code[1] ^ code[0] ? m1 : m3;
  wire [23:0] term = {{7{mag[16]}}, mag} ^ {24{~code[1]}};
  always_ff @(posedge clk) sum <= old + term + {23'd0, ~code[1]};
endmodule
