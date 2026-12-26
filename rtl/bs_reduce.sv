// bs_reduce.sv -- BitSieve A3.1 tile-end reduce (A3 §6.3, §6.6), RTL block 6 (Run 21, 2026-12-13).
//
// Counts the slices' drain-done events per tile parity. When every unit of the next tile tau has been drained
// (count == units per tile, known once the planner has written the last entry), it reads the S partial-y buffers of
// parity tau mod 2 at 4 rows per cycle (256 cycles), adds them (S-way, 36 b) and streams y_tile out
// (4 rows per beat: rows 64*b + 16*k + m, k = 0..3, for address {b, m}). After the last address it clears the parity
// in every slice (rr_clr) and increments tiles_done, which opens the dispatcher's ping-pong window for tile tau + 2.
// Pipeline (Run 21-34): R0 address -> R1 slice data (registered BRAM read) -> R2 sum registered -> y out.
// Run 23 (Astra port 4): y_ready back-pressure. The sums go into a 4-entry output queue {tau, row, 4 x 36 b}; a
// partial-y read is issued only when a queue slot is reserved for it (used + reads in flight < 4), so a stalled
// consumer (scratchpad port B, top-K tracker) pauses the reduce without losing a row. y_valid = queue not empty.
// Run 35 (2026-12-23, review left-over (b)): the 4-way 36-b sum no longer follows the partial-y BRAM read in the same
// cycle. Pipeline now R0 address -> R1 slice data -> R2 pair sums (v0 + v1, v2 + v3) registered -> R3 final add ->
// queue. A queue slot is reserved for every read in flight (used + a1 + a2 < 4); with an always-ready consumer a slot
// lives 3 cycles, so the 4-entry queue still sustains one beat per cycle (+1 cycle per tile).
// Run 41 (2026-12-26): input hs: a tile has h = 1024 >> hs rows, the reduce reads h/4 addresses.
// FAULT (verification only): 10 = the reduce starts one unit early (before the last drain of the tile is done),
//   15 = (Run 35) the queue reservation ignores the read in R2 (used + a1 < 4): a stalled consumer loses a beat.
`timescale 1ns/1ps
module bs_reduce #(
  parameter int S     = 4,     // the adder tree below is written for S = 4
  parameter int FAULT = 0
) (
  input  logic              clk,
  input  logic              rst_n,
  input  logic              start,
  input  logic [15:0]       n_tiles,
  input  logic [1:0]        hs = 2'd0,     // Run 41: tile height h = 1024 >> hs (h/4 reads per tile)
  input  logic [5:0]        n_units,       // units per tile (valid when units_ok)
  input  logic              units_ok,
  input  logic [S-1:0]      dd_valid,
  input  logic [S*12-1:0]   dd_tau,
  // read port to the slices
  output logic              rr_en,
  output logic              rr_par,
  output logic [7:0]        rr_addr,
  input  logic [S*144-1:0]  rr_data,
  output logic              rr_clr,
  // y_tile stream (to the scratchpad / top-K tracker)
  output logic              y_valid,
  input  logic              y_ready,       // Run 23: consumer accepts the y beat (y_valid && y_ready)
  output logic [15:0]       y_tau,
  output logic [9:0]        y_row,         // row of k = 0; the beat holds rows y_row + 16k
  output logic [4*36-1:0]   y_data,
  output logic [15:0]       tiles_done,
  output logic              done
);
  logic [6:0]  cnt [0:1];
  logic [15:0] rt;                          // tile being / next to be reduced
  logic        act, a1, a2; logic [7:0] ra1, ra2; logic [15:0] rt1, rt2;
  logic [2:0]  nev [0:1];                  // drain events this cycle per parity
  always_comb begin
    nev[0] = '0; nev[1] = '0;
    for (int s = 0; s < S; s++) if (dd_valid[s]) begin
      if (dd_tau[12*s]) nev[1] = nev[1] + 3'd1; else nev[0] = nev[0] + 3'd1;
    end
  end
  wire [6:0] need = (FAULT == 10) ? {1'b0, n_units} - 7'd1 : {1'b0, n_units};
  wire       go   = !act && units_ok && (rt < n_tiles) && (cnt[rt[0]] == need);
  logic [2:0] used;                         // Run 23: output queue occupancy
  wire [2:0] infl = {2'd0, a1} + ((FAULT == 15) ? 3'd0 : {2'd0, a2});   // reads in flight (R1, R2)
  wire       iss  = act && ((used + infl) < 3'd4);   // issue a read only with a reserved queue slot
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      cnt[0] <= '0; cnt[1] <= '0; rt <= '0; act <= 1'b0; rr_addr <= '0; rr_par <= 1'b0; rr_clr <= 1'b0; tiles_done <= '0;
    end else if (start) begin
      cnt[0] <= '0; cnt[1] <= '0; rt <= '0; act <= 1'b0; rr_addr <= '0; rr_clr <= 1'b0; tiles_done <= '0;
    end else begin
      rr_clr <= 1'b0;
      cnt[0] <= cnt[0] + {4'd0, nev[0]} - ((go && !rt[0]) ? need : 7'd0);
      cnt[1] <= cnt[1] + {4'd0, nev[1]} - ((go &&  rt[0]) ? need : 7'd0);
      if (go) begin act <= 1'b1; rr_addr <= '0; rr_par <= rt[0]; end
      else if (iss) begin
        rr_addr <= rr_addr + 8'd1;
        if (rr_addr == (8'd255 >> hs)) begin act <= 1'b0; rr_clr <= 1'b1; rt <= rt + 16'd1; tiles_done <= tiles_done + 16'd1; end
      end
    end
  end
  assign rr_en = iss;
  // the last read (address 255) is issued in the same cycle as rr_clr is registered; its data is captured at the
  // next edge (rr_data is masked with the slice's yval flag, cleared by rr_clr one cycle later -> still valid).
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin a1 <= 0; a2 <= 0; ra1 <= 0; ra2 <= 0; rt1 <= 0; rt2 <= 0; end
    else begin a1 <= iss && !start; ra1 <= rr_addr; rt1 <= rt; a2 <= a1; ra2 <= ra1; rt2 <= rt1; end
  end
  // R2: pair sums registered (Run 35); R3: final add into the queue. S = 4: (s0 + s1) + (s2 + s3).
  logic [4*36-1:0] p01, p23;                // 36 b: the reduce wraps at 36 b, as before (A3 §6.6 width)
  logic [4*36-1:0] sum;
  genvar gk;
  generate for (gk = 0; gk < 4; gk++) begin : g_k
    wire [35:0] v0 = rr_data[144*0 + 36*gk +: 36], v1 = rr_data[144*1 + 36*gk +: 36];
    wire [35:0] v2 = rr_data[144*2 + 36*gk +: 36], v3 = rr_data[144*3 + 36*gk +: 36];
    always_ff @(posedge clk) if (a1) begin p01[36*gk +: 36] <= v0 + v1; p23[36*gk +: 36] <= v2 + v3; end
    assign sum[36*gk +: 36] = p01[36*gk +: 36] + p23[36*gk +: 36];
  end endgenerate
  // Run 23: 4-entry output queue (pushed with the registered sum, popped by y_ready)
  logic [15:0] qt [0:3]; logic [9:0] qr [0:3]; logic [4*36-1:0] qd [0:3];
  logic [1:0]  qh, qtl;
  wire         pop = y_valid && y_ready;
  always_ff @(posedge clk) if (a2) begin qt[qtl] <= rt2; qr[qtl] <= {ra2[7:4], 2'b00, ra2[3:0]}; qd[qtl] <= sum; end
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin used <= '0; qh <= '0; qtl <= '0; end
    else if (start) begin used <= '0; qh <= '0; qtl <= '0; end
    else begin
      if (a2) qtl <= qtl + 2'd1;
      if (pop) qh <= qh + 2'd1;
      used <= used + {2'd0, a2} - {2'd0, pop};
    end
  end
  assign y_valid = (used != 3'd0);
  assign y_tau   = qt[qh];
  assign y_row   = qr[qh];
  assign y_data  = qd[qh];
  assign done = (tiles_done == n_tiles) && !act && !a1 && !a2 && !y_valid;
endmodule
