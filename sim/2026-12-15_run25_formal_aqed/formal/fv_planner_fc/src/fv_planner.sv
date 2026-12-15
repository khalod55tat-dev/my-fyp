// fv_planner.sv -- Run 25 (2026-12-15 PM): A-QED-style formal harness for rtl/bs_planner.sv (A3 §6.2).
//
// Two copies of the planner (A and B) get the SAME symbolic tier stream (an $anyconst matrix of NG groups x G columns
// of 2-b tier codes) but independent, free valid/ready timing on both sides. Checked by bounded model checking
// (SymbiYosys + Boolector), for every tier pattern, mode M0/M1/M3, theta 0..7 and every handshake timing within the
// fairness limit STALL:
//   FC  functional consistency (A-QED): the J-th Plan RAM word of A equals the J-th word of B as soon as both exist, and
//       both write the same number of words (J symbolic) -> the plan does not depend on back-pressure or source timing.
//   RB  response bound (A-QED): done within BOUND cycles of start, busy high from start until done, done exactly once.
//   SAC single-action correctness against A3 §6.2 (copy A):
//       - every word well formed (region, planes = 3, low bits 0; SC: ncols 0; runs: ncols >= 1, inside the group);
//       - N0 runs start and end on non-skip columns and are maximal (the columns just outside are skip or the group edge);
//       - N1 runs (M1 only) cover hi columns only and are maximal;
//       - symbolic column C: non-skip -> covered by exactly one N0 word; skip -> by none (theta = 0) or at most one
//         (a theta-merged gap); covered by exactly one N1 word iff hi (M1);
//       - symbolic group Q: exactly one SC word iff Q is non-empty, and it comes before Q's runs; groups in order;
//       - exactly one group_end per non-empty group, on its last word; 'last' on the final word only;
//       - empty (Run 23) pulses with done iff no word was written, iff every column is skip.
//   HS  output handshake: p_valid / p_word stable while p_ready is low; nothing written after done.
// `PRE selects the Run-22 port list (no 'empty' output) for the failing-first check on the pre-Astra snapshot.
`timescale 1ns/1ps
module fv_planner #(
  parameter int G     = 128,
  parameter int CPC   = 4,
  parameter int NGMAX = 2,          // groups per matrix: 1 .. NGMAX (symbolic)
  parameter int STALL = 1,          // max consecutive cycles a source / sink may stall (0 = always valid / ready)
  parameter int BOUND = 400,        // response bound to prove (cycles from start to done)
  parameter int FC    = 1,          // 1 = instantiate copy B (functional-consistency miter); 0 = copy A only
  parameter int FAULT = 0
) (input logic clk);
  localparam int BPG = G / CPC;
  localparam int NB  = NGMAX * BPG;
  localparam int IW  = $clog2(NB) + 1;

  // ---------------- reset, single start at cycle 1
  reg [15:0] cyc = 0;
  always @(posedge clk) if (cyc != 16'hffff) cyc <= cyc + 1;
  wire rst_n = (cyc != 0);
  wire start = (cyc == 1);
  always @(*) if (cyc == 0) assume(!rst_n);

  // ---------------- symbolic matrix
  (* anyconst *) reg [2*G*NGMAX-1:0] data;
  (* anyconst *) reg [3:0]           ngm1;      // groups - 1
  (* anyconst *) reg [1:0]           mode;
  (* anyconst *) reg [2:0]           theta;
  (* anyconst *) reg [15:0]          J;         // symbolic output index (FC)
  (* anyconst *) reg [3:0]           qg;        // symbolic group (SC / group_end checks)
  (* anyconst *) reg [7:0]           qc;        // symbolic column inside qg (coverage check)
  integer k;
  always @(*) begin
    assume(ngm1 < NGMAX);
    assume(mode != 2'd2);
    assume(qg <= ngm1);
    assume(qc < G);
    for (k = 0; k < G * NGMAX; k = k + 1) begin
      assume(data[2*k +: 2] != 2'd3);
      if (mode != 2'd1) assume(data[2*k +: 2] != 2'd2);   // hi columns exist only in M1 (front-end rule)
    end
  end
  function automatic [1:0] code(input integer grp, input integer col);
    code = data[2*(grp*G + col) +: 2];
  endfunction
  // per-group summaries
  reg [G-1:0] nsk [0:NGMAX-1];                 // non-skip bits
  reg [G-1:0] hiv [0:NGMAX-1];                 // hi bits
  reg [NGMAX-1:0] gne;                         // group non-empty
  integer gi, ci, nne;
  always @(*) begin
    nne = 0;
    for (gi = 0; gi < NGMAX; gi = gi + 1) begin
      for (ci = 0; ci < G; ci = ci + 1) begin
        nsk[gi][ci] = (data[2*(gi*G + ci) +: 2] != 2'd0);
        hiv[gi][ci] = (data[2*(gi*G + ci) +: 2] == 2'd2);
      end
      gne[gi] = (gi <= ngm1) && (|nsk[gi]);
      if (gne[gi]) nne = nne + 1;
    end
  end

  // ---------------- two copies with independent timing
  (* anyseq *) wire tv_a, tv_b, pr_a, pr_b;
  reg [IW-1:0] ia, ib;                         // beats accepted
  reg sa, sb;                                  // source finished
  wire [IW-1:0] nbeats = (ngm1 + 1) * BPG;
  wire t_valid_a = (cyc >= 2) && !sa && tv_a;
  wire t_valid_b = (cyc >= 2) && !sb && tv_b;
  wire t_ready_a, t_ready_b, p_valid_a, p_valid_b, busy_a, busy_b, done_a, done_b, empty_a, empty_b;
  wire [31:0] p_word_a, p_word_b;
  wire [2*CPC-1:0] t_data_a = data[ia*2*CPC +: 2*CPC];
  wire [2*CPC-1:0] t_data_b = data[ib*2*CPC +: 2*CPC];
  wire t_last_a = (ia == nbeats - 1);
  wire t_last_b = (ib == nbeats - 1);

  bs_planner #(.CPC(CPC), .G(G), .FAULT(FAULT)) dut_a (
    .clk, .rst_n, .start, .mode, .theta, .t_valid(t_valid_a), .t_ready(t_ready_a), .t_data(t_data_a), .t_last(t_last_a),
    .p_valid(p_valid_a), .p_ready(pr_a), .p_word(p_word_a), .busy(busy_a), .done(done_a)
`ifndef PRE
    , .empty(empty_a)
`endif
  );
  generate if (FC) begin : g_b
  bs_planner #(.CPC(CPC), .G(G), .FAULT(FAULT)) dut_b (
    .clk, .rst_n, .start, .mode, .theta, .t_valid(t_valid_b), .t_ready(t_ready_b), .t_data(t_data_b), .t_last(t_last_b),
    .p_valid(p_valid_b), .p_ready(pr_b), .p_word(p_word_b), .busy(busy_b), .done(done_b)
`ifndef PRE
    , .empty(empty_b)
`endif
  );
`ifdef PRE
  assign empty_b = done_b && (wb == 0);
`endif
  end else begin : g_nb
    assign t_ready_b = 1'b0; assign p_valid_b = 1'b0; assign p_word_b = 32'd0; assign busy_b = 1'b0;
    assign done_b = 1'b0; assign empty_b = 1'b0;
  end endgenerate
`ifdef PRE
  assign empty_a = done_a && (wa == 0);          // not in the Run-22 planner
`endif

  // fairness: a source with data / a sink with a word pending stalls at most STALL cycles in a row
  reg [3:0] lta, ltb, lpa, lpb;
  always @(posedge clk) begin
    lta <= (t_valid_a || (cyc < 2) || sa) ? 0 : lta + 1;
    ltb <= (t_valid_b || (cyc < 2) || sb) ? 0 : ltb + 1;
    lpa <= (!p_valid_a || pr_a) ? 0 : lpa + 1;
    lpb <= (!p_valid_b || pr_b) ? 0 : lpb + 1;
  end
  always @(*) begin
    if (lta >= STALL) assume(tv_a);
    if (ltb >= STALL) assume(tv_b);
    if (lpa >= STALL) assume(pr_a);
    if (lpb >= STALL) assume(pr_b);
  end
  wire fa = p_valid_a && pr_a, fb = p_valid_b && pr_b;

  // ---------------- monitors
  reg [15:0] wa, wb; reg [31:0] ja, jb; reg hja, hjb; reg [1:0] dna, dnb;
  reg [31:0] pwa_q; reg pva_q, pra_q;
  reg lastseen; reg [3:0] lgrp; reg lgrp_v;
  reg [7:0] covn0, covn1, scq, geq; reg scq_seen; reg runq_before_sc;
  reg [7:0] gecnt; reg [7:0] lastcnt;
  always @(posedge clk) begin
    if (!rst_n || start) begin
      ia <= 0; ib <= 0; sa <= 0; sb <= 0; wa <= 0; wb <= 0; hja <= 0; hjb <= 0; dna <= 0; dnb <= 0;
      lastseen <= 0; lgrp_v <= 0; lgrp <= 0; covn0 <= 0; covn1 <= 0; scq <= 0; geq <= 0; scq_seen <= 0; runq_before_sc <= 0;
      gecnt <= 0; lastcnt <= 0; pva_q <= 0; pra_q <= 0; pwa_q <= 0;
    end else begin
      if (t_valid_a && t_ready_a) begin ia <= ia + 1; if (t_last_a) sa <= 1; end
      if (t_valid_b && t_ready_b) begin ib <= ib + 1; if (t_last_b) sb <= 1; end
      if (fa) begin wa <= wa + 1; if (wa == J) begin ja <= p_word_a; hja <= 1; end end
      if (fb) begin wb <= wb + 1; if (wb == J) begin jb <= p_word_b; hjb <= 1; end end
      if (done_a) dna <= dna + 1;
      if (done_b) dnb <= dnb + 1;
      pva_q <= p_valid_a; pra_q <= pr_a; pwa_q <= p_word_a;
      if (fa) begin
        if (p_word_a[6]) begin lastseen <= 1; lastcnt <= lastcnt + 1; end
        if (p_word_a[7]) gecnt <= gecnt + 1;
        lgrp <= wgrp; lgrp_v <= 1;
        if (wgrp == qg) begin
          if (wreg == 2'd0) begin scq <= scq + 1; scq_seen <= 1; end
          else if (!scq_seen) runq_before_sc <= 1;
          if (p_word_a[7]) geq <= geq + 1;
          if (wreg == 2'd1 && qc >= wcol && qc < wcol + wnc) covn0 <= covn0 + 1;
          if (wreg == 2'd2 && qc >= wcol && qc < wcol + wnc) covn1 <= covn1 + 1;
        end
      end
    end
  end

  // fields of the word written by copy A
  wire [1:0]  wreg = p_word_a[31:30];
  wire [11:0] wsc  = p_word_a[29:18];
  wire [7:0]  wnc  = p_word_a[17:10];
  wire [3:0]  wgrp = (wreg == 2'd0) ? wsc[3:0] : wsc[10:7];   // SC: group index; runs: {group, column}
  wire [7:0]  wcol = (wreg == 2'd0) ? 8'd0 : {1'b0, wsc[6:0]};
  wire [8:0]  wend = {1'b0, wcol} + {1'b0, wnc};               // one past the last column
  reg [G-1:0] gnsk, ghi, rmask;
  integer m;
  always @(*) begin
    gnsk = nsk[wgrp < NGMAX ? wgrp : 0]; ghi = hiv[wgrp < NGMAX ? wgrp : 0];
    for (m = 0; m < G; m = m + 1) rmask[m] = (m >= wcol) && (m < wend);
  end

  always @(posedge clk) if (rst_n && !start) begin
    // ---- HS: output handshake
    if (pva_q && !pra_q && cyc > 2) begin assert(p_valid_a); assert(p_word_a == pwa_q); end
    if (dna != 0) begin assert(!p_valid_a); assert(!busy_a); end
    if (cyc >= 2 && dna == 0 && !done_a) assert(busy_a);
    assert(dna <= 1);
    // ---- RB: response bound
    if (cyc >= BOUND) assert(dna == 1);
    // ---- SAC: word format and content
    if (p_valid_a) begin
      assert(wreg != 2'd3);
      assert(p_word_a[9:8] == 2'd3);
      assert(p_word_a[5:0] == 6'd0);
      assert(wgrp <= ngm1);
      if (lgrp_v) assert(wgrp >= lgrp);
      assert(!lastseen);                                       // nothing after the 'last' word
      if (wreg == 2'd0) assert(wnc == 0 && wsc[11:4] == 0);
      else begin
        assert(wnc >= 1);
        assert(wend <= G);
        if (wreg == 2'd2) begin
          assert(mode == 2'd1);
          assert((ghi & rmask) == rmask);                      // N1: hi columns only
          if (wcol > 0) assert(!ghi[wcol - 1]);
          if (wend < G) assert(!ghi[wend]);
        end else begin
          assert(gnsk[wcol] && gnsk[wend - 1]);                // N0: starts and ends on non-skip columns
          if (wcol > 0) assert(!gnsk[wcol - 1]);               // maximal
          if (wend < G) assert(!gnsk[wend]);
          if (theta == 0) assert((gnsk & rmask) == rmask);     // no merging -> non-skip only
        end
      end
    end
    // ---- at done: completeness, coverage, flags, FC
    if (dna == 1) begin
      assert(gecnt == nne);
      assert(lastcnt == ((nne != 0) ? 1 : 0));
      assert(scq == (gne[qg] ? 1 : 0));
      assert(geq == (gne[qg] ? 1 : 0));
      assert(!runq_before_sc);
      if (code(qg, qc) != 2'd0) assert(covn0 == 1);         // non-skip: read exactly once
      else assert(covn0 <= ((theta != 0) ? 1 : 0));            // skip: only inside a theta-merged run, once
      assert(covn1 == ((mode == 2'd1 && code(qg, qc) == 2'd2) ? 1 : 0));
    end
    if (done_a) assert(empty_a == (wa == 0 && !fa));
    if (done_a) assert((wa != 0 || fa) == (nne != 0));
    if (FC && hja && hjb) assert(ja == jb);              // online: the J-th words agree as soon as both exist
    if (FC && dna == 1 && dnb == 1) begin
      assert(wa == wb);
      assert(hja == hjb);
    end
  end
endmodule
