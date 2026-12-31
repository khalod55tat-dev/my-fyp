// bsf_head.sv -- LM head by word clusters on the shared-fetch engine (Run 48, 30 Dec 2026). Model: sim/2026-12-30_run48_cluster_head/.
//
// The rows of the head (one per word) are stored so that words with similar logits share a tile. A small probe matrix has one row per tile.
//   job 1 : probe matrix x the K tokens' x, all columns at 8 bits        --> bsf_tilesel (one cut, at most p_max tiles) --> tile list
//   job 2 : only the P listed tiles, K tokens, planes within the budget  --> y (y_tau = list position; the tile number is on l_tile when the list is written)
// Job 2 starts as soon as job 1 has ended: its front-end and planner run while the list is being made; the dispatcher waits for list entries and
// learns the length of the list when it is complete.
// Run 49: f_we marks tiles that the text makes likely: those of its words (stay marked until f_clr), and with f_next those that often follow the words of this
// pass (marked for one pass). The tile choice gives them f_bon bins off.
// The x of the K tokens is streamed once per job (x_ready).
`timescale 1ns/1ps
module bsf_head #(
  parameter int K = 4, parameter int XB = 9, parameter int S = 4, parameter int AW = 40, parameter int LP = 9,   // LP: log2 of the longest list
  parameter int LDSP = 0, parameter int FR = 0, parameter int FS = 0                                                                        // planted faults: replay, tile choice
) (
  input  logic                clk, rst_n, start,
  input  logic [12:0]         d_in,
  input  logic [K-1:0]        used,                    // tokens in this pass (others: x = 0)
  input  logic [8*K-1:0]      w,                       // relative x scales
  input  logic [11:0]         n_cl,                    // tiles in the head = rows of the probe matrix
  input  logic [11:0]         p_max,                   // most tiles read (<= 2^LP)
  input  logic [3:0]          c_sh, input logic [4:0] c_bmax,   // distance limit: bins 0 .. c_bmax of width 2^(19 + c_sh) / w
  input  logic                f_clr, f_we, f_next, input logic [10:0] f_tile, input logic [5:0] f_bon, output logic f_busy,   // Run 49: marked tiles get f_bon bins off
  input  logic [15:0]         p_tiles, input logic [1:0] p_hs, input logic [31:0] p_n0, p_n1, p_sc,          // probe matrix
  input  logic [1:0]          hs, input logic [14:0] budget, input logic [31:0] n0_base, n1_base, sc_base,   // head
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
  output logic                l_valid,
  output logic [11:0]         l_tile,
  output logic                y_valid,
  input  logic                y_ready,
  output logic [15:0]         y_tau,
  output logic [9:0]          y_row,
  output logic [K*144-1:0]    y_data,
  output logic                busy, done, err
);
  typedef enum logic [2:0] {IDLE, START1, JOB1, START2, JOB2} st_t;
  st_t st; logic e_start, e_done, e_busy, ph2, yv;
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin st <= IDLE; done <= 1'b0; end
    else begin
      done <= 1'b0;
      case (st)
        IDLE:   if (start) st <= START1;
        START1: st <= JOB1;
        JOB1:   if (e_done) st <= START2;
        START2: st <= JOB2;
        JOB2:   if (e_done) begin st <= IDLE; done <= 1'b1; end
        default: st <= IDLE;
      endcase
    end
  end
  assign busy = (st != IDLE); assign ph2 = (st == START2) || (st == JOB2); assign e_start = (st == START1) || (st == START2);
  logic [11:0] n_list; logic l_done;
  wire [10:0] nb = 11'(({p_tiles, 8'd0} >> p_hs));
  bsf_engine #(.K(K), .XB(XB), .S(S), .AW(AW), .LDSP(LDSP), .TL(LP), .FR(FR)) u_e (.clk, .rst_n, .start(e_start), .d_in, .n_tiles(!ph2 ? p_tiles : {4'd0, l_done ? n_list : p_max}), .hs(ph2 ? hs : p_hs),
    .budget(ph2 ? budget : {d_in, 2'b00}), .tl_en(ph2), .tl_clr(st == START1), .tl_we(l_valid), .tl_wd(l_tile), .n0_base(ph2 ? n0_base : p_n0), .n1_base(ph2 ? n1_base : p_n1), .sc_base(ph2 ? sc_base : p_sc),
    .x_valid, .x_ready, .x_data, .arvalid, .arready, .araddr, .arlen, .rvalid, .rready, .rdata, .rlast, .y_valid(yv), .y_ready(ph2 ? y_ready : 1'b1), .y_tau, .y_row, .y_data, .busy(e_busy), .done(e_done), .err);
  assign y_valid = yv && ph2;
  bsf_tilesel #(.K(K), .FAULT(FS)) u_s (.clk, .rst_n, .start(st == START1), .n_beats(nb[9:0]), .n_cl, .used, .w, .sh(c_sh), .bmax(c_bmax), .p_max, .f_clr, .f_we, .f_next, .f_tile, .f_bon, .f_busy, .y_valid(yv && !ph2), .y_data, .l_valid, .l_tile, .n_list, .l_done);
endmodule
