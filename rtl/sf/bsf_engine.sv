// bsf_engine.sv -- shared-fetch matrix engine: x of K tokens in, K output vectors out, every weight plane read once (29 Dec 2026).
//
//   x words --> bsf_frontend (joint score, one cut) --> bsf_planner (one run list per plane) --> bs_replay #(SF=1) (S AXI read ports)
//           \-> x RAM of every slice                   --> S x bsf_lanes (K x 64 lanes) --> K x bs_reduce --> y of token k, 4 rows per beat
// dense = 1 (Run 53): every column at 4 bits, read list from bsf_fixplan, front-end and planner stay idle; the budget is ignored.
// Tokens that are not used in a pass get x = 0: they then change neither the score nor the budget.
// The K reduce units see the same events, so their handshakes are identical; token 0 drives the shared signals.
`timescale 1ns/1ps
module bsf_engine #(
  parameter int K = 4, parameter int XB = 9, parameter int S = 4, parameter int OUT = 16, parameter int AW = 40, parameter int ORD = 1,
  parameter int LDSP = 0, parameter int TL = 0, parameter int FR = 0, parameter int FF = 0, parameter int FP = 0, parameter int FL = 0     // TL: tile list depth (log2). Planted faults: replay, front-end, planner, lanes
) (
  input  logic                clk, rst_n, start,
  input  logic [12:0]         d_in,
  input  logic [15:0]         n_tiles,
  input  logic [1:0]          hs,
  input  logic [14:0]         budget,                 // planes per matrix = floor(b/w * d_in / 2)
  input  logic                tl_en = 1'b0, tl_clr = 1'b0, tl_we = 1'b0,   // Run 48: read the tiles of a list (bs_dispatch, TL > 0)
  input  logic [11:0]         tl_wd = 12'd0,
  input  logic [31:0]         n0_base, n1_base, sc_base,
  input  logic                dense = 1'b0,           // Run 53: 1 = no column choice, all columns at 4 bits (static during a matrix)
  input  logic                st2 = 1'b0,            // Run 53: 4-bit step of the ladder one bin lower (2 to 4 tokens)
  input  logic [2*K-1:0]      x_sh = '0,              // Run 50: weight of each token in the column choice, as a right shift (0 = full)
  input  logic                x_valid,
  output logic                x_ready,
  input  logic [4*K*XB-1:0]   x_data,
  output logic [S-1:0]        arvalid,
  input  logic [S-1:0]        arready,
  output logic [S*AW-1:0]     araddr,
  output logic [S*8-1:0]      arlen,
  input  logic [S-1:0]        rvalid,
  output logic [S-1:0]        rready,
  input  logic [S*128-1:0]    rdata,
  input  logic [S-1:0]        rlast,
  output logic                y_valid,
  input  logic                y_ready,
  output logic [15:0]         y_tau,
  output logic [9:0]          y_row,
  output logic [K*144-1:0]    y_data,
  output logic                busy, done, err
);
  logic t_valid, t_ready, t_last, p_valid, p_ready, p_empty; logic [11:0] t_data; logic [31:0] p_word; logic f_busy, p_busy;
  logic [4:0] cut; logic [14:0] left;
  logic s_xr, f_xr, s_pv, f_pv, x_busy; logic [31:0] s_pw, f_pw;
  assign x_ready = dense ? f_xr : s_xr; assign p_valid = dense ? f_pv : s_pv; assign p_word = dense ? f_pw : s_pw;
  bsf_fixplan #(.FAULT(FP == 3 ? 1 : 0)) u_fix (.clk, .rst_n, .start(start && dense), .d_in, .x_valid, .x_ready(f_xr), .p_valid(f_pv), .p_ready, .p_word(f_pw), .busy(x_busy));
  bsf_frontend #(.K(K), .XB(XB), .FAULT(FF)) u_fe (.clk, .rst_n, .start(start && !dense), .d_in, .budget, .st2, .x_sh, .x_valid(x_valid && !dense), .x_ready(s_xr), .x_data, .t_valid, .t_ready, .t_data, .t_last,
    .cut, .left, .scan_valid(), .busy(f_busy));
  bsf_planner #(.FAULT(FP)) u_pl (.clk, .rst_n, .start(start && !dense), .t_valid, .t_ready, .t_data, .t_last, .p_valid(s_pv), .p_ready(p_ready && !dense), .p_word(s_pw), .busy(p_busy), .done(), .empty(p_empty));

  logic [S-1:0] o_valid, o_ready, o_gend, dd_valid, l_busy; logic [2*S-1:0] o_kind, o_pt; logic [128*S-1:0] o_data; logic [12*S-1:0] o_col, o_tau, dd_tau;
  logic [4*S-1:0] o_beat; logic [10*S-1:0] o_row; logic [5:0] n_units; logic units_ok, r_done; logic [15:0] tiles_done;
  bs_replay #(.S(S), .OUT(OUT), .AW(AW), .ORD(ORD), .SF(1), .TL(TL), .FAULT(FR)) u_rep (.clk, .rst_n, .start, .mode(2'd1), .d_in({3'd0, d_in}), .n_tiles, .hs, .tl_en, .tl_clr, .tl_we, .tl_wd, .n0_base, .n1_base, .sc_base,
    .st_start(32'd0), .st_nreads(32'd0), .p_valid, .p_ready, .p_word, .p_empty, .tiles_done, .arvalid, .arready, .araddr, .arlen, .rvalid, .rready, .rdata, .rlast,
    .o_valid, .o_ready, .o_kind, .o_data, .o_pt, .o_col, .o_beat, .o_row, .o_tau, .o_gend, .v_valid(), .v_ready(1'b1), .v_data(), .done(r_done), .err, .pr_wait(), .n_units, .units_ok, .s_idle());

  logic [9:0] xwa; always_ff @(posedge clk or negedge rst_n) if (!rst_n) xwa <= '0; else if (start) xwa <= '0; else if (x_valid && x_ready) xwa <= xwa + 10'd1;
  logic [K-1:0] ren, rpar, rclr, yv, rdn; logic [8*K-1:0] radr; logic [S*K*144-1:0] rrd; logic [16*K-1:0] yt, td; logic [10*K-1:0] yr;
  genvar g, k;
  generate for (g = 0; g < S; g++) begin : g_s
    bsf_lanes #(.K(K), .XB(XB), .LDSP(LDSP), .FAULT(FL)) u_l (.clk, .rst_n, .start, .hs, .x_we(x_valid && x_ready), .x_wa(xwa), .x_wd(x_data),
      .i_valid(o_valid[g]), .i_ready(o_ready[g]), .i_sc(o_kind[2*g +: 2] == 2'd0), .i_data(o_data[128*g +: 128]), .i_pt(o_pt[2*g +: 2]), .i_col(o_col[12*g +: 12]),
      .i_beat(o_beat[4*g +: 4]), .i_row(o_row[10*g +: 10]), .i_tau(o_tau[12*g +: 12]), .i_gend(o_gend[g]), .dd_valid(dd_valid[g]), .dd_tau(dd_tau[12*g +: 12]),
      .rr_par(rpar[0]), .rr_addr(radr[7:0]), .rr_data(rrd[K*144*g +: K*144]), .rr_en(ren[0]), .rr_clr(rclr[0]), .busy(l_busy[g]));
  end
  for (k = 0; k < K; k++) begin : g_k
    logic [S*144-1:0] rk;
    for (g = 0; g < S; g++) begin : g_c assign rk[144*g +: 144] = rrd[K*144*g + 144*k +: 144]; end
    bs_reduce #(.S(S)) u_r (.clk, .rst_n, .start, .n_tiles, .hs, .n_units, .units_ok, .dd_valid, .dd_tau, .rr_en(ren[k]), .rr_par(rpar[k]), .rr_addr(radr[8*k +: 8]),
      .rr_data(rk), .rr_clr(rclr[k]), .y_valid(yv[k]), .y_ready, .y_tau(yt[16*k +: 16]), .y_row(yr[10*k +: 10]), .y_data(y_data[144*k +: 144]), .tiles_done(td[16*k +: 16]), .done(rdn[k]));
  end endgenerate
  assign tiles_done = td[15:0]; assign y_valid = yv[0]; assign y_tau = yt[15:0]; assign y_row = yr[9:0];
  logic act; always_ff @(posedge clk or negedge rst_n) if (!rst_n) act <= 1'b0; else if (start) act <= 1'b1; else if (done) act <= 1'b0;
  assign done = act && !start && r_done && rdn[0] && (l_busy == '0) && !f_busy && !p_busy && !x_busy; assign busy = act;
endmodule
