// Bench top: bs_dcheck alone (random descriptors against a C++ reference, cpp/dcheck.cpp)
`timescale 1ns/1ps
module dcheck_top (input logic clk, rst_n, go, input logic [255:0] desc, input logic [31:0] rq_base, rsc_base, win_bytes, input logic win_ok, nohs,
                   output logic done, output logic [1:0] code, output logic [13:0] y_end);
  bs_dcheck u (.clk, .rst_n, .go, .desc, .rq_base, .rsc_base, .win_bytes({1'b0, win_bytes}), .win_ok, .nohs, .done, .code, .y_end);
endmodule
