// bsf_frontend.sv -- shared-fetch front-end: one column choice for K tokens, one threshold for all precisions (29 Dec 2026).
//
// The x words arrive once, as the vector unit writes them (CPC columns x K tokens per beat); there is no second read of x.
//   load  : |x| per token -> score = sum over the K tokens -> half-octave bin -> bin RAM and histogram (one beat per cycle)
//   scan  : cut c goes down from the top bin, one bin per cycle; planes(c) = planes(c+1) + H[c] + H[c+3] + H[c+6] + H[c+10]
//           (the four steps of the precision ladder); it stops before the budget would be passed
//   st2 = 1 (Run 53, for passes of 2 to 4 tokens): the 4-bit step sits at c+2 instead of c+3.
//   emit  : planes per column = (b >= c) + (b >= c+3) + (b >= c+6) + (b >= c+10); the planes left over go, in column order, to the
//           columns one bin below a step. CPC columns per cycle, valid / ready.
// Run 50 (1 Jan 2027): x_sh = right shift of each token's |x| in the score, so that a guessed token that is rarely used counts less (its x in the lanes is unchanged).
// Bit-exact target: model/golden/bitsieve_sf.py front_end().
// FAULT (verification only): 1 = scan uses < instead of <=, 2 = left-over counter never decrements, 3 = second token left out of the score,
//                            4 = step 6 taken as 7, 5 = shift of the last token ignored.
`timescale 1ns/1ps
module bsf_frontend #(
  parameter int K = 4, parameter int XB = 9, parameter int CPC = 4, parameter int DMAX = 4096, parameter int FAULT = 0,
  parameter int SB = XB + $clog2(K),              // score width
  parameter int NB = 2 * SB,                      // bins (bin = 2e + m)
  parameter int CW = $clog2(DMAX) + 1, parameter int PW = $clog2(DMAX) + 3   // column count, plane count
) (
  input  logic                 clk, rst_n, start,
  input  logic [CW-1:0]        d_in,              // multiple of 128
  input  logic [PW-1:0]        budget,            // planes per matrix row set (= b/w * d_in / 2)
  input  logic [2*K-1:0]       x_sh = '0,         // stable while x is loaded
  input  logic                 x_valid,
  output logic                 x_ready,
  input  logic [CPC*K*XB-1:0]  x_data,            // column c, token k at [XB*(K*c + k) +: XB]
  output logic                 t_valid,
  input  logic                 t_ready,
  input  logic                 st2 = 1'b0,       // static during a matrix
  output logic [3*CPC-1:0]     t_data,            // planes of column c in [3c +: 3] (0..4)
  output logic                 t_last,
  output logic [4:0]           cut,
  output logic [PW-1:0]        left,
  output logic                 scan_valid,
  output logic                 busy
);
  localparam int AW = $clog2(DMAX / CPC), S1 = 3, S2 = (FAULT == 4) ? 7 : 6, S3 = 10;
  typedef enum logic [2:0] {IDLE, LOAD, FLUSH, SCAN, EMIT} st_t;
  st_t st;
  logic [AW-1:0] nw, wa, ra; logic [PW-1:0] bud;

  // ---------------- load pipeline: abs, shift | sum | bin | match counts | histogram
  wire fire = x_valid && x_ready;
  assign x_ready = (st == LOAD);
  logic [4:0] v;                                   // stage valids
  logic [CPC*K*XB-1:0] ab; logic [CPC*SB-1:0] sc; logic [CPC*5-1:0] bn;
  logic [2:0] inc [NB]; logic [CW-1:0] H [NB];
  function automatic logic [4:0] log_bin(input logic [SB-1:0] a);
    log_bin = '0;
    for (int e = 0; e < SB; e++) if (a[e]) log_bin = 5'(2 * e) + ((e == 0) ? 5'd1 : 5'(a[(e == 0) ? 0 : e - 1]));
  endfunction
  always_ff @(posedge clk) begin
    for (int c = 0; c < CPC; c++) for (int k = 0; k < K; k++) begin
      logic [XB-1:0] a; a = x_data[XB*(K*c + k) +: XB]; a = a[XB-1] ? (~a + 1'b1) : a;
      ab[XB*(K*c + k) +: XB] <= a >> ((FAULT == 5 && k == K-1) ? 2'd0 : x_sh[2*k +: 2]);
    end
    for (int c = 0; c < CPC; c++) begin
      logic [SB-1:0] s; s = '0;
      for (int k = 0; k < K; k++) if (!(FAULT == 3 && k == 1)) s = s + SB'(ab[XB*(K*c + k) +: XB]);
      sc[SB*c +: SB] <= s; bn[5*c +: 5] <= log_bin(sc[SB*c +: SB]);
    end
    for (int b = 0; b < NB; b++) begin
      logic [2:0] n; n = '0; for (int c = 0; c < CPC; c++) n = n + 3'(bn[5*c +: 5] == 5'(b)); inc[b] <= n;
    end
  end
  (* ram_style = "block" *) logic [5*CPC-1:0] bram [0:DMAX/CPC-1];
  logic [5*CPC-1:0] bq; logic re;
  always_ff @(posedge clk) begin if (v[2]) bram[wa] <= bn; if (re) bq <= bram[ra]; end

  // ---------------- scan: H shifts up by one bin per cycle, so the four steps are fixed taps
  logic [CW-1:0] X [S3];                           // bins above the top one (zero at the start)
  logic [4:0] c_i, c_d; logic dv, stop; logic [PW-1:0] D, U; wire [PW:0] un = {1'b0, U} + {1'b0, D};
  wire fits = (FAULT == 1) ? (un < {1'b0, bud}) : (un <= {1'b0, bud});

  // ---------------- emit pipeline: bin RAM | steps | admit -> FIFO (8)
  logic [4:0] th [4], up [4]; logic [1:0] e_v, e_l; logic [CPC-1:0] uf; logic [3*CPC-1:0] pl; logic rall;
  logic [3*CPC:0] ff [8]; logic [2:0] wp, rp; logic [3:0] cnt; logic [PW-1:0] lc, lc_n; logic [3*CPC-1:0] tw;
  wire pop = t_valid && t_ready;
  assign t_valid = (cnt != 0); assign {t_last, t_data} = ff[rp];
  assign re = (st == EMIT) && !rall && ({1'b0, cnt} + 5'(e_v[0]) + 5'(e_v[1]) < 5'd8);
  always_comb begin
    logic [2:0] n; n = '0; tw = pl;
    for (int c = 0; c < CPC; c++) if (uf[c]) begin if (PW'(n) < lc) tw[3*c +: 3] = pl[3*c +: 3] + 3'd1; n = n + 3'd1; end
    lc_n = (FAULT == 2) ? lc : (PW'(n) < lc) ? lc - PW'(n) : '0;
  end
  always_ff @(posedge clk) begin
    for (int c = 0; c < CPC; c++) begin
      logic [4:0] b; logic [2:0] n; logic u; b = bq[5*c +: 5]; n = '0; u = 1'b0;
      for (int s = 0; s < 4; s++) begin n = n + 3'(b >= th[s]); u = u | (b == up[s]); end
      pl[3*c +: 3] <= n; uf[c] <= u && (b != 0);
    end
    if (e_v[1]) ff[wp] <= {e_l[1], tw};
  end

  assign busy = (st != IDLE);
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      st <= IDLE; nw <= '0; wa <= '0; ra <= '0; bud <= '0; v <= '0; c_i <= '0; c_d <= '0; dv <= 1'b0; stop <= 1'b0; D <= '0; U <= '0;
      cut <= '0; left <= '0; scan_valid <= 1'b0; e_v <= '0; e_l <= '0; rall <= 1'b0; wp <= '0; rp <= '0; cnt <= '0; lc <= '0;
      for (int b = 0; b < NB; b++) H[b] <= '0;
      for (int b = 0; b < S3; b++) X[b] <= '0;
      for (int s = 0; s < 4; s++) begin th[s] <= '0; up[s] <= '0; end
    end else begin
      v <= {v[3:0], fire};
      if (v[2]) wa <= wa + 1'b1;
      if (v[3]) for (int b = 1; b < NB; b++) H[b] <= H[b] + CW'(inc[b]);          // bin 0 (score 0) is never fetched
      e_v <= {e_v[0], re}; e_l <= {e_l[0], re && (ra == nw)};
      if (e_v[1]) begin wp <= wp + 3'd1; lc <= lc_n; end
      if (pop) rp <= rp + 3'd1;
      cnt <= cnt + 4'(e_v[1]) - 4'(pop);
      case (st)
        IDLE: if (start) begin
          st <= LOAD; nw <= AW'((32'(d_in) / CPC) - 1); bud <= budget; wa <= '0; ra <= '0; scan_valid <= 1'b0; v <= '0;
          for (int b = 0; b < NB; b++) H[b] <= '0;
        end
        LOAD: if (fire) begin ra <= ra + 1'b1; if (ra == nw) begin st <= FLUSH; ra <= '0; end end
        FLUSH: if (v == '0) begin                                                     // histogram complete
          st <= SCAN; c_i <= 5'(NB - 1); dv <= 1'b0; stop <= 1'b0; U <= '0; cut <= 5'(NB);
          for (int b = 0; b < S3; b++) X[b] <= '0;
        end
        SCAN: begin
          D <= PW'(H[NB-1]) + PW'(st2 ? X[S1-2] : X[S1-1]) + PW'(X[S2-1]) + PW'(X[S3-1]); c_d <= c_i; dv <= (c_i != 0); c_i <= c_i - 5'(c_i != 0);
          for (int b = 1; b < NB; b++) H[b] <= H[b-1];
          H[0] <= '0; X[0] <= H[NB-1]; for (int b = 1; b < S3; b++) X[b] <= X[b-1];
          if (dv && !stop) begin if (fits) begin U <= un[PW-1:0]; cut <= c_d; end else stop <= 1'b1; end
          if (stop || (!dv && c_i == 0)) begin
            st <= EMIT; left <= bud - U; lc <= bud - U; scan_valid <= 1'b1; rall <= 1'b0; ra <= '0;
            th[0] <= cut; th[1] <= cut + 5'(S1) - 5'(st2); th[2] <= cut + 5'(S2); th[3] <= cut + 5'(S3);
            up[0] <= cut - 5'd1; up[1] <= cut + 5'(S1 - 1) - 5'(st2); up[2] <= cut + 5'(S2 - 1); up[3] <= cut + 5'(S3 - 1);
          end
        end
        EMIT: begin
          if (re) begin ra <= ra + 1'b1; if (ra == nw) rall <= 1'b1; end
          if (pop && t_last) st <= IDLE;
        end
        default: st <= IDLE;
      endcase
    end
  end
endmodule
