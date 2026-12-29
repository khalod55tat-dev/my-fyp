// bsf_lanes.sv -- shared-fetch lanes: one weight beat drives K tokens (29 Dec 2026). Rebuilt from rtl/bs_lanes.sv (one replay slice).
//
//   beat of 64 two-bit digits (one plane of one column, 64 rows) -> x bank read -> per token: x and 3x -> shifted by the plane weight
//   (P0 <<6, P1 <<4, R0 <<2, R1 <<0) -> per token and row: pick x or 3x, invert for a negative digit -> ONE 24-b add into acc[token][bank][beat].
//   The old accumulator is read one cycle before the add into a register whose reset gives the zero of a fresh word. So select, invert and
//   add fit one 5-input LUT per bit on the carry chain (LDSP = 0). A beat address comes back after 2 cycles at the earliest (h = 128).
//   A digit is {-3, -1, 1, 3}: bit 1 is the sign (1 = plus), x3 when the two bits are equal. No sign latch, no zero digit, planes in any order.
//   Group end: bank swap, drain h/4 cycles: y_par[row] += s8[row] * acc, 4 rows per cycle and token (4 K multipliers).
// All K tokens share the beat, the address path, the s8 buffer and the control; only operands, accumulators, multipliers and y buffers repeat.
// Width: 128 columns x 255 x 255 = 8 323 200 < 2^23, so 24 b never overflow with XB = 9 (x in -255..255). 24 b also fits the TWO24 mode of a
// DSP48E2: with LDSP = 1 the adders are written in pairs for (* use_dsp = "simd" *); the result is the same.
// FAULT (verification only): 1 = sign ignored on R1, 2 = token 1 gets token 0's operand, 3 = s8 byte of the next row in the drain,
//                            4 = P1 shifted like R0, 5 = partial y not cleared between tiles, 6 = drain read without the free cycle.
`timescale 1ns/1ps
module bsf_lanes #(
  parameter int K = 4, parameter int XB = 9, parameter int LDSP = 0, parameter int FAULT = 0
) (
  input  logic              clk, rst_n, start,
  input  logic [1:0]        hs,                    // tile height h = 1024 >> hs
  input  logic              x_we,                  // 4 columns x K tokens per write, column c token k at [XB*(K*c + k) +: XB]
  input  logic [9:0]        x_wa,
  input  logic [4*K*XB-1:0] x_wd,
  input  logic              i_valid,
  output logic              i_ready,
  input  logic              i_sc,                  // 1 = 16 scale bytes, 0 = 64 digits
  input  logic [127:0]      i_data,
  input  logic [1:0]        i_pt,                  // plane 0 P0, 1 P1, 2 R0, 3 R1
  input  logic [11:0]       i_col,
  input  logic [3:0]        i_beat,
  input  logic [9:0]        i_row,
  input  logic [11:0]       i_tau,
  input  logic              i_gend,
  output logic              dd_valid,
  output logic [11:0]       dd_tau,
  input  logic              rr_par,
  input  logic [7:0]        rr_addr,
  output logic [K*144-1:0]  rr_data,               // token k at [144k +: 144]: 4 rows x 36 b, one cycle after the address
  input  logic              rr_en, rr_clr,
  output logic              busy
);
  localparam int L = 64, AW = 24, YW = 36, OW = XB + 8;     // OW: 3x << 6, signed
  wire [7:0] dlast = 8'd255 >> hs;

  // ---------------- x RAM: 4 banks (column mod 4) of 1024 x K tokens, registered read
  logic [K*XB-1:0] xq [4], xr; logic [1:0] xcs;
  genvar gb, gk, gl, gm, gp;
  generate for (gb = 0; gb < 4; gb++) begin : g_x
    (* ram_style = "block" *) logic [K*XB-1:0] m [0:1023];
    always_ff @(posedge clk) begin if (x_we) m[x_wa] <= x_wd[K*XB*gb +: K*XB]; xq[gb] <= m[i_col[11:2]]; end
  end endgenerate
  always_ff @(posedge clk) xcs <= i_col[1:0];
  assign xr = xq[xcs];

  // ---------------- control pipeline: S1 (x bank) | SA (x, 3x) | SB (shifted operands) | SC (add; or digit) | SD (add with DSPs)
  localparam int A = (LDSP != 0) ? 4 : 3;               // add / write stage: SC (LUT adders) or SD (DSP adders, digit stage before them)
  logic draining, dpend, abank, dbank; logic [7:0] dc;
  wire bub = draining && (dc[3:0] == 4'(16 - A)) && (dc[7:4] != dlast[7:4]) && (FAULT != 6);   // leaves the read port free A-1 cycles later
  assign i_ready = !(i_gend && (draining || dpend)) && !(bub && !i_sc);
  wire fire = i_valid && i_ready;
  logic [4:1] v, isc, ge; logic [127:0] d1, d2, d3, d4; logic [1:0] p1, p2; logic [3:0] b1, b2, b3, b4; logic [5:0] r1, r2, r3, r4; logic [11:0] t1, t2, t3, t4;
  always_ff @(posedge clk or negedge rst_n) if (!rst_n) v <= '0; else v <= start ? '0 : {v[3:1], fire};
  always_ff @(posedge clk) begin
    isc <= {isc[3:1], i_sc}; ge <= {ge[3:1], i_gend}; d1 <= i_data; d2 <= d1; d3 <= d2; d4 <= d3; p1 <= i_pt; p2 <= p1;
    b1 <= i_beat; b2 <= b1; b3 <= b2; b4 <= b3; r1 <= i_row[9:4]; r2 <= r1; r3 <= r2; r4 <= r3; t1 <= i_tau; t2 <= t1; t3 <= t2; t4 <= t3;
  end
  logic [15:0] fr [2]; logic [11:0] dtau; logic [1:0] yval; logic dfresh;
  wire [3:0] bA = (LDSP != 0) ? b4 : b3, bR = (LDSP != 0) ? b3 : b2; wire [5:0] rA = (LDSP != 0) ? r4 : r3;
  wire [127:0] dA = (LDSP != 0) ? d4 : d3; wire [11:0] tA = (LDSP != 0) ? t4 : t3;
  wire [3:0] bF = (LDSP != 0) ? b2 : b1;
  wire swap = v[A] && ge[A], acw = v[A] && !isc[A];
  // One read port per accumulator memory: the drain takes a 64-row word every 16 cycles, word 0 in the swap cycle (a unit starts with >= 8 scale
  // beats, so no digit beat is close behind a swap), the others in a cycle freed by "bub" (<= 15 cycles per unit).
  wire dnext = draining && (dc[3:0] == 4'd15) && (dc[7:4] != dlast[7:4]);
  wire [4:0] wadr = {abank, bA}, radr = swap ? {abank, 4'd0} : dnext ? {dbank, dc[7:4] + 4'd1} : {abank, bR};
  logic fz; always_ff @(posedge clk) fz <= !fr[abank][bF];                            // the word to be read next is still empty

  // ---------------- s8 buffer: 4 banks, bank = 16-row word mod 4
  logic [127:0] s8q [4]; wire [4:0] dra = {dbank, dc[7:4]};
  generate for (gm = 0; gm < 4; gm++) begin : g_s8
    logic [127:0] m [0:31];
    always_ff @(posedge clk) if (v[A] && isc[A] && rA[1:0] == 2'(gm)) m[{abank, rA[5:2]}] <= dA;
    assign s8q[gm] = m[dra];
  end endgenerate

  // ---------------- drain control
  logic [2:1] ev, ep, ef; logic [7:0] ea1, ea2; logic [11:0] et1, et2;
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      abank <= 1'b0; dbank <= 1'b0; fr[0] <= '0; fr[1] <= '0; draining <= 1'b0; dpend <= 1'b0; dc <= '0; dtau <= '0; yval <= '0; dfresh <= 1'b0;
      ev <= '0; dd_valid <= 1'b0; dd_tau <= '0;
    end else if (start) begin
      abank <= 1'b0; fr[0] <= '0; fr[1] <= '0; draining <= 1'b0; dpend <= 1'b0; dc <= '0; yval <= '0; ev <= '0; dd_valid <= 1'b0;
    end else begin
      if (fire && i_gend) dpend <= 1'b1;
      if (v[A-1] && !isc[A-1]) fr[abank][bR] <= 1'b1;    // set at the read, so a beat 2 cycles later sees it
      if (swap) begin                                // last beat of the unit is written this cycle
        abank <= ~abank; dbank <= abank; dtau <= tA; dpend <= 1'b0; draining <= 1'b1; dc <= '0;
        dfresh <= (FAULT == 5) ? 1'b0 : !yval[tA[0]]; yval[tA[0]] <= 1'b1;
      end else if (draining) begin dc <= dc + 8'd1; if (dc == dlast) begin draining <= 1'b0; fr[dbank] <= '0; end end
      if (rr_clr) yval[rr_par] <= 1'b0;
      ev <= {ev[1], draining}; dd_valid <= ev[2] && (ea2 == dlast); dd_tau <= et2;
    end
  end
  always_ff @(posedge clk) begin ea1 <= dc; ea2 <= ea1; ep <= {ep[1], dtau[0]}; ef <= {ef[1], dfresh}; et1 <= dtau; et2 <= et1; end
  logic [31:0] s8d;
  always_ff @(posedge clk) for (int m = 0; m < 4; m++) s8d[8*m +: 8] <= s8q[m][8*(dc[3:0] + 4'(FAULT == 3)) +: 8];
  wire frd = fr[dbank][dc[7:4]];
  logic rp; always_ff @(posedge clk) rp <= rr_par;

  logic [1:0] p3r; always_ff @(posedge clk) p3r <= p2;
  // ---------------- K token datapaths
  generate for (gk = 0; gk < K; gk++) begin : g_tok
    localparam int XK = (FAULT == 2 && gk == 1) ? 0 : gk;
    wire signed [XB-1:0] x = xr[XB*XK +: XB];
    logic signed [XB+1:0] a1, a3; logic signed [OW-1:0] o1, o3; wire [1:0] sh = (FAULT == 4 && p2 == 2'd1) ? 2'd1 : ~p2;
    always_ff @(posedge clk) begin a1 <= (XB+2)'(x); a3 <= (XB+2)'(x) + ((XB+2)'(x) <<< 1); o1 <= OW'(a1) <<< {sh, 1'b0}; o3 <= OW'(a3) <<< {sh, 1'b0}; end
    logic [L*AW-1:0] acc [0:31]; wire [L*AW-1:0] rd = acc[radr]; logic [L*AW-1:0] old, nxt, dw;
    always_ff @(posedge clk) begin if (fz) old <= '0; else old <= rd; if (swap || dnext) dw <= rd; end
    if (LDSP != 0) begin : g_dsp                             // digit stage in LUTs, then two 24-b lanes per DSP48E2 (old = its C register)
      logic [L*OW-1:0] op; logic [L-1:0] ng;
      for (gl = 0; gl < L; gl++) begin : g_l
        wire [1:0] c = d3[2*gl +: 2]; wire neg = !c[1] && !(FAULT == 1 && p3r == 2'd3);
        always_ff @(posedge clk) begin op[OW*gl +: OW] <= ((c[1] == c[0]) ? o3 : o1) ^ {OW{neg}}; ng[gl] <= neg; end
      end
      for (gl = 0; gl < L; gl += 2) begin : g_p
        bsf_add2 u (.a(old[AW*gl +: 2*AW]), .b({{(AW-OW){op[OW*gl+2*OW-1]}}, op[OW*gl+OW +: OW], {(AW-OW){op[OW*gl+OW-1]}}, op[OW*gl +: OW]}), .ci(ng[gl +: 2]), .s(nxt[AW*gl +: 2*AW]));
      end
    end else begin : g_lut                                   // one LUT per bit: S = old ^ (sel ? 3x : x) ^ neg, DI = old
      wire [AW-1:0] w1 = AW'(o1), w3 = AW'(o3);
      for (gl = 0; gl < L; gl++) begin : g_p
        wire [1:0] c = (FAULT == 1 && p3r == 2'd3) ? {1'b1, d3[2*gl+1] == d3[2*gl]} : d3[2*gl +: 2];
        bsf_muxadd #(.W(AW)) u (.old(old[AW*gl +: AW]), .w1, .w3, .c, .s(nxt[AW*gl +: AW]));
      end
    end
    always_ff @(posedge clk) if (acw) acc[wadr] <= nxt;
    for (gm = 0; gm < 4; gm++) begin : g_m
      logic signed [AW-1:0] w, wq; logic signed [AW+8:0] pr;
      logic [AW-1:0] wa [0:15];                              // 16:1 mux over fixed offsets
      for (gp = 0; gp < 16; gp++) begin : g_w assign wa[gp] = dw[AW*(16*gm + gp) +: AW]; end
      assign w = wa[dc[3:0]];
      always_ff @(posedge clk) begin wq <= frd ? w : '0; pr <= wq * $signed({1'b0, s8d[8*gm +: 8]}); end
      logic [YW-1:0] yq [2]; wire [YW-1:0] ysum = YW'(pr) + (ef[2] ? '0 : yq[ep[2]]);        // one adder for both parities
      for (gp = 0; gp < 2; gp++) begin : g_par
        logic [YW-1:0] ym [0:255];
        always_ff @(posedge clk) begin
          yq[gp] <= ym[(ev[1] && ep[1] == 1'(gp)) ? ea1 : rr_addr];
          if (ev[2] && ep[2] == 1'(gp)) ym[ea2] <= ysum;
        end
      end
      assign rr_data[144*gk + 36*gm +: 36] = yval[rp] ? yq[rp] : '0;
    end
  end endgenerate
  assign busy = (v != '0) || draining || dpend || (ev != '0);
endmodule

// old + digit * x, digit c in {-3, -1, 1, 3} (w1 = x, w3 = 3x, both shifted): one LUT per bit in front of the carry chain (synth/muxadd_xcup.v is the hand mapping used for the estimate).
module bsf_muxadd #(parameter int W = 24) (input logic [W-1:0] old, w1, w3, input logic [1:0] c, output logic [W-1:0] s);
  wire [W:0] t = {old, 1'b1} + {((c[1] == c[0]) ? w3 : w1) ^ {W{!c[1]}}, !c[1]};
  assign s = t[W:1];
endmodule

// Two independent 24-b adds with carry-in; in Vivado the attribute maps them to one DSP48E2 in TWO24 mode.
(* use_dsp = "simd" *)
module bsf_add2 (input logic [47:0] a, b, input logic [1:0] ci, output logic [47:0] s);
  assign s[23:0]  = a[23:0]  + b[23:0]  + 24'(ci[0]);
  assign s[47:24] = a[47:24] + b[47:24] + 24'(ci[1]);
endmodule
