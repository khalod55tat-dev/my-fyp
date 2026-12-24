// Bench top: bs_shell with its simulation-only fault input brought out.
`timescale 1ns/1ps
module bench_top (
  input  logic clk, rst_n, input logic [3:0] inj, output logic irq,
  input  logic awvalid, output logic awready, input logic [16:0] awaddr, input logic wvalid, output logic wready, input logic [31:0] wdata, input logic [3:0] wstrb,
  output logic bvalid, input logic bready, output logic [1:0] bresp,
  input  logic arvalid, output logic arready, input logic [16:0] araddr, output logic rvalid, input logic rready, output logic [31:0] rdata, output logic [1:0] rresp,
  output logic [3:0] m_arvalid, input logic [3:0] m_arready, output logic [159:0] m_araddr, output logic [31:0] m_arlen,
  input  logic [3:0] m_rvalid, output logic [3:0] m_rready, input logic [511:0] m_rdata, input logic [3:0] m_rlast, input logic [7:0] m_rresp, input logic [3:0] m_rid
);
  bs_shell #(.DRAIN_LOG2(12)) u (.clk, .rst_n, .inj, .irq,
    .s_awvalid(awvalid), .s_awready(awready), .s_awaddr(awaddr), .s_wvalid(wvalid), .s_wready(wready), .s_wdata(wdata), .s_wstrb(wstrb),
    .s_bvalid(bvalid), .s_bready(bready), .s_bresp(bresp), .s_arvalid(arvalid), .s_arready(arready), .s_araddr(araddr),
    .s_rvalid(rvalid), .s_rready(rready), .s_rdata(rdata), .s_rresp(rresp),
    .m_arvalid, .m_arready, .m_araddr, .m_arlen, .m_rvalid, .m_rready, .m_rdata, .m_rlast, .m_rresp, .m_rid);
endmodule
