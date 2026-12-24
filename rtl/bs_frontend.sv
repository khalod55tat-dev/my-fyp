// bs_frontend.sv -- BitSieve A3.1 front-end: budget-exact tiering (A3 §6.1), first RTL block (Run 19, 2026-12-12).
//
//   pass 1 : read x from the scratchpad, CPC = 4 columns per cycle; |x| = (x ^ {8{s}}) + s; 15-bin log histogram,
//            column j -> partial histogram j mod 4 (as the golden model `histogram()`).
//   sum    : the four partial histograms are added (1 cycle).
//   scan   : top-down from bin 14, one bin per cycle (15 cycles + 1 for r = N - cum), two scans in parallel (N_hi and N_any):
//            bins >= b_full are taken whole, r = N - cum columns of bin b_full - 1 are admitted (b_full = 15: none).
//   pass 2 : re-read x, CPC columns per cycle, two admit down-counters in column order -> tier code per column
//            (2 = hi (N0 + N1), 1 = lo (N0 only), 0 = skip). M0: hi -> 1. M3 (dense): every column 1, scan = 0.
//   Output : tier stream with valid/ready (a 4-entry FIFO; reads are issued only when a FIFO slot is free).
//   Pipeline: scratchpad read (1 cycle) -> log-bin register (1 cycle) -> histogram increment / tier logic.
//
// Bit-exact target: model/golden/bitsieve_a3.py  abs8 / lod_bin / histogram / budget_scan / tier_map / front_end.
// Plain SystemVerilog-2012, no vendor primitives. Histogram counters are flops (15 x 4 x 13 b); a BRAM is not needed.
// FAULT (verification only, default 0): 1 = scan uses '<' instead of '<=', 2 = hi admit counter never decrements,
//                                       3 = bin edge 96 mapped to bin 12.
`timescale 1ns/1ps
module bs_frontend #(
  parameter int CPC   = 4,                      // columns per cycle (A3 §6.1)
  parameter int DMAX  = 4096,                   // largest d_in
  parameter int AW    = $clog2(DMAX / CPC),     // scratchpad word address width
  parameter int CW    = $clog2(DMAX) + 1,       // column-count width (13 b for 4096)
  parameter int FAULT = 0
) (
  input  logic                 clk,
  input  logic                 rst_n,
  input  logic                 start,           // one-cycle pulse; parameters sampled here
  input  logic [1:0]           mode,            // 0 M0 {4,skip}, 1 M1 nested, 3 M3 dense (2 = M2 not in RTL v1)
  input  logic [CW-1:0]        d_in,            // multiple of 128
  input  logic [CW-1:0]        n_hi,            // exact budgets from descriptor w7
  input  logic [CW-1:0]        n_any,
  // scratchpad read port (one word = CPC int8 columns, column CPC*a + k in byte k); data 1 cycle after x_re
  output logic                 x_re,
  output logic [AW-1:0]        x_addr,
  input  logic [8*CPC-1:0]     x_rdata,
  // tier stream to the planner
  output logic                 t_valid,
  input  logic                 t_ready,
  output logic [2*CPC-1:0]     t_data,          // column k of the word in bits [2k+1:2k]
  output logic                 t_last,
  output logic [8*CPC-1:0]     t_x,             // Run 22: the word's x bytes (for the lanes' x / tier RAMs)
  // scan result and histogram (monitor / test)
  output logic                 scan_valid,      // high from the end of the scan until the next start
  output logic [3:0]           bh, ba,          // b_full_hi, b_full_any
  output logic [CW-1:0]        rh, ra,          // r_hi, r_any
  output logic [15*CW-1:0]     hist_o,          // bin b in [CW*b +: CW]
  output logic [60*CW-1:0]     part_o,          // partial k, bin b in [CW*(15k+b) +: CW]
  output logic                 busy,
  output logic                 done             // one-cycle pulse when the last tier word has been accepted
);
  localparam int NB = 15;
  typedef enum logic [2:0] {S_IDLE, S_P1, S_SUM, S_SCAN, S_REM, S_P2, S_DONE} st_t;
  st_t st;

  // ---------------- log-bin encoder (A3 §6.1 step 2) ----------------
  function automatic logic [3:0] lod_bin(input logic [7:0] x);
    logic [8:0] v; logic s;
    s = x[7]; v = {1'b0, x ^ {8{s}}} + {8'd0, s};            // 0..128
    casez (v[7:0])
      8'b1???????: lod_bin = 4'd14;                           // v = 128 (v[6] = 0)
      8'b01??????: lod_bin = 4'd12 + {3'd0, v[5]};
      8'b001?????: lod_bin = 4'd10 + {3'd0, v[4]};
      8'b0001????: lod_bin = 4'd8  + {3'd0, v[3]};
      8'b00001???: lod_bin = 4'd6  + {3'd0, v[2]};
      8'b000001??: lod_bin = 4'd4  + {3'd0, v[1]};
      8'b0000001?: lod_bin = 4'd2  + {3'd0, v[0]};
      8'b00000001: lod_bin = 4'd1;
      default:     lod_bin = 4'd0;
    endcase
    if (FAULT == 3 && v == 9'd96) lod_bin = 4'd12;
  endfunction

  // ---------------- registers ----------------
  logic [1:0]    md;
  logic [CW-1:0] nh, na;
  logic [AW-1:0] nw;                 // number of words - 1
  logic [AW-1:0] ra_ptr;             // next word to read
  logic          rd_all;             // all words of this pass issued
  logic          rv;                 // read data valid this cycle
  logic          rv_last;            // ... and it is the last word of the pass
  logic [4*CPC-1:0] bq;              // Run 19 timing fix: registered bins of the returned word (pipeline stage)
  logic          bv, bl;             // bq valid / last word
  logic [CW-1:0] part [4][NB];
  logic [CW-1:0] H [NB];
  logic [3:0]    sb;                 // scan bin
  logic [CW-1:0] cum_h, cum_a;
  logic          stop_h, stop_a;
  logic [CW-1:0] ah, aa;             // admit down-counters

  // output FIFO (depth 4) for pass 2
  logic [2*CPC:0] fifo [4];
  logic [8*CPC-1:0] fifox [4];       // Run 22: x bytes of each tier word
  logic [8*CPC-1:0] xq;              // Run 22: x word next to bq
  logic [1:0]     wp, rp;
  logic [2:0]     cnt;
  logic [1:0]     inflight;          // pass-2 words issued but not yet pushed (read + bin stage)
  wire            pop  = t_valid && t_ready;
  wire            room = (cnt + {1'b0, inflight}) < 3'd4;

  assign busy    = (st != S_IDLE);
  assign t_valid = (cnt != 0);
  assign t_data  = fifo[rp][2*CPC-1:0];
  assign t_last  = fifo[rp][2*CPC];
  assign t_x     = fifox[rp];

  genvar gb, gk;
  generate for (gb = 0; gb < NB; gb++) begin : g_h
    assign hist_o[CW*gb +: CW] = H[gb];
    for (gk = 0; gk < 4; gk++) begin : g_p
      assign part_o[CW*(15*gk+gb) +: CW] = part[gk][gb];
    end
  end endgenerate

  // read issue: pass 1 every cycle; pass 2 only when a FIFO slot is free
  wire issue = !rd_all && ((st == S_P1) || (st == S_P2 && room));
  assign x_re   = issue;
  assign x_addr = ra_ptr;

  // ---------------- pass 2 tier computation (combinational on the returned word) ----------------
  logic [2*CPC-1:0] tw;
  logic [CW-1:0]    ah_n, aa_n;
  always @* begin                                         // (always @* : Icarus 12 cannot do constant part-selects in always_comb)
    // Run 19 timing fix: the admit decision of column k compares the number of boundary-bin columns before it in the
    // same word (a 0..3 prefix count) with the counter, instead of a serial decrement chain (15 -> 7 LUT levels).
    logic [3:0] bn; logic hi, an, ch, ca; logic [1:0] tr; logic [2:0] ph, pa;
    ph = 0; pa = 0; tw = '0;
    for (int k = 0; k < CPC; k++) begin
      bn = bq[4*k +: 4];
      ch = (bn == bh - 4'd1);                                 // boundary bin (never true when bh = 0)
      ca = (bn == ba - 4'd1);
      hi = (bn >= bh) || (ch && (CW'(ph) < ah));
      an = (bn >= ba) || (ca && (CW'(pa) < aa));
      if (ch && FAULT != 2) ph = ph + 1'b1;
      if (ca) pa = pa + 1'b1;
      tr = hi ? 2'd2 : (an ? 2'd1 : 2'd0);
      if (md == 2'd0 && tr != 0) tr = 2'd1;                   // M0: selected columns are base only
      if (md == 2'd3)            tr = 2'd1;                   // M3: dense
      tw[2*k +: 2] = tr;
    end
    ah_n = (CW'(ph) < ah) ? ah - CW'(ph) : '0;
    aa_n = (CW'(pa) < aa) ? aa - CW'(pa) : '0;
  end

  // FIFO memory: own block without the asynchronous reset (24 Dec 2026), so it maps to LUTRAM
  always_ff @(posedge clk) if (st == S_P2 && bv) begin fifo[wp] <= {bl, tw}; fifox[wp] <= xq; end

  // ---------------- main sequencer ----------------
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      st <= S_IDLE; md <= 0; nh <= 0; na <= 0; nw <= 0; ra_ptr <= 0; rd_all <= 1'b1; rv <= 0; rv_last <= 0;
      bq <= 0; xq <= 0; bv <= 0; bl <= 0;
      sb <= 0; cum_h <= 0; cum_a <= 0; stop_h <= 0; stop_a <= 0; ah <= 0; aa <= 0;
      bh <= 0; ba <= 0; rh <= 0; ra <= 0; scan_valid <= 0; done <= 0;
      wp <= 0; rp <= 0; cnt <= 0; inflight <= 0;
      for (int k = 0; k < 4; k++) for (int b = 0; b < NB; b++) part[k][b] <= 0;
      for (int b = 0; b < NB; b++) H[b] <= 0;
    end else begin
      done <= 1'b0;
      // read pipeline (1-cycle scratchpad)
      rv       <= issue;
      rv_last  <= issue && (ra_ptr == nw);
      bv       <= rv;
      bl       <= rv_last;
      if (rv) for (int k = 0; k < CPC; k++) bq[4*k +: 4] <= lod_bin(x_rdata[8*k +: 8]);
      if (rv) xq <= x_rdata;
      inflight <= inflight + ((issue && st == S_P2) ? 2'd1 : 2'd0) - ((bv && st == S_P2) ? 2'd1 : 2'd0);
      if (issue) begin
        ra_ptr <= ra_ptr + 1'b1;
        if (ra_ptr == nw) rd_all <= 1'b1;
      end
      // FIFO bookkeeping (push happens below in S_P2)
      if (pop) rp <= rp + 1'b1;

      case (st)
        S_IDLE: if (start) begin
          md <= mode; nh <= n_hi; na <= n_any; nw <= AW'((32'(d_in) >> $clog2(CPC)) - 1);
          ra_ptr <= 0; rd_all <= 1'b0; scan_valid <= 1'b0;
          for (int k = 0; k < 4; k++) for (int b = 0; b < NB; b++) part[k][b] <= 0;
          st <= S_P1;
        end
        S_P1: begin
          if (bv) for (int k = 0; k < CPC; k++) begin
            logic [3:0] bn; bn = bq[4*k +: 4];
            part[k % 4][bn] <= part[k % 4][bn] + 1'b1;          // CPC = 4: one column per partial per cycle
          end
          if (bv && bl) st <= S_SUM;
        end
        S_SUM: begin
          for (int b = 0; b < NB; b++) H[b] <= part[0][b] + part[1][b] + part[2][b] + part[3][b];
          sb <= 4'd14; cum_h <= 0; cum_a <= 0; stop_h <= 0; stop_a <= 0; bh <= 4'd15; ba <= 4'd15;
          st <= S_SCAN;
        end
        S_SCAN: begin
          logic [CW:0] th, ta; logic okh, oka;
          th = {1'b0, cum_h} + {1'b0, H[sb]}; ta = {1'b0, cum_a} + {1'b0, H[sb]};
          okh = (FAULT == 1) ? (th < {1'b0, nh}) : (th <= {1'b0, nh});
          oka = (ta <= {1'b0, na});
          if (!stop_h) begin if (okh) begin cum_h <= th[CW-1:0]; bh <= sb; end else stop_h <= 1'b1; end
          if (!stop_a) begin if (oka) begin cum_a <= ta[CW-1:0]; ba <= sb; end else stop_a <= 1'b1; end
          if (sb == 0) st <= S_REM; else sb <= sb - 1'b1;
        end
        S_REM: begin                                          // Run 19 timing fix: r = N - cum in its own cycle
          rh <= nh - cum_h; ra <= na - cum_a; ah <= nh - cum_h; aa <= na - cum_a;
          if (md == 2'd3) begin bh <= 0; ba <= 0; rh <= 0; ra <= 0; end   // M3: scan reported as 0 (golden)
          st <= S_P2; ra_ptr <= 0; rd_all <= 1'b0; scan_valid <= 1'b1;
        end
        S_P2: begin
          if (bv) begin
            wp <= wp + 1'b1; ah <= ah_n; aa <= aa_n;       // the FIFO words are written in the block below
          end
          if (!bv && rd_all && cnt == 0 && inflight == 0) begin st <= S_DONE; end
        end
        S_DONE: begin done <= 1'b1; st <= S_IDLE; end
        default: st <= S_IDLE;
      endcase
      cnt <= cnt + ((st == S_P2 && bv) ? 3'd1 : 3'd0) - (pop ? 3'd1 : 3'd0);
    end
  end
endmodule
