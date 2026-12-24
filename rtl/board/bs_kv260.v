// bs_kv260.v -- top of the PL design for the Kria KV260 (24 Dec 2026). Plain Verilog so that Vivado IP Integrator can add
// it as a module reference; fpga/kv260_bd.tcl builds the block design around it.
//   s_axi_ctl    AXI4-Lite, 32 b      from the PS M_AXI_HPM0_FPD
//   m_axi_hp0..3 AXI4 read-only, 128 b, one per PS S_AXI_HP0..3_FPD port
//   irq          level, high while a finished job waits for its ACK
// One clock for everything (target 250 MHz). aresetn is asserted asynchronously and released synchronously here.
`timescale 1ns/1ps
module bs_kv260 #(
  parameter TOPK   = 1,                     // 0: no LM-head unit (first timing run, smaller)
  parameter REFINE = 1                      // 0: no refine pass (needs TOPK = 1)
) (
  (* X_INTERFACE_INFO = "xilinx.com:signal:clock:1.0 aclk CLK" *)
  (* X_INTERFACE_PARAMETER = "ASSOCIATED_BUSIF s_axi_ctl:m_axi_hp0:m_axi_hp1:m_axi_hp2:m_axi_hp3, ASSOCIATED_RESET aresetn" *)
  input  wire         aclk,
  (* X_INTERFACE_INFO = "xilinx.com:signal:reset:1.0 aresetn RST" *)
  (* X_INTERFACE_PARAMETER = "POLARITY ACTIVE_LOW" *)
  input  wire         aresetn,
  (* X_INTERFACE_INFO = "xilinx.com:signal:interrupt:1.0 irq INTERRUPT" *)
  (* X_INTERFACE_PARAMETER = "SENSITIVITY LEVEL_HIGH" *)
  output wire         irq,

  input  wire [16:0]  s_axi_ctl_awaddr,
  input  wire [2:0]   s_axi_ctl_awprot,
  input  wire         s_axi_ctl_awvalid,
  output wire         s_axi_ctl_awready,
  input  wire [31:0]  s_axi_ctl_wdata,
  input  wire [3:0]   s_axi_ctl_wstrb,
  input  wire         s_axi_ctl_wvalid,
  output wire         s_axi_ctl_wready,
  output wire [1:0]   s_axi_ctl_bresp,
  output wire         s_axi_ctl_bvalid,
  input  wire         s_axi_ctl_bready,
  input  wire [16:0]  s_axi_ctl_araddr,
  input  wire [2:0]   s_axi_ctl_arprot,
  input  wire         s_axi_ctl_arvalid,
  output wire         s_axi_ctl_arready,
  output wire [31:0]  s_axi_ctl_rdata,
  output wire [1:0]   s_axi_ctl_rresp,
  output wire         s_axi_ctl_rvalid,
  input  wire         s_axi_ctl_rready,

  (* X_INTERFACE_PARAMETER = "PROTOCOL AXI4, DATA_WIDTH 128, ADDR_WIDTH 40, ID_WIDTH 1, READ_WRITE_MODE READ_ONLY, SUPPORTS_NARROW_BURST 0, NUM_READ_OUTSTANDING 16, MAX_BURST_LENGTH 16" *)
  output wire [0:0]    m_axi_hp0_arid,
  output wire [39:0]   m_axi_hp0_araddr,
  output wire [7:0]    m_axi_hp0_arlen,
  output wire [2:0]    m_axi_hp0_arsize,
  output wire [1:0]    m_axi_hp0_arburst,
  output wire          m_axi_hp0_arlock,
  output wire [3:0]    m_axi_hp0_arcache,
  output wire [2:0]    m_axi_hp0_arprot,
  output wire [3:0]    m_axi_hp0_arqos,
  output wire          m_axi_hp0_arvalid,
  input  wire          m_axi_hp0_arready,
  input  wire [0:0]    m_axi_hp0_rid,
  input  wire [127:0]  m_axi_hp0_rdata,
  input  wire [1:0]    m_axi_hp0_rresp,
  input  wire          m_axi_hp0_rlast,
  input  wire          m_axi_hp0_rvalid,
  output wire          m_axi_hp0_rready,

  (* X_INTERFACE_PARAMETER = "PROTOCOL AXI4, DATA_WIDTH 128, ADDR_WIDTH 40, ID_WIDTH 1, READ_WRITE_MODE READ_ONLY, SUPPORTS_NARROW_BURST 0, NUM_READ_OUTSTANDING 16, MAX_BURST_LENGTH 16" *)
  output wire [0:0]    m_axi_hp1_arid,
  output wire [39:0]   m_axi_hp1_araddr,
  output wire [7:0]    m_axi_hp1_arlen,
  output wire [2:0]    m_axi_hp1_arsize,
  output wire [1:0]    m_axi_hp1_arburst,
  output wire          m_axi_hp1_arlock,
  output wire [3:0]    m_axi_hp1_arcache,
  output wire [2:0]    m_axi_hp1_arprot,
  output wire [3:0]    m_axi_hp1_arqos,
  output wire          m_axi_hp1_arvalid,
  input  wire          m_axi_hp1_arready,
  input  wire [0:0]    m_axi_hp1_rid,
  input  wire [127:0]  m_axi_hp1_rdata,
  input  wire [1:0]    m_axi_hp1_rresp,
  input  wire          m_axi_hp1_rlast,
  input  wire          m_axi_hp1_rvalid,
  output wire          m_axi_hp1_rready,

  (* X_INTERFACE_PARAMETER = "PROTOCOL AXI4, DATA_WIDTH 128, ADDR_WIDTH 40, ID_WIDTH 1, READ_WRITE_MODE READ_ONLY, SUPPORTS_NARROW_BURST 0, NUM_READ_OUTSTANDING 16, MAX_BURST_LENGTH 16" *)
  output wire [0:0]    m_axi_hp2_arid,
  output wire [39:0]   m_axi_hp2_araddr,
  output wire [7:0]    m_axi_hp2_arlen,
  output wire [2:0]    m_axi_hp2_arsize,
  output wire [1:0]    m_axi_hp2_arburst,
  output wire          m_axi_hp2_arlock,
  output wire [3:0]    m_axi_hp2_arcache,
  output wire [2:0]    m_axi_hp2_arprot,
  output wire [3:0]    m_axi_hp2_arqos,
  output wire          m_axi_hp2_arvalid,
  input  wire          m_axi_hp2_arready,
  input  wire [0:0]    m_axi_hp2_rid,
  input  wire [127:0]  m_axi_hp2_rdata,
  input  wire [1:0]    m_axi_hp2_rresp,
  input  wire          m_axi_hp2_rlast,
  input  wire          m_axi_hp2_rvalid,
  output wire          m_axi_hp2_rready,

  (* X_INTERFACE_PARAMETER = "PROTOCOL AXI4, DATA_WIDTH 128, ADDR_WIDTH 40, ID_WIDTH 1, READ_WRITE_MODE READ_ONLY, SUPPORTS_NARROW_BURST 0, NUM_READ_OUTSTANDING 16, MAX_BURST_LENGTH 16" *)
  output wire [0:0]    m_axi_hp3_arid,
  output wire [39:0]   m_axi_hp3_araddr,
  output wire [7:0]    m_axi_hp3_arlen,
  output wire [2:0]    m_axi_hp3_arsize,
  output wire [1:0]    m_axi_hp3_arburst,
  output wire          m_axi_hp3_arlock,
  output wire [3:0]    m_axi_hp3_arcache,
  output wire [2:0]    m_axi_hp3_arprot,
  output wire [3:0]    m_axi_hp3_arqos,
  output wire          m_axi_hp3_arvalid,
  input  wire          m_axi_hp3_arready,
  input  wire [0:0]    m_axi_hp3_rid,
  input  wire [127:0]  m_axi_hp3_rdata,
  input  wire [1:0]    m_axi_hp3_rresp,
  input  wire          m_axi_hp3_rlast,
  input  wire          m_axi_hp3_rvalid,
  output wire          m_axi_hp3_rready
);
  // reset: asynchronous assert, synchronous release
  (* ASYNC_REG = "TRUE" *) reg [2:0] rs;
  /* verilator lint_off SYNCASYNCNET */
  always @(posedge aclk or negedge aresetn) if (!aresetn) rs <= 3'b000; else rs <= {rs[1:0], 1'b1};
  /* verilator lint_on SYNCASYNCNET */
  wire rst_n = rs[2];

  wire [159:0] araddr;
  assign m_axi_hp0_arid = 1'b0;  assign m_axi_hp0_arsize = 3'b100;  assign m_axi_hp0_arburst = 2'b01;  assign m_axi_hp0_arlock = 1'b0;
  assign m_axi_hp0_arcache = 4'b0011;  assign m_axi_hp0_arprot = 3'b010;  assign m_axi_hp0_arqos = 4'd0;
  assign m_axi_hp0_araddr = araddr[39:0];
  assign m_axi_hp1_arid = 1'b0;  assign m_axi_hp1_arsize = 3'b100;  assign m_axi_hp1_arburst = 2'b01;  assign m_axi_hp1_arlock = 1'b0;
  assign m_axi_hp1_arcache = 4'b0011;  assign m_axi_hp1_arprot = 3'b010;  assign m_axi_hp1_arqos = 4'd0;
  assign m_axi_hp1_araddr = araddr[79:40];
  assign m_axi_hp2_arid = 1'b0;  assign m_axi_hp2_arsize = 3'b100;  assign m_axi_hp2_arburst = 2'b01;  assign m_axi_hp2_arlock = 1'b0;
  assign m_axi_hp2_arcache = 4'b0011;  assign m_axi_hp2_arprot = 3'b010;  assign m_axi_hp2_arqos = 4'd0;
  assign m_axi_hp2_araddr = araddr[119:80];
  assign m_axi_hp3_arid = 1'b0;  assign m_axi_hp3_arsize = 3'b100;  assign m_axi_hp3_arburst = 2'b01;  assign m_axi_hp3_arlock = 1'b0;
  assign m_axi_hp3_arcache = 4'b0011;  assign m_axi_hp3_arprot = 3'b010;  assign m_axi_hp3_arqos = 4'd0;
  assign m_axi_hp3_araddr = araddr[159:120];
  bs_shell #(.S(4), .AW(40), .OUT(16), .TOPK(TOPK), .REFINE(REFINE)) u_shell (
    .clk(aclk), .rst_n(rst_n), .irq(irq), .inj(4'd0),
    .s_awvalid(s_axi_ctl_awvalid), .s_awready(s_axi_ctl_awready), .s_awaddr(s_axi_ctl_awaddr),
    .s_wvalid(s_axi_ctl_wvalid), .s_wready(s_axi_ctl_wready), .s_wdata(s_axi_ctl_wdata), .s_wstrb(s_axi_ctl_wstrb),
    .s_bvalid(s_axi_ctl_bvalid), .s_bready(s_axi_ctl_bready), .s_bresp(s_axi_ctl_bresp),
    .s_arvalid(s_axi_ctl_arvalid), .s_arready(s_axi_ctl_arready), .s_araddr(s_axi_ctl_araddr),
    .s_rvalid(s_axi_ctl_rvalid), .s_rready(s_axi_ctl_rready), .s_rdata(s_axi_ctl_rdata), .s_rresp(s_axi_ctl_rresp),
    .m_arvalid({m_axi_hp3_arvalid, m_axi_hp2_arvalid, m_axi_hp1_arvalid, m_axi_hp0_arvalid}),
    .m_arready({m_axi_hp3_arready, m_axi_hp2_arready, m_axi_hp1_arready, m_axi_hp0_arready}),
    .m_araddr(araddr),
    .m_arlen({m_axi_hp3_arlen, m_axi_hp2_arlen, m_axi_hp1_arlen, m_axi_hp0_arlen}),
    .m_rvalid({m_axi_hp3_rvalid, m_axi_hp2_rvalid, m_axi_hp1_rvalid, m_axi_hp0_rvalid}),
    .m_rready({m_axi_hp3_rready, m_axi_hp2_rready, m_axi_hp1_rready, m_axi_hp0_rready}),
    .m_rdata({m_axi_hp3_rdata, m_axi_hp2_rdata, m_axi_hp1_rdata, m_axi_hp0_rdata}),
    .m_rlast({m_axi_hp3_rlast, m_axi_hp2_rlast, m_axi_hp1_rlast, m_axi_hp0_rlast}),
    .m_rresp({m_axi_hp3_rresp, m_axi_hp2_rresp, m_axi_hp1_rresp, m_axi_hp0_rresp}),
    .m_rid({m_axi_hp3_rid, m_axi_hp2_rid, m_axi_hp1_rid, m_axi_hp0_rid})
  );
endmodule
