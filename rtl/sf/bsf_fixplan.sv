// bsf_fixplan.sv -- read list for a dense 4-bit read, no column choice (Run 53, 2 Jan 2027).
// Every group of 128 columns gets the same three entries: its scales, plane P0 and plane P1 of all its columns. So a shared INT4 read runs on the same
// ports, lanes and reduce as the steered read. A group is released as soon as its 128 columns of x are in the lane memories: reading starts
// after 32 words of x, not after all of x and the scan.
// Entry format as in bsf_planner.sv. Bit-exact target: model/golden/bitsieve_sf.py plan_dense(). FAULT: 1 = P0 read twice, no P1.
`timescale 1ns/1ps
module bsf_fixplan #(parameter int FAULT = 0) (
  input  logic clk, rst_n, start,
  input  logic [12:0] d_in,
  input  logic x_valid, output logic x_ready,    // x words of 4 columns on their way into the lanes
  output logic p_valid, input logic p_ready, output logic [31:0] p_word, output logic busy
);
  logic act; logic [10:0] nx; logic [5:0] g; logic [1:0] e;                          // words of x seen, group, entry of the group
  wire gl = (g == d_in[12:7] - 6'd1), el = (e == 2'd2);
  assign x_ready = act && (nx != d_in[12:2]); assign busy = act;
  assign p_valid = act && (nx[10:5] > g);
  wire [1:0] pl = (FAULT == 1) ? 2'd1 : e;
  assign p_word = (e == 2'd0) ? {2'd0, 6'd0, g, 8'd0, 2'd3, 8'd0} : {2'd1, g[4:0], 7'd0, 8'd128, pl, el, el && gl, 6'd0};
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin act <= 1'b0; nx <= '0; g <= '0; e <= '0; end
    else if (start) begin act <= 1'b1; nx <= '0; g <= '0; e <= '0; end
    else begin
      if (x_valid && x_ready) nx <= nx + 11'd1;
      if (p_valid && p_ready) begin e <= el ? 2'd0 : e + 2'd1; if (el) begin g <= g + 6'd1; if (gl) act <= 1'b0; end end
    end
  end
endmodule
