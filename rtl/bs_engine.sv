// bs_engine.sv -- BitSieve A3.1 replay engine from the Plan RAM to y_tile (RTL blocks 3-6, Run 21, 2026-12-13).
//
//   planner --> bs_replay (Plan RAM, dispatcher, S x (AGU + router), STREAM merge) --S labelled beat streams-->
//   S x bs_lanes (operand bus, 64 lanes, acc banks, 4-DSP drain, partial y) --drain events / partial y-->
//   bs_reduce (S-way add, 4 rows/cycle) --> y_tile stream;  bs_reduce.tiles_done --> dispatcher ping-pong window.
// The x / tier RAM of every slice is written through one port (x_we; on the chip by the front-end tier stage), so the
// four copies hold the same data (4 x BRAM18).
`timescale 1ns/1ps
module bs_engine #(
  parameter int S     = 4,
  parameter int OUT   = 16,
  parameter int AW    = 40,
  parameter int PF    = 0,         // Run 22: AGU next-entry prefetch (0 = Run-20/21 behaviour, adopted; 1 / 2 measured, no gain)
  parameter int ORD   = 0,         // Run 26: dispatch order (bs_dispatch)
  parameter int FAULT = 0          // 1-6 replay side (Run 20), 7-9 lanes / drain, 10 reduce
) (
  input  logic              clk,
  input  logic              rst_n,
  input  logic              start,
  input  logic [1:0]        mode,
  input  logic              promo_en,
  input  logic [15:0]       d_in,
  input  logic [15:0]       n_tiles,
  input  logic [1:0]        hs = 2'd0,     // Run 41: tile height h = 1024 >> hs (descriptor w6[27:26])
  input  logic [31:0]       n0_base, n1_base, sc_base,
  input  logic [31:0]       st_start, st_nreads,
  input  logic              x_we,
  input  logic [11:0]       x_wa,
  input  logic [9:0]        x_wd,
  input  logic              x_we4,         // Run 22: 4-column x / tier write (front-end pass 2)
  input  logic [9:0]        x_wa4,
  input  logic [39:0]       x_wd4,
  input  logic              p_valid,
  output logic              p_ready,
  input  logic [31:0]       p_word,
  input  logic              p_empty,       // Run 23: planner finished without any entry (empty plan)
  output logic [S-1:0]      arvalid,
  input  logic [S-1:0]      arready,
  output logic [S*AW-1:0]   araddr,
  output logic [S*8-1:0]    arlen,
  input  logic [S-1:0]      rvalid,
  output logic [S-1:0]      rready,
  input  logic [S*128-1:0]  rdata,
  input  logic [S-1:0]      rlast,
  output logic              v_valid,
  input  logic              v_ready,
  output logic [511:0]      v_data,
  output logic              y_valid,
  input  logic              y_ready,       // Run 23: y beat accepted (scratchpad port B / tracker)
  output logic [15:0]       y_tau,
  output logic [9:0]        y_row,
  output logic [4*36-1:0]   y_data,
  output logic [15:0]       tiles_done,
  output logic              done,
  output logic              err,
  output logic [31:0]       pr_wait,
  output logic [S*32-1:0]   stall_cnt,
  output logic [S*32-1:0]   beat_cnt,
  output logic [S-1:0]      s_idle          // Run 22: per-slice idle (monitor SLICE_IDLE)
);
  logic [S-1:0]   o_valid, o_ready, o_gend;
  logic [S*2-1:0] o_kind, o_pt;
  logic [S*128-1:0] o_data;
  logic [S*12-1:0] o_col, o_tau;
  logic [S*4-1:0]  o_beat;
  logic [S*10-1:0] o_row;
  logic [5:0]      n_units; logic units_ok, r_done;
  logic [S-1:0]    dd_valid, l_busy;
  logic [S*12-1:0] dd_tau;
  logic            rr_en, rr_par, rr_clr; logic [7:0] rr_addr;
  logic [S*144-1:0] rr_data;

  bs_replay #(.S(S), .OUT(OUT), .AW(AW), .PF(PF), .ORD(ORD), .FAULT(FAULT)) u_rep (
    .clk, .rst_n, .start, .mode, .d_in, .n_tiles, .hs, .n0_base, .n1_base, .sc_base, .st_start, .st_nreads,
    .p_valid, .p_ready, .p_word, .p_empty, .tiles_done,
    .arvalid, .arready, .araddr, .arlen, .rvalid, .rready, .rdata, .rlast,
    .o_valid, .o_ready, .o_kind, .o_data, .o_pt, .o_col, .o_beat, .o_row, .o_tau, .o_gend,
    .v_valid, .v_ready, .v_data, .done(r_done), .err, .pr_wait, .n_units, .units_ok, .s_idle);

  genvar gs;
  generate for (gs = 0; gs < S; gs++) begin : g_l
    bs_lanes #(.FAULT(FAULT)) u_l (
      .clk, .rst_n, .start, .promo_en, .hs, .x_we, .x_wa, .x_wd, .x_we4, .x_wa4, .x_wd4,
      .i_valid(o_valid[gs]), .i_ready(o_ready[gs]), .i_kind(o_kind[2*gs +: 2]), .i_data(o_data[128*gs +: 128]),
      .i_pt(o_pt[2*gs +: 2]), .i_col(o_col[12*gs +: 12]), .i_beat(o_beat[4*gs +: 4]), .i_row(o_row[10*gs +: 10]),
      .i_tau(o_tau[12*gs +: 12]), .i_gend(o_gend[gs]),
      .dd_valid(dd_valid[gs]), .dd_tau(dd_tau[12*gs +: 12]),
      .rr_en, .rr_par, .rr_addr, .rr_data(rr_data[144*gs +: 144]), .rr_clr,
      .busy(l_busy[gs]), .stall_cnt(stall_cnt[32*gs +: 32]), .beat_cnt(beat_cnt[32*gs +: 32]));
  end endgenerate

  logic red_done;
  bs_reduce #(.S(S), .FAULT(FAULT)) u_red (
    .clk, .rst_n, .start(start && mode != 2'd2), .n_tiles, .hs, .n_units, .units_ok, .dd_valid, .dd_tau,
    .rr_en, .rr_par, .rr_addr, .rr_data, .rr_clr, .y_valid, .y_ready, .y_tau, .y_row, .y_data, .tiles_done, .done(red_done));

  assign done = r_done && ((mode == 2'd2) || (red_done && (l_busy == '0)));
endmodule
