// bs_replay.sv -- BitSieve A3.1 replay side up to the lanes: Plan RAM, dispatcher, S x (AGU + router), STREAM merge
// (A3 §6.2 Plan RAM, §6.3, §6.4), top of RTL blocks 3-4 (Run 20, 2026-12-12).
//
//   planner --p_*--> Plan RAM (4128 x 32, 1 write + 1 read port, read latency 1)  <-- round-robin read arbiter <-- S AGUs
//                \--> dispatcher (unit table from the write stream) --grants--> S AGUs --AR--> S AXI HP read ports
//   S AXI R channels --> S routers (tag FIFOs) --> S labelled beat streams to the lanes (kind SC / operand)
//                                              \-> STREAM beats --> stream merge (2 x 256 B per slice) --> VU FIFO (64 B/cycle)
// One Plan RAM read port is enough: an entry yields >= 32 beats (>= 2 reads) per slice, so 4 slices need at most one
// entry read every 8 cycles on average; the arbiter conflict cycles are counted (pr_wait) for the report.
// Run 23 (Astra port 1): Plan RAM depth 4 128 = the analytic worst plan (32 groups x (1 SC + 64 N0 + 64 N1 runs) at
// d_in 4096), 13-b addresses; a write when full is refused (p_ready = 0) and sets err (it cannot happen for a
// descriptor that passes the bs_ctrl checks). The Run-20 RAM (4 096 x 32, 12-b addresses) wrapped silently: a
// 4 128-entry plan overwrote entries 0..31, harmless for one tile but wrong when tile 1 re-reads the plan.
// Run 23 (Astra port 5): the Plan RAM read is one enabled synchronous port: the granted AGU's address is muxed first
// (read_index), then pr_data <= pram[read_index] when any grant is given (no reset on pr_data), so synthesis maps the
// RAM to block RAM. The Run-20 form (one read statement per slice inside the grant loop) became 4 read ports in LUTRAM.
// AXI channels are flattened per port: araddr[AW*s +: AW], arlen[8*s +: 8], rdata[128*s +: 128].
`timescale 1ns/1ps
module bs_replay #(
  parameter int S        = 4,
  parameter int OUT      = 16,
  parameter int AW       = 40,
  parameter int PF       = 0,      // Run 22: AGU next-entry prefetch (0 off, 1 prefetch, 2 prefetch + preload)
  parameter int ORD      = 0,      // Run 26: dispatch order (0 plan order, 1 largest unit first once the plan is complete)
  parameter int SF       = 0,      // 1 = shared-fetch layout: one plane per run (rtl/sf); 0 = unchanged
  parameter int TL       = 0,      // Run 48: log2 of the tile list depth (bs_dispatch), 0 = no list
  parameter int FAULT    = 0       // 1-3 AGU, 4 router, 5 dispatcher, 6 stream merge (verification only)
) (
  input  logic              clk,
  input  logic              rst_n,
  input  logic              start,          // matrix / stream start (descriptor fields valid from here on)
  input  logic [1:0]        mode,
  input  logic [15:0]       d_in,
  input  logic [15:0]       n_tiles,
  input  logic [1:0]        hs = 2'd0,      // Run 41: tile height h = 1024 >> hs
  input  logic              tl_en = 1'b0, tl_clr = 1'b0, tl_we = 1'b0,   // Run 48: tile list (TL > 0)
  input  logic [11:0]       tl_wd = 12'd0,
  input  logic [31:0]       n0_base, n1_base, sc_base,
  input  logic [31:0]       st_start, st_nreads,
  // planner write stream (from bs_planner)
  input  logic              p_valid,
  output logic              p_ready,
  input  logic [31:0]       p_word,
  input  logic              p_empty,        // Run 23: planner finished without any entry
  // reduce progress
  input  logic [15:0]       tiles_done,
  // AXI HP read ports
  output logic [S-1:0]      arvalid,
  input  logic [S-1:0]      arready,
  output logic [S*AW-1:0]   araddr,
  output logic [S*8-1:0]    arlen,
  input  logic [S-1:0]      rvalid,
  output logic [S-1:0]      rready,
  input  logic [S*128-1:0]  rdata,
  input  logic [S-1:0]      rlast,
  // labelled beats to the lanes (one stream per slice)
  output logic [S-1:0]      o_valid,
  input  logic [S-1:0]      o_ready,
  output logic [S*2-1:0]    o_kind,
  output logic [S*128-1:0]  o_data,
  output logic [S*2-1:0]    o_pt,
  output logic [S*12-1:0]   o_col,
  output logic [S*4-1:0]    o_beat,
  output logic [S*10-1:0]   o_row,
  output logic [S*12-1:0]   o_tau,
  output logic [S-1:0]      o_gend,
  // VU FIFO (STREAM mode)
  output logic              v_valid,
  input  logic              v_ready,
  output logic [511:0]      v_data,
  // status
  output logic              done,           // level: everything issued and received
  output logic              err,
  output logic [31:0]       pr_wait,        // cycles some AGU waited for the Plan RAM port while another was served
  output logic [5:0]        n_units,        // Run 21: units per tile and plan-complete flag (for the reduce)
  output logic              units_ok,
  output logic [S-1:0]      s_idle           // Run 22: slice has no unit in hand and nothing outstanding (SLICE_IDLE)
);
  localparam int TW = 38;
  localparam int PD = (SF != 0) ? 6168 : 4128;         // Run 23: Plan RAM depth (analytic worst plan)
  // ---------------- Plan RAM
  (* ram_style = "block" *) logic [31:0] pram [0:PD-1];
  logic [12:0] pwa;
  logic        povf;               // Run 23: write refused (Plan RAM full) -> err
  assign p_ready = (pwa < 13'(PD));
  wire pw_fire = p_valid && p_ready;
  always_ff @(posedge clk) if (pw_fire) pram[pwa] <= p_word;
  always_ff @(posedge clk or negedge rst_n) if (!rst_n) pwa <= '0; else if (start) pwa <= '0; else if (pw_fire) pwa <= pwa + 13'd1;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) povf <= 1'b0; else if (start) povf <= 1'b0; else if (p_valid && !p_ready) povf <= 1'b1;

  // ---------------- Plan RAM read arbiter (round robin, 1 grant / cycle, data next cycle)
  logic [S-1:0]  pr_req, pr_gnt, pr_rv;
  logic [S*13-1:0] pr_addr;
  logic [31:0]   pr_data;
  logic [$clog2(S)-1:0] prr;
  logic pf; logic [$clog2(S)-1:0] pix;  // S must be a power of two
  always_comb begin
    pf = 1'b0; pr_gnt = '0; pix = prr;
    for (int k = 0; k < S; k++) begin
      if (!pf && pr_req[pix]) begin pr_gnt[pix] = 1'b1; pf = 1'b1; end
      pix = pix + 1'b1;
    end
  end
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin prr <= '0; pr_rv <= '0; pr_wait <= '0; end
    else begin
      pr_rv <= pr_gnt;
      if (start) pr_wait <= '0;
      else if ((pr_req & ~pr_gnt) != '0) pr_wait <= pr_wait + 32'd1;
      for (int s = 0; s < S; s++) if (pr_gnt[s]) prr <= $clog2(S)'(s + 1);
      if (start) prr <= '0;                                  // Run 44: round robin restarts at slice 0 every job
    end
  end
  // Run 23: one enabled synchronous read port (address muxed before the RAM)
  logic [12:0] read_index;
  always_comb begin
    read_index = '0;
    for (int s = 0; s < S; s++) if (pr_gnt[s]) read_index = pr_addr[13*s +: 13];
  end
  always_ff @(posedge clk) if (|pr_gnt) pr_data <= pram[read_index];

  // ---------------- dispatcher
  logic [S-1:0] dreq, dgnt;
  logic [12:0]  g_first; logic [15:0] g_tau; logic [31:0] g_noff, g_scoff;
  logic dbusy, ddone, dall;
  bs_dispatch #(.S(S), .ORD(ORD), .SF(SF), .TL(TL), .FAULT(FAULT)) u_disp (
    .clk, .rst_n, .start(start && mode != 2'd2), .d_in, .n_tiles, .hs, .tl_en, .tl_clr, .tl_we, .tl_wd, .plan_empty(p_empty), .pw_fire, .pw_word(p_word), .tiles_done,
    .req(dreq), .gnt(dgnt), .g_first, .g_tau, .g_noff, .g_scoff, .busy(dbusy), .done(ddone),
    .n_units, .plan_done(units_ok));
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) dall <= 1'b0; else if (start) dall <= 1'b0; else if (ddone) dall <= 1'b1;

  // ---------------- slices
  logic [S-1:0] tq_push, tq_full, r_done, s_done, s_err;
  logic [TW-1:0] tq_tag [0:S-1];
  logic [S-1:0] rv_valid, rv_ready;
  logic [S-1:0] ro_valid, ro_ready;
  logic [1:0]   ro_kind [0:S-1];
  genvar gs;
  generate for (gs = 0; gs < S; gs++) begin : g_slice
    bs_agu #(.SID(gs), .S(S), .OUT(OUT), .AW(AW), .TW(TW), .PF(PF), .SF(SF), .FAULT(FAULT)) u_agu (
      .clk, .rst_n, .start, .mode, .hs, .d_in(d_in[12:0]), .n0_base, .n1_base, .sc_base, .st_start, .st_nreads, .disp_done(dall),
      .req(dreq[gs]), .gnt(dgnt[gs]), .g_first, .g_tau, .g_noff, .g_scoff,
      .pr_req(pr_req[gs]), .pr_addr(pr_addr[13*gs +: 13]), .pr_gnt(pr_gnt[gs]), .pr_rvalid(pr_rv[gs]), .pr_data,
      .arvalid(arvalid[gs]), .arready(arready[gs]), .araddr(araddr[AW*gs +: AW]), .arlen(arlen[8*gs +: 8]),
      .tq_push(tq_push[gs]), .tq_tag(tq_tag[gs]), .tq_full(tq_full[gs]), .r_done(r_done[gs]), .idle(s_idle[gs]), .done(s_done[gs]));
    bs_router #(.OUT(OUT), .TW(TW), .SF(SF), .FAULT(FAULT)) u_rt (
      .clk, .rst_n, .start, .hs, .tq_push(tq_push[gs]), .tq_tag(tq_tag[gs]), .tq_full(tq_full[gs]),
      .rvalid(rvalid[gs]), .rready(rready[gs]), .rdata(rdata[128*gs +: 128]), .rlast(rlast[gs]), .r_done(r_done[gs]),
      .o_valid(ro_valid[gs]), .o_ready(ro_ready[gs]), .o_kind(ro_kind[gs]), .o_data(o_data[128*gs +: 128]),
      .o_pt(o_pt[2*gs +: 2]), .o_col(o_col[12*gs +: 12]), .o_beat(o_beat[4*gs +: 4]), .o_row(o_row[10*gs +: 10]),
      .o_tau(o_tau[12*gs +: 12]), .o_gend(o_gend[gs]), .err(s_err[gs]));
    // STREAM beats go to the merge, everything else to the lanes
    assign rv_valid[gs] = ro_valid[gs] && (ro_kind[gs] == 2'd2);
    assign o_valid[gs]  = ro_valid[gs] && (ro_kind[gs] != 2'd2);
    assign ro_ready[gs] = (ro_kind[gs] == 2'd2) ? rv_ready[gs] : o_ready[gs];
    assign o_kind[2*gs +: 2] = ro_kind[gs];
  end endgenerate

  logic m_done;
  bs_stream_merge #(.S(S), .FAULT(FAULT)) u_merge (
    .clk, .rst_n, .start(start && mode == 2'd2), .n_reads(st_nreads), .in_valid(rv_valid), .in_ready(rv_ready),
    .in_data(o_data), .v_valid, .v_ready, .v_data, .done(m_done));

  assign done = (&s_done) && (o_valid == '0) && ((mode != 2'd2) || m_done);
  assign err  = (|s_err) || povf;
endmodule
