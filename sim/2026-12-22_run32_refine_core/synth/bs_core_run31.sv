// bs_core.sv -- BitSieve A3.1 engine top from the descriptor to y (Run 22, 2026-12-14): bs_ctrl (block 7) +
// bs_frontend + bs_planner (blocks 1-2) + bs_engine (blocks 3-6). First RTL top that runs a whole matrix from x in
// the scratchpad to y_int in the scratchpad with nothing modelled except the scratchpad and the HP ports.
//
//   scratchpad port A (read, 32 b, data next cycle): descriptor words (DESC) and x words (front-end, 4 int8 per word,
//                     word address x_src + i); the front-end never reads during DESC.
//   front-end tier stream --> planner --> Plan RAM (bs_engine)      (one 4-column tier word per cycle)
//                         \-> x / tier RAMs of the 4 lane blocks (4-column write, Run 22 x_we4 port)
//   Run 23 (Astra port 4): sb_ready back-pressures the reduce (4-entry y queue); a write happens on sb_we && sb_ready.
//   y_tile (4 rows per cycle, rows row + 16k, k = 0..3) --> scratchpad port B: 64-b words, row r of tile tau at
//                     y_dst + 1024*tau + r (36-b y_int sign-extended); the 4 rows differ in row[5:4], so a 4-bank
//                     scratchpad (bank = row[5:4]) takes them in one cycle.
// STREAM descriptors (mode 2) start only the engine; the VU FIFO port is passed through.
// Run 29 (2026-12-17): LM-head pass 1 in bs_core. With w0.topk_en the y stream goes engine -> bs_gumbel (block 10,
//   noise added when w0.gumbel_en, else y unchanged, 30-cycle pipeline) -> bs_topk (block 9, K = 2^log2K) instead of
//   port B; the tracker writes its K result words {[57:40] row, [39:0] ok} in the golden descending order as single
//   64-b words at y_dst + i (new port sk_*, same port-B ready). n_rows = 1024 n_tiles - w6[31:16]. The Gumbel CSRs
//   (GSEED + write pulse, TOK, GSCALE, GSH) are inputs; rk_ok is an output (A3 §7.1). Monitor registers 12-15 read the
//   tracker counters of the last head descriptor: 12 TOPK_CAND, 13 TOPK_INS, 14 TOPK_STALL (reduce cycles held), 15
//   TOPK_CYC. TOPK = 0 builds the Run-28 core (topk_en descriptors are then rejected).
`timescale 1ns/1ps
module bs_core #(
  parameter int S     = 4,
  parameter int OUT   = 16,
  parameter int AW    = 40,
  parameter int PF    = 0,          // AGU next-entry prefetch (Run 22: no gain, off)
  parameter int ORD   = 1,          // Run 26: dispatch order (bs_dispatch): 1 = largest unit first once the plan is complete (adopted;
                                    // bs_engine / bs_replay / bs_dispatch keep default 0 for the in-order unit tests of Runs 20-25)
  parameter int TOPK  = 1,          // Run 29: 1 = top-K tracker + Gumbel noise unit on the y stream (LM-head descriptors)
  parameter int LK    = 9,          // Run 29: K <= 2^LK
  parameter     ROM_FILE = "bs_gumbel_rom.hex",
  parameter int FAULT = 0,
  parameter int FAULT_CTL = 0      // 1 = x RAM word address not advanced (lanes read stale x), 2 = y written at y_dst + row only,
                                   // 3 = descriptor chain ignored (bs_ctrl); Run 29: 4 = noise unit never adds noise,
                                   // 5 = n_pad ignored, 6 = RUN ends without waiting for the tracker, 7 = START does not
                                   // wait for rk_ok, 8 = tracker writes at y_dst + i + 1
) (
  input  logic              clk,
  input  logic              rst_n,
  // command interface (PCPI decoder)
  input  logic              cmd_cfg,
  input  logic [15:0]       cmd_addr,
  input  logic              cmd_run,
  output logic              busy,
  output logic              irq,
  output logic              job_done,
  input  logic [3:0]        stat_sel,
  output logic [63:0]       stat_data,
  // scratchpad
  output logic              sa_re,
  output logic [15:0]       sa_addr,
  input  logic [31:0]       sa_rdata,
  output logic              sb_we,
  output logic [15:0]       sb_addr,      // address of the first of the 4 rows (rows sb_addr + 16k)
  output logic [4*36-1:0]   sb_wdata,
  input  logic              sb_ready,     // Run 23: scratchpad port B accepts the 4-row write
  // Run 29: LM-head result words (one 64-b word per write, same port B, same ready)
  output logic              sk_we,
  output logic [15:0]       sk_addr,
  output logic [63:0]       sk_wdata,
  // Run 29: Gumbel-mode CSRs (A3 §7.1)
  input  logic [63:0]       g_seed,
  input  logic              g_seed_load,  // pulse: GSEED written -> 21-cycle round-key FSM
  output logic              g_rk_ok,
  input  logic [13:0]       g_tok,
  input  logic [17:0]       g_scale,
  input  logic [4:0]        g_sh,
  // AXI HP read ports
  output logic [S-1:0]      arvalid,
  input  logic [S-1:0]      arready,
  output logic [S*AW-1:0]   araddr,
  output logic [S*8-1:0]    arlen,
  input  logic [S-1:0]      rvalid,
  output logic [S-1:0]      rready,
  input  logic [S*128-1:0]  rdata,
  input  logic [S-1:0]      rlast,
  input  logic [S*2-1:0]    rresp,        // Run 23: AXI read response per port (0 OKAY), valid with rvalid
  // VU FIFO (STREAM)
  output logic              v_valid,
  input  logic              v_ready,
  output logic [511:0]      v_data,
  output logic              err
);
  // ---------------- control
  logic start; logic [1:0] mode; logic promo; logic [2:0] theta; logic [15:0] d_in, n_tiles, x_src, y_dst;
  logic [31:0] n0b, n1b, scb, st_start, st_nreads; logic [12:0] n_hi, n_any;
  logic d_re; logic [15:0] d_addr;
  logic eng_done, fe_busy, pl_busy, pw_fire, tile_ev, p_empty; logic [31:0] p_word; logic p_valid, p_ready;
  logic ctl_err, eng_err, rerr_ev;
  logic topk_en, gumbel_en, tk_busy, g_seeded; logic [3:0] log2k; logic [17:0] n_rows; logic [63:0] ctl_stat;
  logic [S-1:0] s_idle; logic [S*32-1:0] stall_c, beat_c; logic [15:0] tiles_done, td_q; logic [31:0] stall_sum;
  always_comb begin stall_sum = '0; for (int k = 0; k < S; k++) stall_sum = stall_sum + stall_c[32*k +: 32]; end
  always_ff @(posedge clk or negedge rst_n) if (!rst_n) td_q <= '0; else td_q <= tiles_done;
  assign tile_ev = (tiles_done != td_q) && (tiles_done != 16'd0);
  assign pw_fire = p_valid && p_ready;

  bs_ctrl #(.S(S), .TOPK(TOPK), .LK(LK), .FAULT(FAULT_CTL)) u_ctl (
    .clk, .rst_n, .cmd_cfg, .cmd_addr, .cmd_run, .busy, .irq, .job_done,
    .d_re, .d_addr, .d_rdata(sa_rdata),
    .start, .mode, .promo_en(promo), .theta, .d_in, .n_tiles, .n0_base(n0b), .n1_base(n1b), .sc_base(scb),
    .st_start, .st_nreads, .x_src, .y_dst, .n_hi, .n_any,
    .topk_en, .log2k, .gumbel_en, .n_rows, .tk_busy, .g_seeded, .g_rk_ok,
    .eng_done, .fe_busy, .pl_busy,
    .ev_rbeat(rvalid & rready), .ev_ar(arvalid & arready), .ev_rvalid(rvalid), .ev_idle(s_idle),
    .ev_pw(pw_fire), .ev_pword(p_word), .ev_tile(tile_ev), .ev_stall(stall_sum), .ev_rerr(rerr_ev), .stat_sel, .stat_data(ctl_stat),
    .err(ctl_err));
  // Run 23: bus error = an accepted R beat with RRESP != OKAY on any port
  always_comb begin rerr_ev = 1'b0; for (int k = 0; k < S; k++) rerr_ev |= rvalid[k] && rready[k] && (rresp[2*k +: 2] != 2'b00); end

  // ---------------- front-end + planner (normal modes only)
  logic fs; assign fs = start && (mode != 2'd2);
  logic fx_re; logic [9:0] fx_addr; logic t_valid, t_ready, t_last; logic [7:0] t_data; logic [31:0] t_x;
  bs_frontend #(.CPC(4), .DMAX(4096)) u_fe (
    .clk, .rst_n, .start(fs), .mode, .d_in(d_in[12:0]), .n_hi, .n_any,
    .x_re(fx_re), .x_addr(fx_addr), .x_rdata(sa_rdata),
    .t_valid, .t_ready, .t_data, .t_last, .t_x,
    .scan_valid(), .bh(), .ba(), .rh(), .ra(), .hist_o(), .part_o(), .busy(fe_busy), .done());
  bs_planner #(.CPC(4), .G(128)) u_pl (
    .clk, .rst_n, .start(fs), .mode, .theta, .t_valid, .t_ready, .t_data, .t_last,
    .p_valid, .p_ready, .p_word, .busy(pl_busy), .done(), .empty(p_empty));
  assign sa_re   = d_re || fx_re;
  assign sa_addr = d_re ? d_addr : x_src + {6'd0, fx_addr};

  // x / tier RAM writes: one tier word (4 columns) per accepted tier beat
  logic [9:0] xw; logic x_we4; logic [39:0] x_wd4;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) xw <= '0; else if (fs) xw <= '0; else if (x_we4 && FAULT_CTL != 1) xw <= xw + 10'd1;
  assign x_we4 = t_valid && t_ready;
  always_comb for (int k = 0; k < 4; k++) x_wd4[10*k +: 10] = {t_data[2*k +: 2], t_x[8*k +: 8]};

  // ---------------- engine (blocks 3-6)
  logic y_valid, e_y_ready; logic [15:0] y_tau; logic [9:0] y_row; logic [4*36-1:0] y_data;
  bs_engine #(.S(S), .OUT(OUT), .AW(AW), .PF(PF), .ORD(ORD), .FAULT(FAULT)) u_eng (
    .clk, .rst_n, .start, .mode, .promo_en(promo), .d_in, .n_tiles, .n0_base(n0b), .n1_base(n1b), .sc_base(scb),
    .st_start, .st_nreads, .x_we(1'b0), .x_wa(12'd0), .x_wd(10'd0), .x_we4, .x_wa4(xw), .x_wd4,
    .p_valid, .p_ready, .p_word, .p_empty,
    .arvalid, .arready, .araddr, .arlen, .rvalid, .rready, .rdata, .rlast,
    .v_valid, .v_ready, .v_data, .y_valid, .y_ready(e_y_ready), .y_tau, .y_row, .y_data, .tiles_done,
    .done(eng_done), .err(eng_err), .pr_wait(), .stall_cnt(stall_c), .beat_cnt(beat_c), .s_idle);

  // ---------------- Run 29: LM-head path (noise unit -> top-K tracker)
  logic tk_on, g_y_ready, k_valid, k_ready, o_valid; logic [15:0] k_tau, o_addr; logic [9:0] k_row;
  logic [4*36-1:0] k_data; logic [63:0] o_data; logic [31:0] tk_cand, tk_ins, tk_stall, tk_cyc;
  assign tk_on = (TOPK != 0) && topk_en && (mode != 2'd2);
  always_ff @(posedge clk or negedge rst_n) if (!rst_n) g_seeded <= 1'b0; else if (g_seed_load) g_seeded <= 1'b1;
  generate if (TOPK != 0) begin : g_head
    bs_gumbel #(.ROM_FILE(ROM_FILE)) u_gnu (
      .clk, .rst_n, .gseed(g_seed), .seed_load(g_seed_load), .rk_ok(g_rk_ok),
      .gumbel_en(gumbel_en && FAULT_CTL != 4), .tok(g_tok), .gscale(g_scale), .gsh(g_sh),
      .y_valid(y_valid && tk_on), .y_ready(g_y_ready), .y_tau, .y_row, .y_data,
      .k_valid, .k_ready, .k_tau, .k_row, .k_data);
    bs_topk #(.LK(LK)) u_tk (
      .clk, .rst_n, .start(start && tk_on), .log2k, .n_rows, .n_tiles, .o_base(y_dst),
      .y_valid(k_valid), .y_ready(k_ready), .y_tau(k_tau), .y_row(k_row), .y_data(k_data),
      .o_valid, .o_ready(sb_ready || ctl_err), .o_addr, .o_data, .busy(tk_busy), .done(),
      .st_cand(tk_cand), .st_ins(tk_ins), .st_stall(tk_stall), .st_cyc(tk_cyc));
  end else begin : g_nohead
    assign g_rk_ok = 1'b0; assign g_y_ready = 1'b1; assign tk_busy = 1'b0; assign o_valid = 1'b0;
    assign o_addr = '0; assign o_data = '0; assign k_valid = 1'b0; assign k_tau = '0; assign k_row = '0; assign k_data = '0;
    assign tk_cand = '0; assign tk_ins = '0; assign tk_stall = '0; assign tk_cyc = '0;
  end endgenerate
  assign e_y_ready = tk_on ? g_y_ready : (sb_ready || ctl_err);
  assign sk_we     = o_valid && !ctl_err;
  assign sk_addr   = (FAULT_CTL == 8) ? o_addr + 16'd1 : o_addr;
  assign sk_wdata  = o_data;
  always_comb case (stat_sel)
    4'd12: stat_data = {32'd0, tk_cand};
    4'd13: stat_data = {32'd0, tk_ins};
    4'd14: stat_data = {32'd0, tk_stall};
    4'd15: stat_data = {32'd0, tk_cyc};
    default: stat_data = ctl_stat;
  endcase

  // ---------------- y to the scratchpad
  assign sb_we    = y_valid && !tk_on && !ctl_err;      // Run 23: results of an errored job are discarded (queue still drains)
  assign err      = ctl_err || eng_err;
  assign sb_addr  = (FAULT_CTL == 2) ? y_dst + {6'd0, y_row} : y_dst + {y_tau[5:0], 10'd0} + {6'd0, y_row};
  assign sb_wdata = y_data;
endmodule
