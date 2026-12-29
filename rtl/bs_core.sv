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
// Run 32 (2026-12-22): LM-head pass 2 in bs_core. With w0.refine_en[6] (topk_en descriptors, d_in = 1024) bs_refine
//   (block 11) runs in the same descriptor:
//   - x: the refine unit's x buffer is filled by snooping the front-end's x reads on port A (4 words -> one 128-b word),
//     so pass 2 uses exactly the INT8 x of pass 1 with no extra read;
//   - rows: each tracker word is also handed to the refine unit's row list in the same cycle (the tracker waits while the
//     list is full); rows are accepted only after the engine is done, and from then on the 4 HP ports belong to the
//     refine unit (no engine read can be outstanding: the tracker's output starts after the last tile);
//   - results on the sk_* port (tracker words have priority): y_dst + i tracker word i (as Run 29), y_dst + K + i
//     refine word {[49:32] row, [31:0] z fp32} of the same row as tracker word i (the tracker emits its words by
//     extract-min, i = K-1 first, so the k-th row list entry / refine word goes to y_dst + 2K - 1 - k),
//     y_dst + 2K token word {[49:32] row, [31:0] score fp32},
//     y_dst + 2K + 1 {[63:32] pass-2 cycles (first row accepted .. done), [31:0] z of the token};
//   - pass-2 CSRs are inputs (bs_soc maps them at 0x1100_0018 .. 0x24): rf_qbase, rf_scbase, rf_sx, rf_invt; the Gumbel
//     score uses gumbel_en, TOK and the round keys of the pass-1 noise unit (same seed and TOK: same g as pass 1);
//   - RUN ends when the tracker, the refine unit and both token words are done (reported as tk_busy to bs_ctrl).
//   Counters: BEATS_TOTAL / AXI_TXN include the pass-2 reads (65 beats, 5 reads per row); BEATS_PLANNED is pass 1 only.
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
  parameter int SPY   = 65536,      // Run 33: scratchpad size in 64-b words (y / result bounds check); bs_soc 8 192
  parameter int SPX   = 65536,      // Run 33: scratchpad size in 32-b words (x bounds check); bs_soc 16 384
  parameter int REFINE = 1,         // Run 32: 1 = refine unit (LM-head pass 2) on the tracker's output (needs TOPK = 1)
  parameter int YWR   = 1,          // Run 46: 1 = fp16 Y writer (block 13) for w0.y16_en descriptors
  parameter int SSMAX = 8192,       // Run 46: rows per y16 descriptor (SS banks 4 x SSMAX/32 x 128 b)
  parameter int FAULT_YW = 0,       // Run 46: bs_ywr FAULT (verification only)
  parameter int FAULT = 0,
  parameter int FAULT_CTL = 0      // 1 = x RAM word address not advanced (lanes read stale x), 2 = y written at y_dst + row only,
                                   // 3 = descriptor chain ignored (bs_ctrl); Run 29: 4 = noise unit never adds noise,
                                   // 5 = n_pad ignored, 6 = RUN ends without waiting for the tracker, 7 = START does not
                                   // wait for rk_ok, 8 = tracker writes at y_dst + i + 1; Run 32: 9 = refine words at
                                   // y_dst + i (over the tracker words), 10 = x snoop one 128-b word off, 11 = tracker
                                   // advances without the refine unit's ready (rows lost), 12 = pass 2 greedy in Gumbel
                                   // mode, 13 = RUN ends without waiting for pass 2; Run 33: 14 = scratchpad bounds check off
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
  // Run 32: LM-head pass-2 CSRs
  input  logic [31:0]       rf_qbase,     // byte offset of the Q region (row r at rf_qbase + 1024 r), 1 KB aligned
  input  logic [31:0]       rf_scbase,    // byte offset of the scale region (row r at rf_scbase + 16 r), 16-B aligned
  input  logic [31:0]       rf_sx,        // fp32 s_x
  input  logic [31:0]       rf_invt,      // fp32 1/T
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
  logic start; logic [1:0] mode; logic promo; logic [2:0] theta; logic [15:0] d_in, n_tiles, x_src, y_dst; logic [1:0] hs;
  logic [31:0] n0b, n1b, scb, st_start, st_nreads; logic [12:0] n_hi, n_any;
  logic d_re; logic [15:0] d_addr;
  logic eng_done, fe_busy, pl_busy, pw_fire, tile_ev, p_empty; logic [31:0] p_word; logic p_valid, p_ready;
  logic ctl_err, eng_err, rerr_ev;
  logic y16_en, y16_on, yw_ld, yw_busy, yw_ready, yw_valid; logic [31:0] y16_sx; logic [15:0] yw_addr; logic [63:0] yw_data;
  logic topk_en, gumbel_en, tk_busy, g_seeded, refine_en, rf_cfg_ok, hd_busy; logic [3:0] log2k; logic [17:0] n_rows; logic [63:0] ctl_stat;
  logic [S-1:0] s_idle; logic [S*32-1:0] stall_c, beat_c; logic [15:0] tiles_done, td_q; logic [31:0] stall_sum;
  always_comb begin stall_sum = '0; for (int k = 0; k < S; k++) stall_sum = stall_sum + stall_c[32*k +: 32]; end
  always_ff @(posedge clk or negedge rst_n) if (!rst_n) td_q <= '0; else td_q <= tiles_done;
  assign tile_ev = (tiles_done != td_q) && (tiles_done != 16'd0);
  assign pw_fire = p_valid && p_ready;

  bs_ctrl #(.S(S), .TOPK(TOPK), .LK(LK), .REFINE(REFINE), .SPY(SPY), .SPX(SPX), .YWR(YWR), .SSMAX(SSMAX), .FAULT(FAULT_CTL)) u_ctl (
    .clk, .rst_n, .cmd_cfg, .cmd_addr, .cmd_run, .busy, .irq, .job_done,
    .d_re, .d_addr, .d_rdata(sa_rdata),
    .start, .mode, .promo_en(promo), .theta, .d_in, .n_tiles, .hs, .n0_base(n0b), .n1_base(n1b), .sc_base(scb),
    .st_start, .st_nreads, .x_src, .y_dst, .n_hi, .n_any,
    .topk_en, .log2k, .gumbel_en, .n_rows, .tk_busy(hd_busy), .g_seeded, .g_rk_ok, .refine_en, .rf_cfg_ok,
    .y16_en, .sx(y16_sx),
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

  // ---------------- engine (blocks 3-6); Run 32: its HP ports go through the pass-2 mux below
  logic [S-1:0] e_arvalid, e_arready, e_rvalid, e_rready, e_rlast; logic [S*AW-1:0] e_araddr; logic [S*8-1:0] e_arlen;
  logic y_valid, e_y_ready; logic [15:0] y_tau; logic [9:0] y_row; logic [4*36-1:0] y_data;
  bs_engine #(.S(S), .OUT(OUT), .AW(AW), .PF(PF), .ORD(ORD), .FAULT(FAULT)) u_eng (
    .clk, .rst_n, .start, .mode, .promo_en(promo), .d_in, .n_tiles, .hs, .n0_base(n0b), .n1_base(n1b), .sc_base(scb),
    .st_start, .st_nreads, .x_we(1'b0), .x_wa(12'd0), .x_wd(10'd0), .x_we4, .x_wa4(xw), .x_wd4,
    .p_valid, .p_ready, .p_word, .p_empty,
    .arvalid(e_arvalid), .arready(e_arready), .araddr(e_araddr), .arlen(e_arlen), .rvalid(e_rvalid), .rready(e_rready),
    .rdata, .rlast(e_rlast),
    .v_valid, .v_ready, .v_data, .y_valid, .y_ready(e_y_ready), .y_tau, .y_row, .y_data, .tiles_done,
    .done(eng_done), .err(eng_err), .pr_wait(), .stall_cnt(stall_c), .beat_cnt(beat_c), .s_idle);

  // ---------------- Run 29: LM-head path (noise unit -> top-K tracker)
  logic tk_on, g_y_ready, k_valid, k_ready, o_valid; logic [15:0] k_tau, o_addr; logic [9:0] k_row;
  logic [4*36-1:0] k_data; logic [63:0] o_data; logic [31:0] tk_cand, tk_ins, tk_stall, tk_cyc;
  logic [22*16-1:0] g_rk; logic o_ready;
  assign tk_on = (TOPK != 0) && topk_en && (mode != 2'd2);
  always_ff @(posedge clk or negedge rst_n) if (!rst_n) g_seeded <= 1'b0; else if (g_seed_load) g_seeded <= 1'b1;
  generate if (TOPK != 0) begin : g_head
    bs_gumbel #(.ROM_FILE(ROM_FILE)) u_gnu (
      .clk, .rst_n, .gseed(g_seed), .seed_load(g_seed_load), .rk_ok(g_rk_ok),
      .gumbel_en(gumbel_en && FAULT_CTL != 4), .tok(g_tok), .gscale(g_scale), .gsh(g_sh),
      .y_valid(y_valid && tk_on), .y_ready(g_y_ready), .y_tau, .y_row, .y_data,
      .k_valid, .k_ready, .k_tau, .k_row, .k_data, .rk_o(g_rk));
    bs_topk #(.LK(LK)) u_tk (
      .clk, .rst_n, .start(start && tk_on), .log2k, .n_rows, .n_tiles, .o_base(y_dst),
      .y_valid(k_valid), .y_ready(k_ready), .y_tau(k_tau), .y_row(k_row), .y_data(k_data),
      .o_valid, .o_ready(o_ready), .o_addr, .o_data, .busy(tk_busy), .done(),
      .st_cand(tk_cand), .st_ins(tk_ins), .st_stall(tk_stall), .st_cyc(tk_cyc));
  end else begin : g_nohead
    assign g_rk_ok = 1'b0; assign g_y_ready = 1'b1; assign tk_busy = 1'b0; assign o_valid = 1'b0;
    assign o_addr = '0; assign o_data = '0; assign k_valid = 1'b0; assign g_rk = '0; assign k_tau = '0; assign k_row = '0; assign k_data = '0;
    assign tk_cand = '0; assign tk_ins = '0; assign tk_stall = '0; assign tk_cyc = '0;
  end endgenerate
  assign e_y_ready = tk_on ? g_y_ready : y16_on ? yw_ready : (sb_ready || ctl_err);

  // ---------------- Run 32: LM-head pass 2 (bs_refine, block 11)
  logic rf_on, rf_start, eng_fin, rf_sel, rf_busy, rf_done, rf_err, rl_valid, rl_ready, z_valid, z_ready, tk_w, st_d;
  logic [63:0] z_word; logic [17:0] rf_row; logic [31:0] rf_sc, rf_z, rf_cyc, p2_cyc; logic [1:0] tw; logic p2_on;
  logic [10:0] zc; logic [15:0] kk;
  logic [S-1:0] r_arvalid, r_rready; logic [S*32-1:0] r_araddr; logic [S*4-1:0] r_arlen;
  assign rf_cfg_ok = (rf_qbase[9:0] == 10'd0) && (rf_scbase[3:0] == 4'd0);
  assign rf_on     = (REFINE != 0) && (TOPK != 0) && tk_on && refine_en;
  assign rf_start  = start && rf_on;
  assign kk        = 16'd1 << log2k;
  // x snoop: front-end x word i (32 b, 4 int8) arrives one cycle after fx_re; 4 words -> refine x word i / 4
  logic xs_v; logic [9:0] xs_a; logic [31:0] xs_w [0:2]; logic rx_we; logic [5:0] rx_a; logic [127:0] rx_d;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin xs_v <= 1'b0; xs_a <= '0; end else begin xs_v <= fx_re && !d_re; xs_a <= fx_addr; end
  always_ff @(posedge clk) if (xs_v && xs_a[1:0] != 2'd3) xs_w[xs_a[1:0]] <= sa_rdata;
  assign rx_we = xs_v && (xs_a[1:0] == 2'd3) && (xs_a[9:8] == 2'd0);
  assign rx_a  = (FAULT_CTL == 10) ? xs_a[7:2] + 6'd1 : xs_a[7:2];
  assign rx_d  = {sa_rdata, xs_w[2], xs_w[1], xs_w[0]};
  // engine finished (done is a level; the blocks leave done in the cycle after start, so ignore start and start + 1):
  // from then on the refine unit owns the HP ports
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin eng_fin <= 1'b0; st_d <= 1'b0; end
    else begin
      st_d <= start;
      if (start) eng_fin <= 1'b0;
      else if (rf_on && eng_done && !st_d && busy) eng_fin <= 1'b1;
    end
  assign rf_sel = rf_on && eng_fin;
  // tracker word -> scratchpad and refine row list in the same cycle
  assign tk_w     = o_valid && (!rf_on || (rl_ready && eng_fin) || FAULT_CTL == 11);
  assign o_ready  = (sb_ready || ctl_err) && (!rf_on || (rl_ready && eng_fin) || FAULT_CTL == 11);
  assign rl_valid = rf_on && eng_fin && o_valid && (sb_ready || ctl_err);
  assign z_ready  = (sb_ready || ctl_err) && !tk_w;
  generate if (REFINE != 0 && TOPK != 0) begin : g_ref
    bs_refine #(.S(S), .OUT(OUT), .ROM_FILE(ROM_FILE)) u_rf (
      .clk, .rst_n, .start(rf_start), .n_rows(kk[10:0]), .q_base(rf_qbase), .sc_base(rf_scbase), .sx(rf_sx), .invt(rf_invt),
      .gumbel_en(gumbel_en && FAULT_CTL != 12), .tok(g_tok), .rk(g_rk),
      .x_we(rx_we), .x_addr(rx_a), .x_wdata(rx_d), .rl_valid, .rl_ready, .rl_row(o_data[57:40]),
      .arvalid(r_arvalid), .arready(arready & {S{rf_sel}}), .araddr(r_araddr), .arlen(r_arlen),
      .rvalid(rvalid & {S{rf_sel}}), .rready(r_rready), .rdata, .rlast, .rresp,
      .z_valid, .z_ready, .z_word, .busy(rf_busy), .done(rf_done), .err(rf_err),
      .tok_row(rf_row), .best_sc(rf_sc), .best_z(rf_z), .cyc_run(rf_cyc));
  end else begin : g_noref
    assign rl_ready = 1'b0; assign r_arvalid = '0; assign r_araddr = '0; assign r_arlen = '0; assign r_rready = '0;
    assign z_valid = 1'b0; assign z_word = '0; assign rf_busy = 1'b0; assign rf_done = 1'b0; assign rf_err = 1'b0;
    assign rf_row = '0; assign rf_sc = '0; assign rf_z = '0; assign rf_cyc = '0;
  end endgenerate
  // ---------------- Run 46: fp16 Y writer (block 13): SS loader on the HP ports at start, then final scale + fp16 on the y stream
  logic [S-1:0] w_arvalid, w_rready; logic [S*AW-1:0] w_araddr; logic [S*8-1:0] w_arlen;
  assign y16_on = (YWR != 0) && y16_en && !topk_en && (mode != 2'd2);
  generate if (YWR != 0) begin : g_ywr
    bs_ywr #(.S(S), .OUT(OUT), .AW(AW), .SSMAX(SSMAX), .FAULT(FAULT_YW)) u_yw (
      .clk, .rst_n, .start(start && y16_on), .d_in, .n_tiles, .hs, .sc_base(scb), .sx(y16_sx), .y_dst,
      .ld_busy(yw_ld), .arvalid(w_arvalid), .arready(arready & {S{yw_ld}}), .araddr(w_araddr), .arlen(w_arlen),
      .rvalid(rvalid & {S{yw_ld}}), .rready(w_rready), .rdata, .rlast(rlast & {S{yw_ld}}),
      .y_valid(y_valid && y16_on), .y_ready(yw_ready), .y_tau, .y_row, .y_data,
      .o_valid(yw_valid), .o_ready(sb_ready || ctl_err), .o_addr(yw_addr), .o_data(yw_data), .busy(yw_busy));
  end else begin : g_noywr
    assign yw_ld = 1'b0; assign w_arvalid = '0; assign w_araddr = '0; assign w_arlen = '0; assign w_rready = '0;
    assign yw_ready = 1'b1; assign yw_valid = 1'b0; assign yw_addr = '0; assign yw_data = '0; assign yw_busy = 1'b0;
  end endgenerate
  // HP port mux (Run 46: the SS loader while yw_ld; then the engine until eng_fin, then the refine unit)
  always_comb for (int k = 0; k < S; k++) begin
    arvalid[k]           = yw_ld ? w_arvalid[k] : rf_sel ? r_arvalid[k] : e_arvalid[k];
    araddr[AW*k +: AW]   = yw_ld ? w_araddr[AW*k +: AW] : rf_sel ? {{(AW-32){1'b0}}, r_araddr[32*k +: 32]} : e_araddr[AW*k +: AW];
    arlen[8*k +: 8]      = yw_ld ? w_arlen[8*k +: 8] : rf_sel ? {4'd0, r_arlen[4*k +: 4]} : e_arlen[8*k +: 8];
    rready[k]            = yw_ld ? w_rready[k] : rf_sel ? r_rready[k] : e_rready[k];
  end
  assign e_arready = arready & {S{!rf_sel && !yw_ld}};
  assign e_rvalid  = rvalid  & {S{!rf_sel && !yw_ld}};
  assign e_rlast   = rlast   & {S{!rf_sel && !yw_ld}};
  // pass-2 timing (first row accepted .. refine done) and the two token words after done
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin tw <= 2'd0; zc <= '0; p2_on <= 1'b0; p2_cyc <= '0; end
    else begin
      if (start) begin zc <= '0; p2_on <= 1'b0; p2_cyc <= '0; end
      else begin
        if (rl_valid && rl_ready && !p2_on) begin p2_on <= 1'b1; p2_cyc <= 32'd1; end
        else if (p2_on && rf_busy) p2_cyc <= p2_cyc + 32'd1;
        if (z_valid && z_ready) zc <= zc + 11'd1;
      end
      if (rf_done && rf_on) tw <= 2'd1;
      else if (tw != 2'd0 && !tk_w && !z_valid && (sb_ready || ctl_err)) tw <= (tw == 2'd1) ? 2'd2 : 2'd0;
    end
  assign hd_busy = tk_busy || (y16_on && yw_busy) || (rf_on && (rf_busy || rf_done || tw != 2'd0) && FAULT_CTL != 13);   // done: busy drops with the done pulse
  // sk port: tracker word > refine word > token words
  always_comb begin
    if (y16_on) begin sk_addr = yw_addr; sk_wdata = yw_data; end          // Run 46: fp16 Y words (no tracker / refine words then)
    else if (tk_w) begin sk_addr = (FAULT_CTL == 8) ? o_addr + 16'd1 : o_addr; sk_wdata = o_data; end
    else if (z_valid) begin sk_addr = y_dst + ((FAULT_CTL == 9) ? 16'd0 : kk) + kk - 16'd1 - {5'd0, zc}; sk_wdata = z_word; end
    else if (tw == 2'd1) begin sk_addr = y_dst + {kk[14:0], 1'b0}; sk_wdata = {14'd0, rf_row, rf_sc}; end
    else begin sk_addr = y_dst + {kk[14:0], 1'b0} + 16'd1; sk_wdata = {p2_cyc, rf_z}; end
  end
  assign sk_we = !ctl_err && (y16_on ? yw_valid : (tk_w || z_valid || tw != 2'd0));
  always_comb case (stat_sel)
    4'd12: stat_data = {32'd0, tk_cand};
    4'd13: stat_data = {32'd0, tk_ins};
    4'd14: stat_data = {32'd0, tk_stall};
    4'd15: stat_data = {32'd0, tk_cyc};
    default: stat_data = ctl_stat;
  endcase

  // ---------------- y to the scratchpad
  assign sb_we    = y_valid && !tk_on && !y16_on && !ctl_err;      // Run 23: results of an errored job are discarded (queue still drains)
  assign err      = ctl_err || eng_err;   // (a pass-2 RRESP error reaches bs_ctrl through rerr_ev on the shared ports)
  // Run 41: row r of tile tau at y_dst + tau*h + r (h = 1024 >> hs); FAULT_CTL 15 = tile stride stays 1 024
  wire [15:0] ytoff = (FAULT_CTL == 15) ? {y_tau[5:0], 10'd0} : 16'({y_tau, 10'd0} >> hs);
  assign sb_addr  = (FAULT_CTL == 2) ? y_dst + {6'd0, y_row} : y_dst + ytoff + {6'd0, y_row};
  assign sb_wdata = y_data;
endmodule
