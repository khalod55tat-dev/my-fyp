// Same pins as the R2 wrapper. R3 keeps 8 read bursts per port and 8 writes in flight, so the interconnect must allow them.
module bitsieve_kv260 #(parameter integer K=1)(
  (* X_INTERFACE_INFO = "xilinx.com:signal:clock:1.0 clk CLK",
     X_INTERFACE_PARAMETER = "XIL_INTERFACENAME clk, ASSOCIATED_BUSIF S_CTRL:M0_AXI:M1_AXI:M2_AXI:M3_AXI, ASSOCIATED_RESET rstn" *)
  input wire clk,
  (* X_INTERFACE_INFO = "xilinx.com:signal:reset:1.0 rstn RST",
     X_INTERFACE_PARAMETER = "XIL_INTERFACENAME rstn, POLARITY ACTIVE_LOW" *)
  input wire rstn,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL AWADDR",
     X_INTERFACE_PARAMETER = "XIL_INTERFACENAME S_CTRL, PROTOCOL AXI4LITE, DATA_WIDTH 32, ADDR_WIDTH 12, READ_WRITE_MODE READ_WRITE" *)
  input wire [11:0] s_ctrl_awaddr,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL AWPROT" *)
  input wire [2:0] s_ctrl_awprot,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL AWVALID" *)
  input wire s_ctrl_awvalid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL AWREADY" *)
  output wire s_ctrl_awready,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL WDATA" *)
  input wire [31:0] s_ctrl_wdata,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL WSTRB" *)
  input wire [3:0] s_ctrl_wstrb,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL WVALID" *)
  input wire s_ctrl_wvalid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL WREADY" *)
  output wire s_ctrl_wready,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL BRESP" *)
  output wire [1:0] s_ctrl_bresp,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL BVALID" *)
  output wire s_ctrl_bvalid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL BREADY" *)
  input wire s_ctrl_bready,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL ARADDR" *)
  input wire [11:0] s_ctrl_araddr,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL ARPROT" *)
  input wire [2:0] s_ctrl_arprot,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL ARVALID" *)
  input wire s_ctrl_arvalid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL ARREADY" *)
  output wire s_ctrl_arready,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL RDATA" *)
  output wire [31:0] s_ctrl_rdata,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL RRESP" *)
  output wire [1:0] s_ctrl_rresp,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL RVALID" *)
  output wire s_ctrl_rvalid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 S_CTRL RREADY" *)
  input wire s_ctrl_rready,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI ARADDR",
     X_INTERFACE_PARAMETER = "XIL_INTERFACENAME M0_AXI, PROTOCOL AXI4, DATA_WIDTH 128, ADDR_WIDTH 40, ID_WIDTH 6, MAX_BURST_LENGTH 16, NUM_READ_OUTSTANDING 8, NUM_WRITE_OUTSTANDING 8, READ_WRITE_MODE READ_WRITE" *)
  output wire [39:0] m0_axi_araddr,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI ARLEN" *)
  output wire [7:0] m0_axi_arlen,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI ARSIZE" *)
  output wire [2:0] m0_axi_arsize,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI ARBURST" *)
  output wire [1:0] m0_axi_arburst,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI ARID" *)
  output wire [5:0] m0_axi_arid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI ARCACHE" *)
  output wire [3:0] m0_axi_arcache,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI ARPROT" *)
  output wire [2:0] m0_axi_arprot,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI ARLOCK" *)
  output wire m0_axi_arlock,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI ARQOS" *)
  output wire [3:0] m0_axi_arqos,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI ARVALID" *)
  output wire m0_axi_arvalid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI ARREADY" *)
  input wire m0_axi_arready,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI RDATA" *)
  input wire [127:0] m0_axi_rdata,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI RID" *)
  input wire [5:0] m0_axi_rid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI RRESP" *)
  input wire [1:0] m0_axi_rresp,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI RVALID" *)
  input wire m0_axi_rvalid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI RLAST" *)
  input wire m0_axi_rlast,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI RREADY" *)
  output wire m0_axi_rready,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI AWADDR" *)
  output wire [39:0] m0_axi_awaddr,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI AWLEN" *)
  output wire [7:0] m0_axi_awlen,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI AWSIZE" *)
  output wire [2:0] m0_axi_awsize,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI AWBURST" *)
  output wire [1:0] m0_axi_awburst,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI AWID" *)
  output wire [5:0] m0_axi_awid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI AWCACHE" *)
  output wire [3:0] m0_axi_awcache,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI AWPROT" *)
  output wire [2:0] m0_axi_awprot,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI AWLOCK" *)
  output wire m0_axi_awlock,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI AWQOS" *)
  output wire [3:0] m0_axi_awqos,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI AWVALID" *)
  output wire m0_axi_awvalid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI AWREADY" *)
  input wire m0_axi_awready,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI WDATA" *)
  output wire [127:0] m0_axi_wdata,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI WSTRB" *)
  output wire [15:0] m0_axi_wstrb,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI WVALID" *)
  output wire m0_axi_wvalid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI WLAST" *)
  output wire m0_axi_wlast,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI WREADY" *)
  input wire m0_axi_wready,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI BID" *)
  input wire [5:0] m0_axi_bid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI BRESP" *)
  input wire [1:0] m0_axi_bresp,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI BVALID" *)
  input wire m0_axi_bvalid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M0_AXI BREADY" *)
  output wire m0_axi_bready,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M1_AXI ARADDR",
     X_INTERFACE_PARAMETER = "XIL_INTERFACENAME M1_AXI, PROTOCOL AXI4, DATA_WIDTH 128, ADDR_WIDTH 40, ID_WIDTH 6, MAX_BURST_LENGTH 16, NUM_READ_OUTSTANDING 8, READ_WRITE_MODE READ_ONLY" *)
  output wire [39:0] m1_axi_araddr,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M1_AXI ARLEN" *)
  output wire [7:0] m1_axi_arlen,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M1_AXI ARSIZE" *)
  output wire [2:0] m1_axi_arsize,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M1_AXI ARBURST" *)
  output wire [1:0] m1_axi_arburst,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M1_AXI ARID" *)
  output wire [5:0] m1_axi_arid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M1_AXI ARCACHE" *)
  output wire [3:0] m1_axi_arcache,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M1_AXI ARPROT" *)
  output wire [2:0] m1_axi_arprot,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M1_AXI ARLOCK" *)
  output wire m1_axi_arlock,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M1_AXI ARQOS" *)
  output wire [3:0] m1_axi_arqos,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M1_AXI ARVALID" *)
  output wire m1_axi_arvalid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M1_AXI ARREADY" *)
  input wire m1_axi_arready,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M1_AXI RDATA" *)
  input wire [127:0] m1_axi_rdata,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M1_AXI RID" *)
  input wire [5:0] m1_axi_rid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M1_AXI RRESP" *)
  input wire [1:0] m1_axi_rresp,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M1_AXI RVALID" *)
  input wire m1_axi_rvalid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M1_AXI RLAST" *)
  input wire m1_axi_rlast,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M1_AXI RREADY" *)
  output wire m1_axi_rready,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M2_AXI ARADDR",
     X_INTERFACE_PARAMETER = "XIL_INTERFACENAME M2_AXI, PROTOCOL AXI4, DATA_WIDTH 128, ADDR_WIDTH 40, ID_WIDTH 6, MAX_BURST_LENGTH 16, NUM_READ_OUTSTANDING 8, READ_WRITE_MODE READ_ONLY" *)
  output wire [39:0] m2_axi_araddr,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M2_AXI ARLEN" *)
  output wire [7:0] m2_axi_arlen,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M2_AXI ARSIZE" *)
  output wire [2:0] m2_axi_arsize,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M2_AXI ARBURST" *)
  output wire [1:0] m2_axi_arburst,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M2_AXI ARID" *)
  output wire [5:0] m2_axi_arid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M2_AXI ARCACHE" *)
  output wire [3:0] m2_axi_arcache,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M2_AXI ARPROT" *)
  output wire [2:0] m2_axi_arprot,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M2_AXI ARLOCK" *)
  output wire m2_axi_arlock,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M2_AXI ARQOS" *)
  output wire [3:0] m2_axi_arqos,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M2_AXI ARVALID" *)
  output wire m2_axi_arvalid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M2_AXI ARREADY" *)
  input wire m2_axi_arready,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M2_AXI RDATA" *)
  input wire [127:0] m2_axi_rdata,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M2_AXI RID" *)
  input wire [5:0] m2_axi_rid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M2_AXI RRESP" *)
  input wire [1:0] m2_axi_rresp,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M2_AXI RVALID" *)
  input wire m2_axi_rvalid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M2_AXI RLAST" *)
  input wire m2_axi_rlast,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M2_AXI RREADY" *)
  output wire m2_axi_rready,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M3_AXI ARADDR",
     X_INTERFACE_PARAMETER = "XIL_INTERFACENAME M3_AXI, PROTOCOL AXI4, DATA_WIDTH 128, ADDR_WIDTH 40, ID_WIDTH 6, MAX_BURST_LENGTH 16, NUM_READ_OUTSTANDING 8, READ_WRITE_MODE READ_ONLY" *)
  output wire [39:0] m3_axi_araddr,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M3_AXI ARLEN" *)
  output wire [7:0] m3_axi_arlen,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M3_AXI ARSIZE" *)
  output wire [2:0] m3_axi_arsize,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M3_AXI ARBURST" *)
  output wire [1:0] m3_axi_arburst,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M3_AXI ARID" *)
  output wire [5:0] m3_axi_arid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M3_AXI ARCACHE" *)
  output wire [3:0] m3_axi_arcache,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M3_AXI ARPROT" *)
  output wire [2:0] m3_axi_arprot,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M3_AXI ARLOCK" *)
  output wire m3_axi_arlock,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M3_AXI ARQOS" *)
  output wire [3:0] m3_axi_arqos,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M3_AXI ARVALID" *)
  output wire m3_axi_arvalid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M3_AXI ARREADY" *)
  input wire m3_axi_arready,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M3_AXI RDATA" *)
  input wire [127:0] m3_axi_rdata,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M3_AXI RID" *)
  input wire [5:0] m3_axi_rid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M3_AXI RRESP" *)
  input wire [1:0] m3_axi_rresp,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M3_AXI RVALID" *)
  input wire m3_axi_rvalid,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M3_AXI RLAST" *)
  input wire m3_axi_rlast,
  (* X_INTERFACE_INFO = "xilinx.com:interface:aximm:1.0 M3_AXI RREADY" *)
  output wire m3_axi_rready
);
  wire [1:0] rr0 = (|m0_axi_rid) ? 2'b11 : m0_axi_rresp;
  assign m0_axi_arsize = 3'd4;
  assign m0_axi_arburst = 2'b01;
  assign m0_axi_arid = 6'd0;
  assign m0_axi_arcache = 4'b0011;
  assign m0_axi_arprot = 3'b010;
  assign m0_axi_arlock = 1'b0;
  assign m0_axi_arqos = 4'd0;
  assign m0_axi_awsize = 3'd4;
  assign m0_axi_awburst = 2'b01;
  assign m0_axi_awid = 6'd0;
  assign m0_axi_awcache = 4'b0011;
  assign m0_axi_awprot = 3'b010;
  assign m0_axi_awlock = 1'b0;
  assign m0_axi_awqos = 4'd0;
  wire [1:0] rr1 = (|m1_axi_rid) ? 2'b11 : m1_axi_rresp;
  assign m1_axi_arsize = 3'd4;
  assign m1_axi_arburst = 2'b01;
  assign m1_axi_arid = 6'd0;
  assign m1_axi_arcache = 4'b0011;
  assign m1_axi_arprot = 3'b010;
  assign m1_axi_arlock = 1'b0;
  assign m1_axi_arqos = 4'd0;
  wire [1:0] rr2 = (|m2_axi_rid) ? 2'b11 : m2_axi_rresp;
  assign m2_axi_arsize = 3'd4;
  assign m2_axi_arburst = 2'b01;
  assign m2_axi_arid = 6'd0;
  assign m2_axi_arcache = 4'b0011;
  assign m2_axi_arprot = 3'b010;
  assign m2_axi_arlock = 1'b0;
  assign m2_axi_arqos = 4'd0;
  wire [1:0] rr3 = (|m3_axi_rid) ? 2'b11 : m3_axi_rresp;
  assign m3_axi_arsize = 3'd4;
  assign m3_axi_arburst = 2'b01;
  assign m3_axi_arid = 6'd0;
  assign m3_axi_arcache = 4'b0011;
  assign m3_axi_arprot = 3'b010;
  assign m3_axi_arlock = 1'b0;
  assign m3_axi_arqos = 4'd0;
  assign m0_axi_awlen = 8'd7;
  assign m0_axi_wstrb = 16'hffff;
  bs_core #(.K(K)) core(
    .clk(clk),
    .rstn(rstn),
    .ax_awaddr(s_ctrl_awaddr),
    .ax_awvalid(s_ctrl_awvalid),
    .ax_awready(s_ctrl_awready),
    .ax_wdata(s_ctrl_wdata),
    .ax_wstrb(s_ctrl_wstrb),
    .ax_wvalid(s_ctrl_wvalid),
    .ax_wready(s_ctrl_wready),
    .ax_bresp(s_ctrl_bresp),
    .ax_bvalid(s_ctrl_bvalid),
    .ax_bready(s_ctrl_bready),
    .ax_araddr(s_ctrl_araddr),
    .ax_arvalid(s_ctrl_arvalid),
    .ax_arready(s_ctrl_arready),
    .ax_rdata(s_ctrl_rdata),
    .ax_rresp(s_ctrl_rresp),
    .ax_rvalid(s_ctrl_rvalid),
    .ax_rready(s_ctrl_rready),
    .araddr({m3_axi_araddr, m2_axi_araddr, m1_axi_araddr, m0_axi_araddr}),
    .arlen({m3_axi_arlen, m2_axi_arlen, m1_axi_arlen, m0_axi_arlen}),
    .arvalid({m3_axi_arvalid, m2_axi_arvalid, m1_axi_arvalid, m0_axi_arvalid}),
    .arready({m3_axi_arready, m2_axi_arready, m1_axi_arready, m0_axi_arready}),
    .rdata({m3_axi_rdata, m2_axi_rdata, m1_axi_rdata, m0_axi_rdata}),
    .rvalid({m3_axi_rvalid, m2_axi_rvalid, m1_axi_rvalid, m0_axi_rvalid}),
    .rlast({m3_axi_rlast, m2_axi_rlast, m1_axi_rlast, m0_axi_rlast}),
    .rresp({rr3, rr2, rr1, rr0}),
    .rready({m3_axi_rready, m2_axi_rready, m1_axi_rready, m0_axi_rready}),
    .awaddr(m0_axi_awaddr),
    .awvalid(m0_axi_awvalid),
    .awready(m0_axi_awready),
    .wdata(m0_axi_wdata),
    .wvalid(m0_axi_wvalid),
    .wlast(m0_axi_wlast),
    .wready(m0_axi_wready),
    .bvalid(m0_axi_bvalid),
    .bready(m0_axi_bready),
    .bresp((|m0_axi_bid) ? 2'b11 : m0_axi_bresp),
    .trace_en(),
    .trace_idx(),
    .trace_value()
  );
endmodule
