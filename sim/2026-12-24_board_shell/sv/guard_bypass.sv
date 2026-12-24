// Measurement only: bs_guard replaced by wires, to see what the guards cost in cycles (build.sh bypass). Counters and flags
// that the shell needs are kept, nothing is checked. Never used in a design.
`timescale 1ns/1ps
module bs_guard #(parameter int AW = 40, parameter int OUT = 16) (
  input logic clk, rst_n, open, drain, clr, input logic [AW-1:12] base, input logic [32:0] win_bytes,
  input logic c_arvalid, output logic c_arready, input logic [AW-1:0] c_araddr, input logic [7:0] c_arlen,
  output logic c_rvalid, input logic c_rready, output logic [127:0] c_rdata, output logic c_rlast, output logic [1:0] c_rresp,
  output logic m_arvalid, input logic m_arready, output logic [AW-1:0] m_araddr, output logic [7:0] m_arlen,
  input logic m_rvalid, output logic m_rready, input logic [127:0] m_rdata, input logic m_rlast, input logic [1:0] m_rresp, input logic m_rid,
  output logic idle, ev_ar, ev_rb, bad_addr, bad_resp, bad_proto, output logic [7:0] peak, input logic [3:0] inj);
  assign m_arvalid = c_arvalid; assign c_arready = m_arready; assign m_araddr = {c_araddr[AW-1:12] + base, c_araddr[11:0]}; assign m_arlen = c_arlen;
  assign c_rvalid = m_rvalid; assign m_rready = c_rready; assign c_rdata = m_rdata; assign c_rlast = m_rlast; assign c_rresp = m_rresp;
  assign ev_ar = m_arvalid && m_arready; assign ev_rb = m_rvalid && m_rready; assign bad_addr = 1'b0; assign bad_resp = 1'b0; assign bad_proto = 1'b0;
  logic [7:0] o; assign idle = (o == 8'd0) && !c_arvalid;
  wire [7:0] n = o + 8'(ev_ar) - 8'(ev_rb && m_rlast);
  always_ff @(posedge clk or negedge rst_n) if (!rst_n) begin o <= '0; peak <= '0; end else begin o <= n; if (clr) peak <= '0; else if (n > peak) peak <= n; end
endmodule
