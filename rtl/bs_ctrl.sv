// bs_ctrl.sv -- BitSieve A3.1 control FSM, descriptor fetch and monitor counters (A3 §6.7, §7.1, §7.3), RTL block 7
// (Run 22, 2026-12-14).
//
//   bs.cfg rs1 -> cmd_cfg / cmd_addr (scratchpad word address of the 32-B descriptor)
//   bs.run     -> cmd_run: IDLE -> DESC (8 words, one per cycle, 1-cycle scratchpad) -> START (one-cycle start pulse to
//                 the front-end, planner and engine) -> RUN (front-end + planner + replay + lanes + reduce run by
//                 themselves, overlapped) -> FLUSH (per-matrix counters folded into the 64-b totals) -> next descriptor
//                 (w6 != 0, chained without CPU help) or DONE (irq pulse if w0.irq_en of the last descriptor).
//   bs.wait    -> busy (the PCPI wrapper holds pcpi_wait while busy)
//   bs.stat    -> stat_sel / stat_data (64-b monitor counters, A3 §7.3)
// The A3 §6.7 sub-states HIST / SCAN / TIER+PLAN / REPLAY / REDUCE are not separate states here: each block has its own
// FSM and starts on the same pulse, and the overlap (A3 §6.1 item 5) comes from the valid/ready streams between them.
// RUN ends when the engine reports done (all reads returned, every tile reduced, lanes idle) and the front-end and the
// planner are idle.
// Monitor counters (64 b, totals over all descriptors since the last cfg):
//   0 CYC_BUSY       cycles not IDLE
//   1 CYC_FRONT      cycles from start to the first Plan RAM write (exposed front-end), normal modes
//   2 BEATS_TOTAL    R beats accepted on the HP ports
//   3 BEATS_PLANNED  beats the plans ask for: per tile, sum over entries of (SC: 64, N0/N1: ncols*32); STREAM: 16 per read
//   4 BEATS_PROMO    0 (promotion off in RTL v1)
//   5 AXI_TXN        AR handshakes
//   6 STALL_DRAM     slice-cycles in RUN with a unit in hand (or reads outstanding) but no R beat
//   7 STALL_SCALE    slice-cycles a lane block held a group-end beat because its drain was busy
//   8 SLICE_IDLE     slice-cycles in RUN with no unit in hand and nothing outstanding (load balance + tails)
//   11 JOBS          descriptors completed
// (9 TRACE_CRC / 10 HEAD_CRC belong to the VU and read 0 here.)
// Run 23 (Astra port 6): error checks. err is sticky until the next bs.cfg.
//   - descriptor check in START (no start pulse, no read, chain stopped, DONE with irq if w0.irq_en): normal modes
//     reject d_in = 0, d_in > 4096, d_in not a multiple of 128, n_tiles = 0 or > 4096, N_hi > N_any, N_any > d_in,
//     M0 with N_hi != 0 (golden convention: budgets() / descriptor() give N_hi = 0 for M0), N0 / SC base (and N1 base
//     in M1) not 16-B aligned; STREAM rejects n_reads = 0 and a start that is not 256-B aligned. Not counted in JOBS.
//   - bus error: any accepted R beat with RRESP != OKAY sets err; the job still drains every response (no hang), its
//     y writes are discarded by bs_core from then on, it counts in JOBS, and the chain stops after it.
//   - DONE raises irq if w0.irq_en of the last descriptor is set or err is set.
// Run 29: LM-head descriptors (A3 §6.6, §7.1). w0.topk_en[25] routes the reduce stream through the Gumbel noise unit
//   (block 10) into the top-K tracker (block 9) instead of the scratchpad; w0.log2K[29:26]; w0.gumbel_en[30] adds the
//   noise (else the unit passes y unchanged); w6[31:16] = n_pad, the padding rows of the last tile
//   (n_rows = 1024 n_tiles - n_pad, rows >= n_rows are ignored); the chain pointer is w6[15:0] only.
//   Extra checks (rejected like the Run-23 ones): blk_en[31] (block refine is not in RTL v1); topk_en with STREAM,
//   log2K = 0 or > LK, n_pad > 1023, n_tiles > 256 (row ids are 18 b), K > n_rows, topk_en without the tracker built
//   (TOPK = 0); gumbel_en without topk_en or before any GSEED write. A Gumbel descriptor waits in START until the
//   round keys are ready (rk_ok, <= 21 cycles after a GSEED write). RUN also waits for the tracker (tk_busy).
// Run 32: LM-head pass 2 in bs_core. w0.refine_en[6] (topk_en descriptors only) also runs bs_refine (block 11) on the
//   tracker's output rows; bs_core reports the tracker and the refine unit together on tk_busy. Extra checks: refine_en
//   without topk_en, without the refine unit built (REFINE = 0), with d_in != 1024 (the row copy has 1 024 columns), or
//   with the pass-2 CSRs misaligned (rf_cfg_ok low: RQ_BASE not 1 KB, RSC_BASE not 16-B aligned); K <= 1 024 holds.
// Run 41 (2026-12-26): tile height h = 1024 >> hs, hs = w6[27:26] of a normal descriptor (A4 §7.1 / NM2 row slices); 0 for
//   STREAM and head descriptors (a head with w6[31:26] != 0 is rejected as before). y needs n_tiles * h words.
// Run 33 (review finding 6): scratchpad bounds. A normal descriptor writes y at y_dst .. y_dst + 1024 n_tiles - 1
//   (64-b words), a topk_en one K result words (2K + 2 with refine_en); x is read at x_src .. x_src + d_in/4 - 1
//   (32-b words). The descriptor is rejected if the y / result region ends beyond SPY or the x region beyond SPX
//   (STREAM writes nothing to the scratchpad and is not checked). Before Run 33 such a descriptor ran and its
//   addresses wrapped (16-b sum in bs_core, 13-b bank address in bs_soc), overwriting x, descriptors or results.
// Run 46 (2026-12-29): fp16 Y writer (block 13, rtl/bs_ywr.sv; A4 §7 item 2). w0.y16_en[7] on a normal descriptor makes
//   the unit apply the final scale and write fp16 rows (one 64-b word per 4 rows, n_tiles * h / 4 words at y_dst). DESC then
//   reads a 9th word, s_x (fp32), from the scratchpad word after x (x_src + d_in / 4). Extra checks: y16_en with topk_en or
//   STREAM, without the writer built (YWR = 0), or with more than SSMAX rows (n_tiles * h); the x region is d_in / 4 + 1
//   words and the y region n_tiles * h / 4 words.
`timescale 1ns/1ps
module bs_ctrl #(
  parameter int S     = 4,
  parameter int TOPK  = 1,         // Run 29: tracker + noise unit built in bs_core
  parameter int LK    = 9,         // Run 29: K <= 2^LK
  parameter int REFINE = 1,        // Run 32: refine unit (LM-head pass 2) built in bs_core
  parameter int SPY   = 65536,     // Run 33: scratchpad size in 64-b words (y / result words); bs_soc: 8 192
  parameter int SPX   = 65536,     // Run 33: scratchpad size in 32-b words (x words); bs_soc: 16 384
  parameter int YWR   = 1,         // Run 46: fp16 Y writer built in bs_core
  parameter int SSMAX = 8192,      // Run 46: rows per y16 descriptor
  parameter int FAULT = 0          // verification only: 3 = descriptor chain (w6) ignored; Run 29: 6 = RUN ends without
                                   // waiting for the tracker, 7 = START does not wait for rk_ok, 5 = n_pad ignored;
                                   // Run 33: 14 = scratchpad bounds check off
) (
  input  logic              clk,
  input  logic              rst_n,
  // command interface (from the PCPI decoder)
  input  logic              cmd_cfg,
  input  logic [15:0]       cmd_addr,
  input  logic              cmd_run,
  output logic              busy,
  output logic              irq,
  output logic              job_done,        // pulse per completed descriptor
  // scratchpad read port for the descriptor (data 1 cycle after d_re)
  output logic              d_re,
  output logic [15:0]       d_addr,
  input  logic [31:0]       d_rdata,
  // descriptor fields (valid from START until the next DESC)
  output logic              start,
  output logic [1:0]        mode,
  output logic              promo_en,
  output logic [2:0]        theta,
  output logic [15:0]       d_in,
  output logic [15:0]       n_tiles,
  output logic [1:0]        hs,              // Run 41: tile height h = 1024 >> hs (w6[27:26], normal descriptors only)
  output logic [31:0]       n0_base, n1_base, sc_base,
  output logic [31:0]       st_start, st_nreads,
  output logic [15:0]       x_src, y_dst,
  output logic [12:0]       n_hi, n_any,
  output logic              topk_en,         // Run 29
  output logic [3:0]        log2k,
  output logic              gumbel_en,
  output logic [17:0]       n_rows,
  output logic              refine_en,       // Run 32
  output logic              y16_en,          // Run 46: fp16 Y writer on (normal descriptors)
  output logic [31:0]       sx,              // Run 46: s_x (fp32) from x_src + d_in / 4
  input  logic              rf_cfg_ok,       // Run 32: pass-2 CSRs aligned
  input  logic              tk_busy,         // tracker (incl. its sorted output) not finished
  input  logic              g_seeded,        // a GSEED write happened since reset
  input  logic              g_rk_ok,         // round keys ready
  // status from the blocks
  input  logic              eng_done,
  input  logic              fe_busy,
  input  logic              pl_busy,
  // counter events
  input  logic [S-1:0]      ev_rbeat,        // rvalid & rready per HP port
  input  logic [S-1:0]      ev_ar,           // arvalid & arready per HP port
  input  logic [S-1:0]      ev_rvalid,
  input  logic [S-1:0]      ev_idle,         // slice idle (bs_agu.idle)
  input  logic              ev_pw,           // Plan RAM write
  input  logic [31:0]       ev_pword,
  input  logic              ev_tile,         // the reduce finished a tile
  input  logic [31:0]       ev_stall,        // sum of the lane blocks' per-matrix stall counters (read in FLUSH)
  input  logic              ev_rerr,         // Run 23: an accepted R beat had RRESP != OKAY
  input  logic [3:0]        stat_sel,
  output logic [63:0]       stat_data,
  output logic              err              // Run 23: sticky (bus error or rejected descriptor) until bs.cfg
);
  typedef enum logic [2:0] {C_IDLE, C_DESC, C_START, C_WAIT1, C_RUN, C_FLUSH, C_DONE} st_t;
  st_t st;
  logic [15:0] base;
  logic [3:0]  di;                       // descriptor word counter (issue i, capture i-1)
  logic [31:0] w [0:7];
  logic [63:0] cnt [0:11];
  logic        fr_on;                    // front-end exposed (start .. first plan write)
  logic [31:0] pb;                       // planned beats per tile of the current matrix

  assign busy     = (st != C_IDLE);
  assign d_re     = (st == C_DESC) && ((di < 4'd8) || (di == 4'd8 && w[0][7]));   // Run 46: 9th read = s_x
  assign d_addr   = (di == 4'd8) ? w[5][15:0] + {2'd0, w[1][15:2]} : base + {12'd0, di};
  assign mode     = w[0][1:0];
  assign promo_en = w[0][2];
  assign theta    = w[0][5:3];
  assign d_in     = w[1][15:0];
  assign n_tiles  = w[1][31:16];
  assign hs       = (topk_en || mode == 2'd2) ? 2'd0 : w[6][27:26];   // Run 41 (head descriptors: w6[31:26] must be 0)
  assign n0_base  = w[2];
  assign n1_base  = w[3];
  assign sc_base  = w[4];
  assign st_nreads = w[1];
  assign st_start = w[2];
  assign x_src    = w[5][15:0];
  assign y_dst    = w[5][31:16];
  assign n_hi     = w[7][12:0];
  assign n_any    = w[7][28:16];
  assign topk_en  = w[0][25];
  assign log2k    = w[0][29:26];
  assign gumbel_en = w[0][30];
  assign refine_en = w[0][6];
  assign y16_en   = w[0][7];
  logic [25:0] nrows26;
  assign nrows26  = {n_tiles[15:0], 10'd0} - ((FAULT == 5) ? 26'd0 : {16'd0, w[6][25:16]});
  assign n_rows   = nrows26[17:0];
  assign stat_data = (stat_sel <= 4'd11) ? cnt[stat_sel] : 64'd0;

  // Run 33: ends of the scratchpad regions a descriptor uses (y / result words in 64-b words, x in 32-b words)
  localparam logic [26:0] SPY27 = 27'(SPY), SPX27 = 27'(SPX);
  logic [26:0] y_end, x_end;
  always_comb begin
    if (topk_en) y_end = {11'd0, y_dst} + (refine_en ? ((27'd2 << log2k) + 27'd2) : (27'd1 << log2k));
    else if (y16_en) y_end = {11'd0, y_dst} + (({1'b0, n_tiles, 10'd0} >> 2) >> hs);   // Run 46: h / 4 words per tile
    else         y_end = {11'd0, y_dst} + ({1'b0, n_tiles, 10'd0} >> hs);   // Run 41: n_tiles * h rows
    x_end = {11'd0, x_src} + {13'd0, d_in[15:2]} + {26'd0, y16_en};      // Run 46: + the s_x word
  end
  // Run 23: descriptor check (fields are stable in START)
  logic desc_bad;
  always_comb begin
    if (mode == 2'd2) desc_bad = (st_nreads == 32'd0) || (st_start[7:0] != 8'd0);
    else desc_bad = (d_in == 16'd0) || (d_in > 16'd4096) || (d_in[6:0] != 7'd0) || (n_tiles == 16'd0) ||
                    (n_tiles > 16'd4096) || (n_hi > n_any) || ({3'd0, n_any} > d_in) || (mode == 2'd0 && n_hi != 13'd0) ||
                    (n0_base[3:0] != 4'd0) || (sc_base[3:0] != 4'd0) || (mode == 2'd1 && n1_base[3:0] != 4'd0);
    // Run 29: LM-head (top-K / Gumbel) fields
    if (w[0][31]) desc_bad = 1'b1;
    if (topk_en && (TOPK == 0 || mode == 2'd2 || log2k == 4'd0 || {28'd0, log2k} > LK || w[6][31:26] != 6'd0 ||
                    n_tiles > 16'd256 || (26'd1 << log2k) > nrows26)) desc_bad = 1'b1;
    if (gumbel_en && (!topk_en || !g_seeded)) desc_bad = 1'b1;
    // Run 32: LM-head pass 2
    if (refine_en && (!topk_en || REFINE == 0 || d_in != 16'd1024 || !rf_cfg_ok)) desc_bad = 1'b1;
    // Run 46: fp16 Y writer
    if (y16_en && (YWR == 0 || topk_en || mode == 2'd2 || (({10'd0, n_tiles, 10'd0} >> hs) > 36'(SSMAX)))) desc_bad = 1'b1;
    // Run 33: scratchpad bounds (y / result words and x words must not wrap)
    if (mode != 2'd2 && FAULT != 14 && ((y_end > SPY27) || (x_end > SPX27))) desc_bad = 1'b1;
  end

  function automatic logic [2:0] pc(input logic [S-1:0] v);
    pc = '0; for (int k = 0; k < S; k++) pc = pc + {2'd0, v[k]};
  endfunction

  // event counts registered first (Run 22 timing fix: popcount + 64-b add in one cycle was 20 LUT levels in Yosys)
  logic [2:0] q_rb, q_ar, q_sd, q_si; logic q_run, q_tile; logic [31:0] q_pb;
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin q_rb <= '0; q_ar <= '0; q_sd <= '0; q_si <= '0; q_run <= 1'b0; q_tile <= 1'b0; q_pb <= '0; end
    else begin
      q_rb <= pc(ev_rbeat); q_ar <= pc(ev_ar); q_sd <= pc(~ev_idle & ~ev_rvalid); q_si <= pc(ev_idle);
      q_run <= (st == C_RUN || st == C_WAIT1); q_tile <= ev_tile; q_pb <= pb;
    end
  end

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      st <= C_IDLE; base <= '0; di <= '0; start <= 1'b0; irq <= 1'b0; job_done <= 1'b0; fr_on <= 1'b0; pb <= '0; err <= 1'b0;
      for (int k = 0; k < 8; k++) w[k] <= '0;
      for (int k = 0; k < 12; k++) cnt[k] <= '0;
      sx <= '0;
    end else begin
      start <= 1'b0; irq <= 1'b0; job_done <= 1'b0;
      if (ev_rerr && st != C_IDLE) err <= 1'b1;          // Run 23: bus error (sticky)
      // ---- counters
      if (st != C_IDLE) cnt[0] <= cnt[0] + 64'd1;
      if (fr_on) cnt[1] <= cnt[1] + 64'd1;
      cnt[2] <= cnt[2] + {61'd0, q_rb};
      cnt[5] <= cnt[5] + {61'd0, q_ar};
      if (q_run) begin
        cnt[6] <= cnt[6] + {61'd0, q_sd};
        cnt[8] <= cnt[8] + {61'd0, q_si};
      end
      if (ev_pw) begin
        fr_on <= 1'b0;
        pb <= pb + (((ev_pword[31:30] == 2'd0) ? 32'd64 : {19'd0, ev_pword[17:10], 5'd0}) >> hs);   // Run 41: beats scale with h
      end
      if (q_tile) cnt[3] <= cnt[3] + {32'd0, q_pb};
      // ---- FSM
      case (st)
        C_IDLE: begin
          if (cmd_cfg) begin base <= cmd_addr; err <= 1'b0; for (int k = 0; k < 12; k++) cnt[k] <= '0; end
          if (cmd_run) begin di <= '0; st <= C_DESC; end
        end
        C_DESC: begin
          if (di != 4'd0 && di <= 4'd8) w[di[2:0] - 3'd1] <= d_rdata;
          if (di == 4'd9) sx <= d_rdata;                                   // Run 46: s_x
          if ((di == 4'd8 && !w[0][7]) || di == 4'd9) st <= C_START; else di <= di + 4'd1;
        end
        C_START: if (desc_bad) begin err <= 1'b1; st <= C_DONE; end   // Run 23: rejected, nothing started
        else if (gumbel_en && !g_rk_ok && FAULT != 7) st <= C_START;     // Run 29: wait for the round keys
        else begin
          start <= 1'b1; pb <= '0;
          fr_on <= (w[0][1:0] != 2'd2);
          if (w[0][1:0] == 2'd2) cnt[3] <= cnt[3] + {28'd0, w[1], 4'd0};
          st <= C_WAIT1;
        end
        C_WAIT1: st <= C_RUN;                   // the blocks leave their done states in the cycle after start
        C_RUN: if (eng_done && !fe_busy && !pl_busy && (!tk_busy || FAULT == 6)) st <= C_FLUSH;   // Run 29: + tracker
        C_FLUSH: begin
          cnt[7] <= cnt[7] + {32'd0, ev_stall};
          cnt[11] <= cnt[11] + 64'd1; job_done <= 1'b1; fr_on <= 1'b0;   // Run 23: empty plan has no first write
          if (w[6][15:0] != 16'd0 && FAULT != 3 && !err && !ev_rerr) begin base <= w[6][15:0]; di <= '0; st <= C_DESC; end   // Run 23: no chaining after an error
          else st <= C_DONE;
        end
        C_DONE: begin irq <= w[0][24] || err; st <= C_IDLE; end   // Run 23: an error always raises irq
        default: st <= C_IDLE;
      endcase
    end
  end
endmodule
