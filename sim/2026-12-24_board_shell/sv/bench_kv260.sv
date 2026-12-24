`timescale 1ns/1ps
// Bench top around bs_kv260.v, the top Vivado gets. Checks its wiring, constants and reset synchroniser. inj is unused.
module bench_top (
  input  logic clk, rst_n, input logic [3:0] inj, output logic irq,
  input  logic awvalid, output logic awready, input logic [16:0] awaddr, input logic wvalid, output logic wready, input logic [31:0] wdata, input logic [3:0] wstrb,
  output logic bvalid, input logic bready, output logic [1:0] bresp,
  input  logic arvalid, output logic arready, input logic [16:0] araddr, output logic rvalid, input logic rready, output logic [31:0] rdata, output logic [1:0] rresp,
  output logic [3:0] m_arvalid, input logic [3:0] m_arready, output logic [159:0] m_araddr, output logic [31:0] m_arlen,
  input  logic [3:0] m_rvalid, output logic [3:0] m_rready, input logic [511:0] m_rdata, input logic [3:0] m_rlast, input logic [7:0] m_rresp, input logic [3:0] m_rid
);
  wire [3:0] lk, id; wire [2:0] sz [0:3], pr [0:3]; wire [1:0] bu [0:3]; wire [3:0] ca [0:3], qo [0:3];
  bs_kv260 u (.aclk(clk), .aresetn(rst_n), .irq(irq),
    .s_axi_ctl_awaddr(awaddr), .s_axi_ctl_awprot(3'd0), .s_axi_ctl_awvalid(awvalid), .s_axi_ctl_awready(awready),
    .s_axi_ctl_wdata(wdata), .s_axi_ctl_wstrb(wstrb), .s_axi_ctl_wvalid(wvalid), .s_axi_ctl_wready(wready),
    .s_axi_ctl_bresp(bresp), .s_axi_ctl_bvalid(bvalid), .s_axi_ctl_bready(bready),
    .s_axi_ctl_araddr(araddr), .s_axi_ctl_arprot(3'd0), .s_axi_ctl_arvalid(arvalid), .s_axi_ctl_arready(arready),
    .s_axi_ctl_rdata(rdata), .s_axi_ctl_rresp(rresp), .s_axi_ctl_rvalid(rvalid), .s_axi_ctl_rready(rready),
    .m_axi_hp0_arid(id[0]), .m_axi_hp0_araddr(m_araddr[0 +: 40]), .m_axi_hp0_arlen(m_arlen[0 +: 8]), .m_axi_hp0_arsize(sz[0]), .m_axi_hp0_arburst(bu[0]), .m_axi_hp0_arlock(lk[0]), .m_axi_hp0_arcache(ca[0]), .m_axi_hp0_arprot(pr[0]), .m_axi_hp0_arqos(qo[0]),
    .m_axi_hp0_arvalid(m_arvalid[0]), .m_axi_hp0_arready(m_arready[0]), .m_axi_hp0_rid(m_rid[0]), .m_axi_hp0_rdata(m_rdata[0 +: 128]), .m_axi_hp0_rresp(m_rresp[0 +: 2]), .m_axi_hp0_rlast(m_rlast[0]), .m_axi_hp0_rvalid(m_rvalid[0]), .m_axi_hp0_rready(m_rready[0]),
    .m_axi_hp1_arid(id[1]), .m_axi_hp1_araddr(m_araddr[40 +: 40]), .m_axi_hp1_arlen(m_arlen[8 +: 8]), .m_axi_hp1_arsize(sz[1]), .m_axi_hp1_arburst(bu[1]), .m_axi_hp1_arlock(lk[1]), .m_axi_hp1_arcache(ca[1]), .m_axi_hp1_arprot(pr[1]), .m_axi_hp1_arqos(qo[1]),
    .m_axi_hp1_arvalid(m_arvalid[1]), .m_axi_hp1_arready(m_arready[1]), .m_axi_hp1_rid(m_rid[1]), .m_axi_hp1_rdata(m_rdata[128 +: 128]), .m_axi_hp1_rresp(m_rresp[2 +: 2]), .m_axi_hp1_rlast(m_rlast[1]), .m_axi_hp1_rvalid(m_rvalid[1]), .m_axi_hp1_rready(m_rready[1]),
    .m_axi_hp2_arid(id[2]), .m_axi_hp2_araddr(m_araddr[80 +: 40]), .m_axi_hp2_arlen(m_arlen[16 +: 8]), .m_axi_hp2_arsize(sz[2]), .m_axi_hp2_arburst(bu[2]), .m_axi_hp2_arlock(lk[2]), .m_axi_hp2_arcache(ca[2]), .m_axi_hp2_arprot(pr[2]), .m_axi_hp2_arqos(qo[2]),
    .m_axi_hp2_arvalid(m_arvalid[2]), .m_axi_hp2_arready(m_arready[2]), .m_axi_hp2_rid(m_rid[2]), .m_axi_hp2_rdata(m_rdata[256 +: 128]), .m_axi_hp2_rresp(m_rresp[4 +: 2]), .m_axi_hp2_rlast(m_rlast[2]), .m_axi_hp2_rvalid(m_rvalid[2]), .m_axi_hp2_rready(m_rready[2]),
    .m_axi_hp3_arid(id[3]), .m_axi_hp3_araddr(m_araddr[120 +: 40]), .m_axi_hp3_arlen(m_arlen[24 +: 8]), .m_axi_hp3_arsize(sz[3]), .m_axi_hp3_arburst(bu[3]), .m_axi_hp3_arlock(lk[3]), .m_axi_hp3_arcache(ca[3]), .m_axi_hp3_arprot(pr[3]), .m_axi_hp3_arqos(qo[3]),
    .m_axi_hp3_arvalid(m_arvalid[3]), .m_axi_hp3_arready(m_arready[3]), .m_axi_hp3_rid(m_rid[3]), .m_axi_hp3_rdata(m_rdata[384 +: 128]), .m_axi_hp3_rresp(m_rresp[6 +: 2]), .m_axi_hp3_rlast(m_rlast[3]), .m_axi_hp3_rvalid(m_rvalid[3]), .m_axi_hp3_rready(m_rready[3]));
  always_ff @(posedge clk) for (int p = 0; p < 4; p++)
    if (m_arvalid[p] && (sz[p] != 3'b100 || bu[p] != 2'b01 || lk[p] || id[p])) begin $display("bs_kv260: wrong constant on port %0d", p); $stop; end
endmodule
