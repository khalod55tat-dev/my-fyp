// fv_dispatch_ord.sv -- Run 26 (2026-12-16 AM): the Run-25 harness for rtl/bs_dispatch.sv with ORD = 1 (largest unit first
// once the plan is complete). D2 is replaced by D2' (exactly once per tile in any order, only complete units) and a new
// L1 (LPT): a grant made after the plan is complete is a largest untaken unit of its tile (ties -> lower index).
// Unit beats are computed from the symbolic Plan RAM words exactly as A3 defines them (SC 64, N0/N1 32 per column).
// Original header (Run 25):
// fv_dispatch.sv -- Run 25 (2026-12-15 PM): A-QED-style formal harness for rtl/bs_dispatch.sv (A3 §6.3).
//
// Environment (all symbolic, assumptions only):
//   - an abstract planner writes NU units (0..NUMAX) of E_u entries (1..EMAX) each, in order, with free gaps; group_end on
//     each unit's last entry, last on the plan's last entry; NU = 0 -> a plan_empty pulse instead (Run 23 port);
//   - d_in in {128, 256, ..., 4096}, n_tiles in 1..NTMAX;
//   - S = 4 abstract AGUs: an idle slice requests (and keeps requesting until granted, also the cycle after a grant,
//     as the real AGU does); a busy slice returns to idle after a free number of cycles (fair: <= STALL);
//   - an abstract reduce: tiles_done counts up by at most 1 per cycle and never passes the tiles whose units were all
//     granted (fair: it catches up within STALL cycles).
// Checked properties (copy of the RTL, real parameters S = 4, MAXU = 32):
//   D1 grants one-hot, only to a requesting slice;
//   D2 exactly-once, in order: the k-th grant is (tile k / NU, unit k mod NU) with g_first = that unit's first Plan RAM
//      address, and only after that unit's group_end entry was written (no grant of an incomplete unit);
//   D3 ping-pong window: g_tau <= tiles_done + 1 and g_tau < n_tiles;
//   D4 tile offsets: g_noff = tau * d_in * 512, g_scoff = tau * d_in * 8;
//   D5 done exactly once, after exactly NU * n_tiles grants (0 for an empty plan); no grant after done; n_units = NU;
//   RB response bound: done within BOUND cycles of start.
// `PRE: Run-22 snapshot (12-b g_first, no plan_empty input) -> the empty plan never finishes (RB fails).
`timescale 1ns/1ps
module fv_dispatch_ord #(
  parameter int S     = 4,
  parameter int NUMAX = 3,
  parameter int EMAX  = 2,
  parameter int NTMAX = 3,
  parameter int STALL = 2,
  parameter int BOUND = 100,
  parameter int FAULT = 0
) (input logic clk);
`ifdef PRE
  localparam int GFW = 12;
`else
  localparam int GFW = 13;
`endif
  reg [15:0] cyc = 0;
  always @(posedge clk) if (cyc != 16'hffff) cyc <= cyc + 1;
  wire rst_n = (cyc != 0);
  wire start = (cyc == 1);

  (* anyconst *) reg [2:0]  nu;               // units in the plan
  (* anyconst *) reg [1:0]  e0, e1, e2;       // entries per unit (1..EMAX)
  (* anyconst *) reg [5:0]  dk;               // d_in = 128 * dk
  (* anyconst *) reg [2:0]  nt;               // n_tiles
  wire [15:0] d_in = {dk, 7'd0};
  function automatic [31:0] tmul(input [15:0] t, input [31:0] x);  // t * x for t <= 3 (NTMAX <= 3, no multiplier)
    tmul = (t[0] ? x : 32'd0) + (t[1] ? (x << 1) : 32'd0);
  endfunction
  wire [15:0] n_tiles = {13'd0, nt};
  always @(*) begin
    assume(nu <= NUMAX);
    assume(e0 >= 1 && e0 <= EMAX); assume(e1 >= 1 && e1 <= EMAX); assume(e2 >= 1 && e2 <= EMAX);
    assume(dk >= 1 && dk <= 32);
    assume(nt >= 1 && nt <= NTMAX);
  end
  wire [3:0] f0 = 0, f1 = e0, f2 = e0 + e1;          // first Plan RAM address of each unit
  wire [3:0] ne = (nu == 0) ? 0 : (nu == 1) ? e0 : (nu == 2) ? e0 + e1 : e0 + e1 + e2;   // total entries
  function automatic [3:0] first_of(input [2:0] u);
    first_of = (u == 0) ? f0 : (u == 1) ? f1 : f2;
  endfunction
  function automatic [3:0] uend(input [3:0] w);        // index of the unit that ends at entry w (or 7 if none)
    uend = (w + 1 == f1 && nu >= 1) ? 0 : (w + 1 == f2 && nu >= 2) ? 1 : (w + 1 == ne && nu >= 3) ? 2 : 7;
  endfunction

  // ---------------- abstract planner (write stream)
  (* anyseq *) wire pw_go, pe_go;
  (* anyseq *) wire [31:0] pw_rand;
  reg [3:0] wi;                                 // entries written
  reg pe_sent;
  wire pw_fire = (cyc >= 2) && (wi < ne) && pw_go;
  wire wlast   = (wi + 1 == ne);
  wire wge     = wlast || (wi + 1 == f1 && nu >= 2) || (wi + 1 == f2 && nu >= 3);
  wire [31:0] pw_word = {pw_rand[31:8], wge, wlast, pw_rand[5:0]};
  wire plan_empty = (cyc >= 2) && (nu == 0) && !pe_sent && pe_go;
  reg [2:0] ucomp;                              // units whose group_end entry has been written
  // ---------------- abstract AGUs
  (* anyseq *) wire [S-1:0] back;
  reg [S-1:0] sidle; reg dseen;
  wire [S-1:0] req = sidle & {S{!dseen && cyc >= 2}};
  // ---------------- abstract reduce
  (* anyseq *) wire td_go;
  reg [15:0] tiles_done; reg [15:0] tfull;      // tiles with every unit granted

  wire [S-1:0] gnt; wire [GFW-1:0] g_first; wire [15:0] g_tau; wire [31:0] g_noff, g_scoff;
  wire busy, done, plan_done; wire [5:0] n_units;
  bs_dispatch #(.S(S), .ORD(1), .FAULT(FAULT)) dut (
    .clk, .rst_n, .start, .d_in, .n_tiles,
`ifndef PRE
    .plan_empty,
`endif
    .pw_fire, .pw_word, .tiles_done, .req, .gnt, .g_first, .g_tau, .g_noff, .g_scoff, .busy, .done,
    .n_units, .plan_done);

  // fairness
  reg [3:0] lw, le, ltd; reg [3:0] lb [0:S-1];
  integer s;
  always @(posedge clk) begin
    lw  <= (pw_fire || wi >= ne || cyc < 2) ? 0 : lw + 1;
    le  <= (plan_empty || pe_sent || nu != 0 || cyc < 2) ? 0 : le + 1;
    ltd <= (tiles_done >= tfull || td_go) ? 0 : ltd + 1;
    for (s = 0; s < S; s = s + 1) lb[s] <= (sidle[s] || back[s]) ? 0 : lb[s] + 1;
  end
  always @(*) begin
    if (lw >= STALL) assume(pw_go);
    if (le >= STALL) assume(pe_go);
    if (ltd >= STALL) assume(td_go);
    for (s = 0; s < S; s = s + 1) if (lb[s] >= STALL) assume(back[s]);
  end

  // ---------------- monitors
  reg [7:0] ng; reg [2:0] hu; reg [15:0] htau; reg [1:0] dn;
  // Run 26: beats per unit (from the symbolic words), granted mask of the current tile, plan-complete flag
  reg [15:0] hb0, hb1, hb2, hcb; reg [2:0] gm; reg pcomp, pcd;   // pcd = plan complete when the (registered) grant was decided
  wire [15:0] web = (pw_word[31:30] == 2'd0) ? 16'd64 : {3'd0, pw_word[17:10], 5'd0};
  wire [2:0] gu = (g_first == first_of(0)) ? 3'd0 : (g_first == first_of(1) && nu >= 2) ? 3'd1 : (g_first == first_of(2) && nu >= 3) ? 3'd2 : 3'd7;
  function automatic [15:0] hb(input [2:0] u); hb = (u == 0) ? hb0 : (u == 1) ? hb1 : hb2; endfunction
  function automatic beats_ok(input [2:0] u, input [2:0] v);   // u may be granted before untaken v
    beats_ok = (hb(u) > hb(v)) || (hb(u) == hb(v) && u < v);
  endfunction
  always @(posedge clk) begin
    if (!rst_n || start) begin
      wi <= 0; pe_sent <= 0; ucomp <= 0; sidle <= {S{1'b1}}; dseen <= 0; tiles_done <= 0; tfull <= 0;
      ng <= 0; hu <= 0; htau <= 0; dn <= 0; hb0 <= 0; hb1 <= 0; hb2 <= 0; hcb <= 0; gm <= 0; pcomp <= 0; pcd <= 0;
    end else begin
      if (pw_fire) begin wi <= wi + 1; if (wge) ucomp <= ucomp + 1;
        if (wge) begin
          if (ucomp == 0) hb0 <= hcb + web; else if (ucomp == 1) hb1 <= hcb + web; else hb2 <= hcb + web;
          hcb <= 0;
        end else hcb <= hcb + web;
        if (wlast) pcomp <= 1;
      end
      pcd <= pcomp;
      if (plan_empty) pe_sent <= 1;
      for (s = 0; s < S; s = s + 1) begin
        if (gnt[s]) sidle[s] <= 1'b0;
        else if (!sidle[s] && back[s]) sidle[s] <= 1'b1;
      end
      if (done) dseen <= 1;
      if (td_go && tiles_done < tfull) tiles_done <= tiles_done + 1;
      if (done) dn <= dn + 1;
      if (|gnt) begin
        ng <= ng + 1;
        if (hu + 1 == nu) begin hu <= 0; htau <= htau + 1; tfull <= htau + 1; gm <= 0; end else begin hu <= hu + 1; gm <= gm | (3'd1 << gu); end
      end
    end
  end

  always @(posedge clk) if (rst_n && !start) begin
    // D1
    assert((gnt & (gnt - 1)) == 0);
    assert((gnt & ~req) == 0);
    if (|gnt) begin
      // D2
      assert(nu != 0);
      assert(g_tau == htau);
      // D2': a complete, not yet granted unit of this tile
      assert(gu != 7);
      assert(gu < ucomp);
      assert(!gm[gu]);
      // L1: after the plan is complete, the largest untaken unit
      if (pcd) begin
        if (nu >= 1 && gu != 0 && !gm[0]) assert(beats_ok(gu, 0));
        if (nu >= 2 && gu != 1 && !gm[1]) assert(beats_ok(gu, 1));
        if (nu >= 3 && gu != 2 && !gm[2]) assert(beats_ok(gu, 2));
      end
      // D3
      assert(g_tau <= tiles_done + 1);
      assert(g_tau < n_tiles);
      // D4
      assert(g_noff == (tmul(g_tau, {16'd0, d_in}) << 9));   // tau * d_in * 512
      assert(g_scoff == (tmul(g_tau, {16'd0, d_in}) << 3));  // tau * d_in * 8
      assert(dn == 0);
    end
    // D5
    assert(dn <= 1);
    if (done) begin
      assert(ng + ((|gnt) ? 1 : 0) == nu * nt);
      assert(n_units == nu);
    end
    if (dn != 0) assert(!busy);
    // RB
    if (cyc >= BOUND) assert(dn == 1);
  end
endmodule
