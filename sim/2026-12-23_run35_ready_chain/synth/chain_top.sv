// chain_top.sv -- Run 35 Yosys wrapper: bs_reduce -> bs_gumbel -> bs_topk, the LM-head pass-1 stream of bs_core
// (A3 §6.6), so that the longest path through the ready chain is measured across the three blocks.
module chain_top (
  input  logic clk, rst_n, start, units_ok, o_ready, seed_load, gumbel_en,
  input  logic [15:0] n_tiles, o_base, input logic [5:0] n_units, input logic [3:0] dd_valid, input logic [47:0] dd_tau,
  input  logic [575:0] rr_data, input logic [3:0] log2k, input logic [17:0] n_rows, input logic [63:0] gseed,
  input  logic [13:0] tok, input logic [17:0] gscale, input logic [4:0] gsh,
  output logic rr_en, rr_par, rr_clr, o_valid, done, rk_ok, output logic [7:0] rr_addr,
  output logic [15:0] o_addr, tiles_done, output logic [63:0] o_data
);
  logic y_valid, y_ready, k_valid, k_ready; logic [15:0] y_tau, k_tau; logic [9:0] y_row, k_row; logic [143:0] y_data, k_data;
  bs_reduce u_r (.clk, .rst_n, .start, .n_tiles, .n_units, .units_ok, .dd_valid, .dd_tau, .rr_en, .rr_par, .rr_addr,
    .rr_data, .rr_clr, .y_valid, .y_ready, .y_tau, .y_row, .y_data, .tiles_done, .done);
  bs_gumbel u_g (.clk, .rst_n, .gseed, .seed_load, .rk_ok, .gumbel_en, .tok, .gscale, .gsh, .y_valid, .y_ready, .y_tau,
    .y_row, .y_data, .k_valid, .k_ready, .k_tau, .k_row, .k_data, .rk_o());
  bs_topk u_t (.clk, .rst_n, .start, .log2k, .n_rows, .n_tiles, .o_base, .y_valid(k_valid), .y_ready(k_ready), .y_tau(k_tau),
    .y_row(k_row), .y_data(k_data), .o_valid, .o_ready, .o_addr, .o_data, .busy(), .done(), .st_cand(), .st_ins(),
    .st_stall(), .st_cyc());
endmodule
