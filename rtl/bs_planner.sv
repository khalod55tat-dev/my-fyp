// bs_planner.sv -- BitSieve A3.1 planner + coalescer (A3 §6.2), RTL block 2 (Run 19, 2026-12-12).
//
// Consumes the front-end tier stream (CPC columns per beat) and writes Plan RAM entries in group order:
//   for each scale group g of G = 128 columns:
//     1. SC entry  {region 0, start_col = g, ncols = 0}                 (suppressed when the group is empty)
//     2. N0 runs   maximal runs of non-skip columns; gaps of <= theta columns merged (theta counted in columns)
//     3. N1 runs   maximal runs of hi columns (M1 only), theta = 0
//   group_end on the group's last entry, last on the matrix's last entry. Runs never cross a group boundary.
// Plan entry (32 b): [31:30] region, [29:18] start_col, [17:10] ncols, [9:8] planes (= 3), [7] group_end, [6] last.
//
// Structure (three stages, one entry per cycle when the Plan RAM port is free):
//   collector : one 128-column group of {non-skip, hi} bits; the next group is collected while the search works.
//   search    : run-start and run-end bit vectors (s = first column of a run, e = last column) are formed when a group
//               is loaded; each cycle the lowest remaining start and end bits are found (log-depth prefix OR, no adder)
//               and cleared, so the loop register -> search -> register is short. The one-hot results are encoded
//               to column indices and passed on as an event (SC, RUN, group end, matrix end).
//   pending   : one entry is held back so that theta merging, group_end and last can be applied before it is written
//               (the last entry of a matrix is only known when the last group has been searched).
// Run 19 history: v1 chained two linear priority searches from a position register (57 LUT levels after ABC);
// v2 searched start/end in parallel above the position (25 levels); v3 (this file) clears found bits and pipelines
// the merge logic (see sim/2026-12-12_run19_rtl_frontend/synth/).
//
// Bit-exact target: model/golden/bitsieve_a3.py  plan / plan_word.
// Run 23 (Astra port 2): output 'empty' pulses with done when the matrix produced no entry at all (every column
// skipped, e.g. N_any = 0); the dispatcher then finishes without units and the reduce writes zero rows.
// Run 23 (Astra port 3): 'finishing' state. When the matrix-end event puts the last entry into the output register,
// the planner stays active (busy, no new tier beats) until that word is accepted, and only then pulses done. The
// Run-19 planner pulsed done and dropped busy while the last word could still be refused by the Plan RAM.
// FAULT (verification only): 1 = theta merge also applied to N1 runs, 2 = 'last' flag never set,
//                            3 = SC entry not suppressed for an empty group.
`timescale 1ns/1ps
module bs_planner #(
  parameter int CPC   = 4,
  parameter int G     = 128,
  parameter int FAULT = 0
) (
  input  logic                clk,
  input  logic                rst_n,
  input  logic                start,          // one-cycle pulse, together with the front-end's start
  input  logic [1:0]          mode,
  input  logic [2:0]          theta,
  // tier stream from bs_frontend
  input  logic                t_valid,
  output logic                t_ready,
  input  logic [2*CPC-1:0]    t_data,
  input  logic                t_last,
  // Plan RAM write stream
  output logic                p_valid,
  input  logic                p_ready,
  output logic [31:0]         p_word,
  output logic                busy,
  output logic                done,           // one-cycle pulse after the last entry has been accepted
  output logic                empty           // Run 23: pulse with done when no entry was written for this matrix
);
  localparam int PW  = $clog2(G) + 1;         // position width (0..128)
  localparam int BPG = G / CPC;               // beats per group

  // ---------------- collector ----------------
  logic [G-1:0]  c0, c1;                      // non-skip, hi bits of the group being collected
  logic [$clog2(BPG)-1:0] cbeat;
  logic [11:0]   cgrp;
  logic          cfull, clast, active;
  logic          finishing;                   // Run 23: last entry written to the output register, not yet accepted
  logic [1:0]    md; logic [2:0] th;
  assign t_ready = active && !cfull && !finishing;
  assign busy    = active;

  // ---------------- search stage ----------------
  typedef enum logic [2:0] {E_IDLE, E_SC, E_N0, E_N1, E_GEND, E_MEND} est_t;
  est_t          es;
  logic [G-1:0]  s0, e0, s1, e1;              // remaining run-start / run-end bits (non-skip, hi)
  logic [11:0]   egrp;
  logic          elast;

  function automatic logic [G-1:0] lowest(input logic [G-1:0] v);    // lowest set bit, one-hot (0 if none)
    logic [G-1:0] pre;
    pre = v;                                                       // log-depth prefix OR: pre[i] = |v[i:0]
    for (int sh = 1; sh < G; sh = sh * 2) pre = pre | (pre << sh);
    lowest = v & ~(pre << 1);
  endfunction
  function automatic logic [PW-2:0] enc(input logic [G-1:0] oh);     // one-hot -> index (OR trees)
    logic [G-1:0] mk;
    for (int b = 0; b < PW - 1; b++) begin
      for (int i = 0; i < G; i++) mk[i] = i[b];
      enc[b] = |(oh & mk);
    end
  endfunction
  wire [G-1:0] cs   = (es == E_N1) ? s1 : s0;
  wire [G-1:0] ce   = (es == E_N1) ? e1 : e0;
  wire [G-1:0] ohs  = lowest(cs);
  wire [G-1:0] ohe  = lowest(ce);
  wire         rfnd = |cs;

  // ---------------- event register (search -> pending) ----------------
  localparam logic [1:0] V_SC = 2'd0, V_RUN = 2'd1, V_GEND = 2'd2, V_MEND = 2'd3;
  logic          bv;                          // event valid
  logic [1:0]    bt;                          // event type
  logic [1:0]    breg;                        // run region (1 N0, 2 N1)
  logic [6:0]    bs;                          // run start within the group
  logic [6:0]    be;                          // run end (inclusive, last column) within the group
  logic [11:0]   bgrp;

  // ---------------- pending entry ----------------
  logic          pv;
  logic [1:0]    preg;
  logic [6:0]    pst;
  logic [PW-1:0] pend;
  logic [11:0]   pgrp;
  logic          pge, ghad;
  logic          anyw;                        // Run 23: an entry has been emitted for this matrix
  wire  [11:0]   p_sc = (preg == 2'd0) ? pgrp : {pgrp[4:0], pst};   // SC: group index; runs: absolute column
  wire  [7:0]    p_nc = (preg == 2'd0) ? 8'd0 : 8'(pend - {1'b0, pst});

  wire can    = !p_valid || p_ready;          // output register can take an entry this cycle
  wire bfree  = !bv || can;                   // event register is empty or is consumed this cycle

  function automatic logic [31:0] pack(input logic [1:0] reg_, input logic [11:0] sc, input logic [7:0] nc,
                                       input logic ge, input logic la);
    pack = {reg_, sc, nc, 2'd3, ge, la, 6'd0};
  endfunction

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      c0 <= 0; c1 <= 0; cbeat <= 0; cgrp <= 0; cfull <= 0; clast <= 0; active <= 0; md <= 0; th <= 0;
      es <= E_IDLE; s0 <= 0; e0 <= 0; s1 <= 0; e1 <= 0; egrp <= 0; elast <= 0;
      bv <= 0; bt <= 0; breg <= 0; bs <= 0; be <= 0; bgrp <= 0;
      pv <= 0; preg <= 0; pst <= 0; pend <= 0; pgrp <= 0; pge <= 0; ghad <= 0;
      p_valid <= 0; p_word <= 0; done <= 0; empty <= 0; anyw <= 0; finishing <= 0;
    end else begin
      done <= 1'b0; empty <= 1'b0;
      if (p_valid) anyw <= 1'b1;
      if (finishing && p_valid && p_ready) begin finishing <= 1'b0; active <= 1'b0; done <= 1'b1; end   // Run 23
      if (p_valid && p_ready) p_valid <= 1'b0;
      if (start) begin
        active <= 1'b1; md <= mode; th <= theta; cbeat <= 0; cgrp <= 0; cfull <= 0; clast <= 0;
        es <= E_IDLE; bv <= 0; pv <= 0; ghad <= 0; anyw <= 1'b0; finishing <= 1'b0;
      end
      // ---- collector ----
      if (t_valid && t_ready) begin
        logic [CPC-1:0] n0, n1;                             // shift register: after BPG beats column j sits at bit j
        for (int k = 0; k < CPC; k++) begin n0[k] = (t_data[2*k +: 2] != 2'd0); n1[k] = (t_data[2*k +: 2] == 2'd2); end
        c0 <= {n0, c0[G-1:CPC]}; c1 <= {n1, c1[G-1:CPC]};
        cbeat <= cbeat + 1'b1;
        if (cbeat == $bits(cbeat)'(BPG - 1)) begin cfull <= 1'b1; clast <= t_last; end
      end

      // ---- pending stage: consume the event register ----
      if (bv && can) begin
        bv <= 1'b0;
        case (bt)
          V_SC: begin
            if (pv) begin p_word <= pack(preg, p_sc, p_nc, pge, 1'b0); p_valid <= 1'b1; end
            pv <= 1'b1; preg <= 2'd0; pst <= 0; pend <= 0; pgrp <= bgrp; pge <= 1'b0; ghad <= 1'b1;
          end
          V_RUN: begin
            logic merge;
            merge = pv && (preg == breg) && (pgrp == bgrp) && ((breg == 2'd1) || FAULT == 1) &&
                    ({1'b0, bs} - pend <= PW'(th));
            if (merge) pend <= {1'b0, be} + 1'b1;
            else begin
              if (pv) begin p_word <= pack(preg, p_sc, p_nc, pge, 1'b0); p_valid <= 1'b1; end
              pv <= 1'b1; preg <= breg; pst <= bs; pend <= {1'b0, be} + 1'b1; pgrp <= bgrp; pge <= 1'b0;
            end
            ghad <= 1'b1;
          end
          V_GEND: begin if (ghad) pge <= 1'b1; ghad <= 1'b0; end    // the pending entry is the group's last
          V_MEND: begin
            if (pv) begin p_word <= pack(preg, p_sc, p_nc, pge, (FAULT == 2) ? 1'b0 : 1'b1); p_valid <= 1'b1; finishing <= 1'b1; end
            else begin active <= 1'b0; done <= 1'b1; empty <= !anyw && !p_valid; end   // Run 23: done only after acceptance
            pv <= 1'b0;
          end
        endcase
      end

      // ---- search stage: produce at most one event per cycle ----
      case (es)
        E_IDLE: if (cfull) begin
          s0 <= c0 & ~(c0 << 1); e0 <= c0 & ~(c0 >> 1);
          s1 <= c1 & ~(c1 << 1); e1 <= c1 & ~(c1 >> 1);
          egrp <= cgrp; elast <= clast; cfull <= 1'b0; cgrp <= cgrp + 1'b1; es <= E_SC;
        end
        E_SC: if (!(|s0) && FAULT != 3) es <= E_N0;
              else if (bfree) begin bv <= 1'b1; bt <= V_SC; bgrp <= egrp; es <= E_N0; end
        E_N0, E_N1: if (!rfnd) es <= (es == E_N0 && md == 2'd1) ? E_N1 : E_GEND;
              else if (bfree) begin
                bv <= 1'b1; bt <= V_RUN; breg <= (es == E_N1) ? 2'd2 : 2'd1; bgrp <= egrp;
                bs <= enc(ohs); be <= enc(ohe);
                if (es == E_N1) begin s1 <= s1 & ~ohs; e1 <= e1 & ~ohe; end
                else            begin s0 <= s0 & ~ohs; e0 <= e0 & ~ohe; end
              end
        E_GEND: if (bfree) begin bv <= 1'b1; bt <= V_GEND; es <= elast ? E_MEND : E_IDLE; end
        E_MEND: if (bfree) begin bv <= 1'b1; bt <= V_MEND; es <= E_IDLE; end
        default: es <= E_IDLE;
      endcase
    end
  end
endmodule
