// bs_stream_merge.sv -- BitSieve A3.1 KV stream mode reorder (A3 §6.4 STREAM, Run-12 contract), part of RTL block 4
// (Run 20, 2026-12-12).
//
// Read k of a STREAM descriptor (256 B) comes from slice k mod S. Each slice lands its beats in a staging buffer of
// 2 x 256 B (slot = (k / S) mod 2 = the slice's read parity); a slice's input is held (ready low -> RREADY low) while the
// slot its next read needs still holds an undrained read. The VU FIFO side drains reads in global order k = 0, 1, 2 ...,
// cut-through: 64-B word w of read k leaves once beats 4w .. 4w+3 of read k are in. The VU therefore sees the region in
// plain address order whatever the port latencies (golden: stream_fifo()).
// Staging buffers are distributed RAM (per slice 4 banks of 8 x 128 b; a 64-B word = the 4 banks at one address).
// FAULT (verification only): 6 = drain does not wait for the word's beats (only for the first beat of the read).
`timescale 1ns/1ps
module bs_stream_merge #(
  parameter int S     = 4,
  parameter int FAULT = 0
) (
  input  logic             clk,
  input  logic             rst_n,
  input  logic             start,
  input  logic [31:0]      n_reads,
  input  logic [S-1:0]     in_valid,
  output logic [S-1:0]     in_ready,
  input  logic [S*128-1:0] in_data,
  output logic             v_valid,
  input  logic             v_ready,
  output logic [511:0]     v_data,
  output logic             done
);
  localparam int SW = $clog2(S);
  logic [4:0]   fill [0:S-1][0:1];        // beats landed in the slot
  logic         sbusy [0:S-1][0:1];       // slot holds a read that is not fully drained
  logic [3:0]   bcnt [0:S-1];             // beat counter of the read being landed
  logic         wslot [0:S-1];            // slot of the read being landed (read parity)
  logic [31:0]  k;                        // next read to drain
  logic [1:0]   w;                        // next word of read k
  logic         act;

  wire [SW-1:0] ks = k[SW-1:0];
  wire          kp = k[SW];
  wire [4:0]    need = (FAULT == 6) ? 5'd1 : {1'b0, w, 2'b00} + 5'd4;
  assign v_valid = act && (k < n_reads) && sbusy[ks][kp] && (fill[ks][kp] >= need);
  // staging: per slice 4 banks (beat mod 4) x 8 words {slot, beat / 4} of 128 b -> distributed RAM, 1 write + 1 async read
  // each (Run 20: as flops the 4 x 2 x 256 B cost 16 k FF + 6.6 k LUT [est])
  logic [127:0] rdw [0:S-1][0:3];
  genvar gs, gb;
  generate for (gs = 0; gs < S; gs++) begin : g_s
    for (gb = 0; gb < 4; gb++) begin : g_b
      logic [127:0] m [0:7];
      always_ff @(posedge clk) if (in_valid[gs] && in_ready[gs] && bcnt[gs][1:0] == gb) m[{wslot[gs], bcnt[gs][3:2]}] <= in_data[128*gs +: 128];
      assign rdw[gs][gb] = m[{kp, w}];
    end
  end endgenerate
  always_comb for (int m = 0; m < 4; m++) v_data[128*m +: 128] = rdw[ks][m];
  assign done = act && (k >= n_reads);
  always_comb for (int s = 0; s < S; s++) in_ready[s] = act && ((bcnt[s] != 0) || !sbusy[s][wslot[s]]);

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      k <= '0; w <= '0; act <= 1'b0;
      for (int s = 0; s < S; s++) begin bcnt[s] <= '0; wslot[s] <= 1'b0;
        for (int p = 0; p < 2; p++) begin fill[s][p] <= '0; sbusy[s][p] <= 1'b0; end end
    end else if (start) begin
      k <= '0; w <= '0; act <= 1'b1;
      for (int s = 0; s < S; s++) begin bcnt[s] <= '0; wslot[s] <= 1'b0;
        for (int p = 0; p < 2; p++) begin fill[s][p] <= '0; sbusy[s][p] <= 1'b0; end end
    end else begin
      // drain (before the land updates below, so a slot freed here is seen as free only next cycle)
      if (v_valid && v_ready) begin
        w <= w + 2'd1;
        if (w == 2'd3) begin sbusy[ks][kp] <= 1'b0; fill[ks][kp] <= '0; k <= k + 32'd1; end
      end
      // land
      for (int s = 0; s < S; s++) if (in_valid[s] && in_ready[s]) begin
        fill[s][wslot[s]] <= fill[s][wslot[s]] + 5'd1;
        sbusy[s][wslot[s]] <= 1'b1;
        bcnt[s] <= bcnt[s] + 4'd1;
        if (bcnt[s] == 4'd15) wslot[s] <= ~wslot[s];
      end
    end
  end
endmodule
