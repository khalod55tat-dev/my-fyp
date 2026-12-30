// bs_dispatch.sv -- BitSieve A3.1 dynamic group dispatch (A3 §6.3), part of RTL block 3 (Run 20, 2026-12-12).
//
// A work unit = one scale group's plan entries (SC, N0 runs, N1 runs), ending at the entry with group_end.
// The dispatcher snoops the planner's Plan RAM writes and builds a unit table (first entry address of each unit),
// so replay can start as soon as unit 0 of the matrix is complete (overlap with the front-end, A3 §6.1 item 5).
// Units are handed out in order tile 0 unit 0, unit 1, ... tile 1 unit 0, ... to whichever slice asks first
// (round robin among requesting slices, one grant per cycle). A slice asks when it has issued the last read of its
// current unit (look-ahead claim, A3 §6.3), so units of the next tile go out without a tile barrier.
// Ping-pong window: a unit of tile tau is granted only if tau <= tiles_done + 1 (two partial-y buffers per slice;
// tiles_done = number of tiles the reduce stage has finished).
// Tile offsets are formed incrementally (no multiplier): noff = tau * d_in * 512 (N0/N1 regions), scoff = tau * n_groups * 1024
// = tau * d_in * 8 (SC region).
// Run 23 (Astra port 1): Plan RAM addresses 13 b (depth 4 128): unit table, write counter and g_first.
// Run 23 (Astra port 2): input plan_empty (planner pulse: no entry at all) -> plan complete with 0 units, done;
// the AGUs finish without reads and the reduce emits zero rows for every tile (it needs 0 drain events).
// Run 26: parameter ORD. 0 = units in plan order (Runs 20-25). 1 = largest unit first once the plan is complete
// (LPT): the dispatcher adds up each unit's beats from the snooped Plan RAM words (SC 64, N0/N1 32 per column),
// keeps a taken mask per tile, and a serial scanner (one unit per cycle, <= nu + 1 cycles after a grant) offers the
// largest untaken unit of the current tile (ties -> lower index). Before the plan is complete, units go out in plan
// order (overlap with the front-end is kept). Unit sizes are the same in every tile, so every tile after the plan is
// complete is dispatched largest-first; the end of the matrix then finishes on small units (less imbalance).
// 24 Dec 2026: the unit tables ut / ub are written in a block without the asynchronous reset (LUTRAM, not flip-flops),
// and table indices are cut to the table width (nu, sidx, gsel are one bit wider so they can hold MAXU).
// Run 41 (2026-12-26): input hs: tiles of h = 1024 >> hs rows, so the tile strides are d_in*h/2 (N0/N1) and d_in*h/8 (SC).
// Run 42 (2026-12-27): the tile strides d_in*512 >> hs and d_in*8 >> hs are computed once at start into nstr / sstr
// (registers), so the offset update is a plain 32-b add (Run 41 put the barrel shift in front of the add: 11 LUT levels [est]).
// Run 48 (2026-12-30): parameter TL > 0 adds a tile list of 2^TL entries (LM head by word clusters, rtl/sf/bsf_head.sv). With tl_en the tiles are read in list
// order: tile tau of the job is fetched from the addresses of tile tl[tau] (offset = tl[tau] * stride, one 12 x 13 multiplier), and it waits until that entry has
// been written, so the front-end can run while the list is still being made. g_tau stays the list position. n_tiles is read live then: it may
// drop from an upper limit to the final length when the list is complete (>= 1 tile). TL = 0: no list, unchanged. FAULT 12 = entry tau + 1.
// FAULT (verification only): 5 = N0/N1 tile offset advances by d_in*256 instead of d_in*512.
//                            11 = (ORD 1) the scanner ignores the taken mask (a unit is granted twice in a tile).
`timescale 1ns/1ps
module bs_dispatch #(
  parameter int S     = 4,
  parameter int MAXU  = 32,       // units per matrix (d_in <= 4096 -> 32 groups)
  parameter int ORD   = 0,        // Run 26: 0 = plan order, 1 = largest unit first once the plan is complete
  parameter int SF    = 0,        // 1 = plan runs hold one plane (rtl/sf): 16 beats per column
  parameter int TL    = 0,        // Run 48: log2 of the tile list depth, 0 = no list
  parameter int FAULT = 0
) (
  input  logic              clk,
  input  logic              rst_n,
  input  logic              start,       // one-cycle pulse at matrix start (same cycle as the front-end start)
  input  logic [15:0]       d_in,
  input  logic [15:0]       n_tiles,
  input  logic [1:0]        hs = 2'd0,   // Run 41: tile height h = 1024 >> hs (tile strides d_in*h/2, d_in*h/8)
  input  logic              tl_en = 1'b0, // Run 48: tiles in list order
  input  logic              tl_clr = 1'b0,// empties the list (before the first write)
  input  logic              tl_we = 1'b0, // appends tl_wd
  input  logic [11:0]       tl_wd = 12'd0,
  // Plan RAM write snoop (the planner's write handshake)
  input  logic              plan_empty,  // Run 23: the planner finished without writing any entry
  input  logic              pw_fire,
  input  logic [31:0]       pw_word,
  // reduce progress
  input  logic [15:0]       tiles_done,
  // slice requests and grants
  input  logic [S-1:0]      req,
  output logic [S-1:0]      gnt,         // one-hot, one cycle; the g_* fields are valid in the same cycle
  output logic [12:0]       g_first,     // Plan RAM address of the unit's first entry
  output logic [15:0]       g_tau,
  output logic [31:0]       g_noff,
  output logic [31:0]       g_scoff,
  output logic              busy,
  output logic              done,        // one-cycle pulse after the last unit of the last tile has been granted
  output logic [5:0]        n_units,     // units per tile (Run 21, for the reduce), valid when plan_done
  output logic              plan_done
);
  localparam int UW = $clog2(MAXU) + 1;
  logic [12:0]   ut [0:MAXU-1];
  logic [12:0]   wcnt;
  logic          uopen, pdone, active;
  logic [UW-1:0] nu;                     // complete units written so far
  logic [UW-1:0] cu;                     // next unit to grant
  logic [15:0]   ctau;
  logic [31:0]   noff, scoff;
  logic [$clog2(S)-1:0] rr;
  logic [15:0]   nt;
  logic [31:0]   nstr, sstr;             // Run 42: tile strides, set at start
  // Run 26 (ORD 1): beats per unit, taken mask, serial largest-untaken scanner
  logic [15:0]   ub [0:MAXU-1];
  logic [15:0]   cb;                     // beats of the unit being written
  logic [MAXU-1:0] taken;
  logic [UW-1:0] sidx, bi, pk_i;
  logic [15:0]   bv;
  logic          bok, pk_ok;
  logic [15:0]   eb;
  assign eb = (pw_word[31:30] == 2'd0) ? 16'd64 : (SF != 0) ? {4'd0, pw_word[17:10], 4'd0} : {3'd0, pw_word[17:10], 5'd0};
  logic          lpt;                    // grant from the scanner
  assign lpt = (ORD == 1) && pdone;
  logic [UW-1:0] gsel;
  assign gsel = lpt ? pk_i : cu;

  // round-robin pick among requesting slices, starting at rr
  logic [S-1:0]  pick;
  logic          any;
  logic [$clog2(S)-1:0] ix;               // S must be a power of two
  always_comb begin
    pick = '0; any = 1'b0; ix = rr;
    for (int k = 0; k < S; k++) begin
      if (!any && req[ix] && !gnt[ix]) begin pick[ix] = 1'b1; any = 1'b1; end   // a slice granted last cycle still shows req
      ix = ix + 1'b1;
    end
  end
  logic can;
  localparam int UI = UW - 1;              // table index width
  wire pw_act = pw_fire && active && !start;
  always_ff @(posedge clk) begin           // unit tables: valid only below nu, so they need no reset
    if (pw_act && !uopen)     ut[nu[UI-1:0]] <= wcnt;
    if (pw_act && pw_word[7]) ub[nu[UI-1:0]] <= cb + eb;
  end
  // Run 48: tile list. nx_* = offsets of the next tile, formed in three steps (read, multiply, shift) while the current tile is dispatched
  logic        c_ok;                      // offsets of the current tile are valid
  logic        nx_ok;
  logic [31:0] nx_n, nx_s;
  logic        adv;                       // last unit of a tile granted
  assign adv = can && any && pdone && (cu + 1'b1 == nu);
  generate if (TL > 0) begin : g_tl
    logic [11:0] tl [0:(1 << TL)-1];
    logic [TL:0] wn, fi; logic [1:0] ph; logic [11:0] id; logic [24:0] pr; logic en;
    always_ff @(posedge clk) begin
      if (tl_we) tl[wn[TL-1:0]] <= tl_wd;
      id <= tl[fi[TL-1:0] + TL'(FAULT == 12)]; pr <= id * d_in[12:0];
    end
    wire take = en && !c_ok && nx_ok;
    always_ff @(posedge clk or negedge rst_n) begin
      if (!rst_n) begin wn <= '0; fi <= '0; ph <= '0; en <= 1'b0; nx_ok <= 1'b0; c_ok <= 1'b0; nx_n <= '0; nx_s <= '0; end
      else begin
        if (tl_clr) wn <= '0; else if (tl_we) wn <= wn + 1'b1;
        if (start) begin fi <= '0; ph <= '0; en <= tl_en; nx_ok <= 1'b0; c_ok <= !tl_en; end
        else if (en) begin
          if (take) begin c_ok <= 1'b1; nx_ok <= 1'b0; fi <= fi + 1'b1; ph <= '0; end
          else if (!nx_ok) begin
            if (ph != 2'd0 || fi < wn) ph <= ph + 2'd1;              // 0 -> 1 list read, 1 -> 2 multiply, 2 -> 0 result
            if (ph == 2'd2) begin nx_ok <= 1'b1; nx_n <= {pr[22:0], 9'd0} >> hs; nx_s <= {4'd0, pr, 3'd0} >> hs; ph <= 2'd0; end
          end
          if (adv) c_ok <= 1'b0;
        end
      end
    end
  end else begin : g_no
    assign c_ok = 1'b1; assign nx_ok = 1'b0; assign nx_n = '0; assign nx_s = '0;
  end endgenerate
  wire tl_take = (TL > 0) && !c_ok && nx_ok;
  wire [15:0] ntl = (TL > 0 && tl_en) ? n_tiles : nt;
  wire        tl_end = (TL > 0) && tl_en && !c_ok && (ctau == ntl);   // the list turned out to end here
  assign can  = active && c_ok && (cu < nu) && (ctau < ntl) && (ctau <= tiles_done + 16'd1) && (!lpt || pk_ok);
  assign busy = active;
  assign n_units = 6'(nu);
  assign plan_done = pdone;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      wcnt <= '0; uopen <= 1'b0; pdone <= 1'b0; active <= 1'b0; nu <= '0; cu <= '0; ctau <= '0;
      noff <= '0; scoff <= '0; rr <= '0; gnt <= '0; g_first <= '0; g_tau <= '0; g_noff <= '0; g_scoff <= '0;
      done <= 1'b0; nt <= '0; nstr <= '0; sstr <= '0;
      cb <= '0; taken <= '0; sidx <= '0; bi <= '0; pk_i <= '0; bv <= '0; bok <= 1'b0; pk_ok <= 1'b0;
    end else begin
      gnt <= '0; done <= 1'b0;
      if (start) begin
        wcnt <= '0; uopen <= 1'b0; pdone <= 1'b0; active <= 1'b1; nu <= '0; cu <= '0; ctau <= '0;
        noff <= '0; scoff <= '0; nt <= n_tiles; rr <= '0;   // Run 44: round robin restarts at slice 0 every job
        nstr <= ((FAULT == 5) ? {8'd0, d_in, 8'd0} : {7'd0, d_in, 9'd0}) >> hs;
        sstr <= {13'd0, d_in, 3'd0} >> hs;
        cb <= '0; taken <= '0; sidx <= '0; bok <= 1'b0; pk_ok <= 1'b0;
      end else if (active) begin
        // ---- unit table from the Plan RAM write stream
        if (plan_empty) begin pdone <= 1'b1; active <= 1'b0; done <= 1'b1; end   // Run 23: no units at all
        if (pw_fire) begin
          wcnt <= wcnt + 13'd1;
          if (!uopen) uopen <= 1'b1;
          if (pw_word[7]) begin nu <= nu + 1'b1; uopen <= 1'b0; cb <= '0; end
          else cb <= cb + eb;
          if (pw_word[6]) pdone <= 1'b1;
        end
        // ---- Run 26 (ORD 1): scanner for the largest untaken unit of the current tile (restarts after every grant)
        if (ORD == 1 && pdone) begin
          if (sidx < nu) begin
            if ((!taken[sidx[UI-1:0]] || FAULT == 11) && (!bok || ub[sidx[UI-1:0]] > bv)) begin bv <= ub[sidx[UI-1:0]]; bi <= sidx; bok <= 1'b1; end
            sidx <= sidx + 1'b1;
          end else if (!pk_ok) begin pk_ok <= bok; pk_i <= bi; end
        end
        if (tl_end) begin active <= 1'b0; done <= 1'b1; end
        if (tl_take) begin noff <= nx_n; scoff <= nx_s; end          // Run 48
        // ---- grant
        if (can && any) begin
          gnt <= pick; g_first <= ut[gsel[UI-1:0]]; g_tau <= ctau; g_noff <= noff; g_scoff <= scoff;
          taken[gsel[UI-1:0]] <= 1'b1; sidx <= '0; bok <= 1'b0; pk_ok <= 1'b0;
          for (int s = 0; s < S; s++) if (pick[s]) rr <= $clog2(S)'(s + 1);
          if (pdone && (cu + 1'b1 == nu)) begin                // last unit of this tile
            cu <= '0; ctau <= ctau + 16'd1; taken <= '0;
            noff  <= noff + nstr;
            scoff <= scoff + sstr;
            if (ctau + 16'd1 == ntl) begin active <= 1'b0; done <= 1'b1; end
          end else cu <= cu + 1'b1;
        end
      end
    end
  end
endmodule
