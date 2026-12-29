// bs_router.sv -- BitSieve A3.1 stream router, one per slice (A3 §6.4), RTL block 4 (Run 20, 2026-12-12).
//
// The AGU pushes one tag per accepted read address into a tag FIFO (depth OUT; no tag RAM, single AXI ID, in-order R).
// For every R beat the router pops nothing until RLAST; it labels the beat from the head tag and the beat counter bi:
//   off = ro[21:4] + bi  (16-B units inside the tile region; a read cut by the 4 KB rule may cross a chunk boundary)
//   SC     : kind 0, row = off[5:0]*16 (first of the 16 scale bytes in this beat), group = off[17:6]
//   N0 / N1: kind 1, column = off[17:5], plane = off[4] (pt = {region == N1, plane}: 0 P0, 1 P1, 2 R0, 3 R1), beat = off[3:0]
//   STREAM : kind 2, data only (to the stream merge / VU FIFO)
// gend marks the last beat of a unit (tag unit_end and the read's last beat): the lanes swap banks and start the drain.
// Output register with valid/ready; RREADY = output register free (zero-bubble pass-through).
// Tag FIFO memory (24 Dec 2026, idea from the BitSieve-FPGA-LLM-Decoding S05 router): written in its own clocked block
// without the asynchronous reset, so synthesis maps it to LUTRAM instead of OUT x TW flip-flops and a read mux.
// err (sticky): RLAST not on beat len-1, or a beat with no tag. 'keep' (planned or promoted column) is decided by the
// lane block from the tier map, because it needs the column's x anyway (A3 §6.5).
// Run 41 (2026-12-26): input hs (tile height h = 1024 >> hs): the column / plane / beat and SC group / row fields of off
// move by hs bits (a 4:1 mux per field).
// FAULT (verification only): 4 = SC row ignores the beat counter (every beat of a read writes the same 16 rows).
`timescale 1ns/1ps
module bs_router #(
  parameter int OUT   = 16,
  parameter int TW    = 38,
  parameter int SF    = 0,          // 1 = one plane per run (rtl/sf): off = {plane, col * chunk beats + beat}
  parameter int FAULT = 0
) (
  input  logic          clk,
  input  logic          rst_n,
  input  logic          start,
  input  logic [1:0]    hs = 2'd0,      // Run 41: tile height h = 1024 >> hs (chunk h/4 B, column h/2 B, SC block h B)
  // tags from the AGU
  input  logic          tq_push,
  input  logic [TW-1:0] tq_tag,
  output logic          tq_full,
  // AXI read data channel
  input  logic          rvalid,
  output logic          rready,
  input  logic [127:0]  rdata,
  input  logic          rlast,
  output logic          r_done,         // one read completed (to the AGU's outstanding counter)
  // labelled beat stream
  output logic          o_valid,
  input  logic          o_ready,
  output logic [1:0]    o_kind,         // 0 SC, 1 operand (N0/N1), 2 STREAM
  output logic [127:0]  o_data,
  output logic [1:0]    o_pt,
  output logic [11:0]   o_col,          // column (operand) or scale group (SC)
  output logic [3:0]    o_beat,         // beat inside the 256-B chunk = row block (rows 64*beat .. +63)
  output logic [9:0]    o_row,          // SC: first row of the 16 scale bytes
  output logic [11:0]   o_tau,
  output logic          o_gend,
  output logic          err
);
  localparam int QW = $clog2(OUT);
  logic [TW-1:0] q [0:OUT-1];
  logic [QW-1:0] wp, rp;
  logic [QW:0]   cnt;
  logic [4:0]    bi;
  assign tq_full = (cnt == (QW+1)'(OUT));

  wire [TW-1:0] h     = q[rp];
  wire [17:0]   h_ro  = h[17:0];
  wire [1:0]    h_reg = h[19:18];
  wire [4:0]    h_len = h[24:20];
  wire          h_ue  = h[25];
  wire [11:0]   h_tau = h[37:26];
  wire [17:0]   off   = h_ro + ((FAULT == 4 && h_reg == 2'd0) ? 18'd0 : {13'd0, bi});
  // Run 41: field split of off by tile height (16-B units): N0/N1 col = off >> (5 - hs), plane = off[4 - hs],
  // beat = off[3 - hs : 0]; SC group = off >> (6 - hs), 16-row block = off[5 - hs : 0]
  logic [11:0] d_col, d_grp; logic d_pl; logic [3:0] d_beat; logic [5:0] d_r16;
  always_comb case ((FAULT == 16) ? 2'd0 : hs)   // FAULT 16 (Run 41): hs ignored in the beat labels
    2'd0: begin d_col = off[16:5]; d_pl = off[4]; d_beat = off[3:0];        d_grp = off[17:6]; d_r16 = off[5:0]; end
    2'd1: begin d_col = off[15:4]; d_pl = off[3]; d_beat = {1'b0, off[2:0]}; d_grp = off[16:5]; d_r16 = {1'b0, off[4:0]}; end
    2'd2: begin d_col = off[14:3]; d_pl = off[2]; d_beat = {2'b0, off[1:0]}; d_grp = off[15:4]; d_r16 = {2'b0, off[3:0]}; end
    default: begin d_col = off[13:2]; d_pl = off[1]; d_beat = {3'b0, off[0]}; d_grp = off[14:3]; d_r16 = {3'b0, off[2:0]}; end
  endcase
  wire          lastb = ({1'b0, bi} == {1'b0, h_len} - 6'd1);

  assign rready = (!o_valid || o_ready) && (cnt != 0);
  wire   rfire  = rvalid && rready;
  assign r_done = rfire && rlast;

  // SF = 1: a column of one plane is 16 >> hs beats; the plane bit sits at off[16]
  logic [11:0] s_col; logic [3:0] s_beat;
  always_comb case (hs)
    2'd0: begin s_col = off[15:4]; s_beat = off[3:0]; end
    2'd1: begin s_col = off[14:3]; s_beat = {1'b0, off[2:0]}; end
    2'd2: begin s_col = off[13:2]; s_beat = {2'd0, off[1:0]}; end
    default: begin s_col = off[12:1]; s_beat = {3'd0, off[0]}; end
  endcase
  // the entry is valid only through cnt, so the memory needs no reset
  always_ff @(posedge clk) if (tq_push) q[wp] <= tq_tag;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      wp <= '0; rp <= '0; cnt <= '0; bi <= '0; o_valid <= 1'b0; err <= 1'b0;
      o_kind <= '0; o_data <= '0; o_pt <= '0; o_col <= '0; o_beat <= '0; o_row <= '0; o_tau <= '0; o_gend <= 1'b0;
    end else begin
      if (start) err <= 1'b0;
      if (tq_push) wp <= wp + 1'b1;
      cnt <= cnt + (QW+1)'(tq_push) - (QW+1)'(rfire && rlast);
      if (o_valid && o_ready) o_valid <= 1'b0;
      if (rvalid && cnt == 0) err <= 1'b1;
      if (rfire) begin
        o_valid <= 1'b1; o_data <= rdata; o_tau <= h_tau; o_gend <= h_ue && lastb;
        o_kind  <= (h_reg == 2'd3) ? 2'd2 : (h_reg == 2'd0) ? 2'd0 : 2'd1;
        o_pt    <= {h_reg == 2'd2, (SF != 0) ? off[16] : d_pl};
        o_col   <= (h_reg == 2'd0) ? d_grp : (SF != 0) ? s_col : d_col;
        o_beat  <= (SF != 0) ? s_beat : d_beat;
        o_row   <= {d_r16, 4'd0};
        if (rlast != lastb) err <= 1'b1;
        if (rlast) begin bi <= '0; rp <= rp + 1'b1; end else bi <= bi + 5'd1;
      end
    end
  end
endmodule
