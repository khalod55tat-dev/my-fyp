// bsf_planner.sv -- planes per column -> burst list, one run list per bit plane (29 Dec 2026). Rebuilt from rtl/bs_planner.sv.
//
// For each 128-column group: SC entry {region 0, group}, then the maximal runs of columns that need plane P0, then P1, R0, R1.
// Entry (32 b): [31:30] region (0 SC, 1 N0, 2 N1), [29:18] start column, [17:10] columns, [9:8] plane of the region (1 / 2; SC 3),
// [7] group end, [6] last entry of the matrix. An empty group gives no entry; "empty" pulses with done if the matrix has none at all.
// One entry per cycle; loading the next plane's run list costs one cycle per plane.
// Bit-exact target: model/golden/bitsieve_sf.py plan(). FAULT: 1 = plane R1 dropped, 2 = last flag never set.
`timescale 1ns/1ps
module bsf_planner #(parameter int CPC = 4, parameter int G = 128, parameter int FAULT = 0) (
  input  logic clk, rst_n, start,
  input  logic t_valid, output logic t_ready, input logic [3*CPC-1:0] t_data, input logic t_last,
  output logic p_valid, input logic p_ready, output logic [31:0] p_word,
  output logic busy, done, empty
);
  localparam int GW = $clog2(G), BPG = G / CPC;
  // ---------------- collector: need[p][j] = column j of the group needs plane p
  logic [G-1:0] col [4], q [4]; logic [$clog2(BPG)-1:0] bt; logic cfull, clast, active, fin; logic [11:0] cg, eg; logic el;
  assign t_ready = active && !cfull && !fin; assign busy = active;
  typedef enum logic [2:0] {E_IDLE, E_SC, E_RUN, E_GEND, E_MEND} est_t;
  est_t es; logic [G-1:0] s, e; logic [2:0] pn;                                   // remaining run starts / ends of plane pn - 1
  function automatic logic [G-1:0] lowest(input logic [G-1:0] v);                 // lowest set bit, one-hot
    logic [G-1:0] p; p = v; for (int i = 1; i < G; i = i * 2) p = p | (p << i); lowest = v & ~(p << 1);
  endfunction
  function automatic logic [GW-1:0] enc(input logic [G-1:0] oh);
    logic [G-1:0] m; for (int b = 0; b < GW; b++) begin for (int i = 0; i < G; i++) m[i] = i[b]; enc[b] = |(oh & m); end
  endfunction
  wire [G-1:0] os = lowest(s), oe = lowest(e);
  // ---------------- event register -> pending entry (held until it is known whether it ends the group / the matrix)
  typedef enum logic [1:0] {V_SC, V_RUN, V_GEND, V_MEND} ev_t;
  logic bv; ev_t bk; logic [1:0] bp; logic [GW-1:0] b0, b1; logic [11:0] bg;
  logic pv, psc, pge, had, any; logic [1:0] pp; logic [GW-1:0] p0, p1; logic [11:0] pg;
  wire can = !p_valid || p_ready, bfree = !bv || can;
  wire [31:0] pend = psc ? {2'd0, pg, 8'd0, 2'd3, pge, 7'd0}
                         : {(pp[1] ? 2'd2 : 2'd1), pg[11-GW:0], p0, 8'({1'b0, p1} - {1'b0, p0} + 1'b1), (pp[0] ? 2'd2 : 2'd1), pge, 7'd0};
  always_ff @(posedge clk) begin                                                   // data registers without reset
    if (t_valid && t_ready) for (int p = 0; p < 4; p++) begin
      logic [CPC-1:0] n; for (int c = 0; c < CPC; c++) n[c] = t_data[3*c +: 3] > 3'(p);
      col[p] <= {(FAULT == 1 && p == 3) ? '0 : n, col[p][G-1:CPC]};
    end
    if (es == E_IDLE && cfull) for (int p = 0; p < 4; p++) q[p] <= col[p];
    if (es == E_SC || (es == E_RUN && s == '0)) begin s <= q[pn[1:0]] & ~(q[pn[1:0]] << 1); e <= q[pn[1:0]] & ~(q[pn[1:0]] >> 1); end
    else if (es == E_RUN && bfree) begin s <= s & ~os; e <= e & ~oe; end
    if (es == E_RUN && bfree) begin bp <= 2'(pn - 3'd1); b0 <= enc(os); b1 <= enc(oe); end
  end
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      bt <= '0; cfull <= 1'b0; clast <= 1'b0; active <= 1'b0; fin <= 1'b0; cg <= '0; eg <= '0; el <= 1'b0; es <= E_IDLE; pn <= '0;
      bv <= 1'b0; bk <= V_SC; bg <= '0; pv <= 1'b0; psc <= 1'b0; pge <= 1'b0; had <= 1'b0; any <= 1'b0; pp <= '0; p0 <= '0; p1 <= '0; pg <= '0;
      p_valid <= 1'b0; p_word <= '0; done <= 1'b0; empty <= 1'b0;
    end else begin
      done <= 1'b0; empty <= 1'b0;
      if (p_valid) any <= 1'b1;
      if (p_valid && p_ready) begin p_valid <= 1'b0; if (fin) begin fin <= 1'b0; active <= 1'b0; done <= 1'b1; end end
      if (start) begin active <= 1'b1; bt <= '0; cfull <= 1'b0; cg <= '0; es <= E_IDLE; bv <= 1'b0; pv <= 1'b0; had <= 1'b0; any <= 1'b0; fin <= 1'b0; end
      else begin
        if (t_valid && t_ready) begin bt <= bt + 1'b1; if (bt == '1) begin cfull <= 1'b1; clast <= t_last; end end
        if (bv && can) begin
          bv <= 1'b0;
          if (bk == V_SC || bk == V_RUN) begin
            if (pv) begin p_word <= pend; p_valid <= 1'b1; end
            pv <= 1'b1; psc <= (bk == V_SC); pp <= bp; p0 <= b0; p1 <= b1; pg <= bg; pge <= 1'b0; had <= 1'b1;
          end else if (bk == V_GEND) begin if (had) pge <= 1'b1; had <= 1'b0; end
          else begin
            pv <= 1'b0;
            if (pv) begin p_word <= pend | ((FAULT == 2) ? 32'd0 : 32'h40); p_valid <= 1'b1; fin <= 1'b1; end
            else begin active <= 1'b0; done <= 1'b1; empty <= !any && !p_valid; end
          end
        end
        case (es)
          E_IDLE: if (cfull) begin eg <= cg; el <= clast; cg <= cg + 12'd1; cfull <= 1'b0; pn <= '0; es <= E_SC; end
          E_SC: if (q[0] == '0) es <= E_GEND;
                else if (bfree) begin bv <= 1'b1; bk <= V_SC; bg <= eg; pn <= 3'd1; es <= E_RUN; end
          E_RUN: if (s == '0) begin if (pn == 3'd4) es <= E_GEND; else pn <= pn + 3'd1; end
                 else if (bfree) begin bv <= 1'b1; bk <= V_RUN; bg <= eg; end
          E_GEND: if (bfree) begin bv <= 1'b1; bk <= V_GEND; es <= el ? E_MEND : E_IDLE; end
          E_MEND: if (bfree) begin bv <= 1'b1; bk <= V_MEND; es <= E_IDLE; end
          default: es <= E_IDLE;
        endcase
      end
    end
  end
endmodule
