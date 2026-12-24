// bs_guard.sv -- AXI4 read guard for one HP port (KV260 board layer, 24 Dec 2026).
//
//   bs_core (AR / R of one slice) <--> bs_guard <--> S_AXI_HPx_FPD (through the block design's interconnect)
//
// What it adds between the core and the bus:
//   * address check BEFORE the bus sees the read: 16-B aligned, <= 16 beats, no 4 KB crossing, end inside the image
//     (offset + length <= win_bytes). An illegal read is dropped and reported (bad_addr); it never reaches the PS.
//   * relocation: the engine works with byte offsets into the image (A3 §5, §7.1); the guard adds the physical base
//     (4 KB aligned, 40 b), so the image and its descriptors do not change when Linux hands out another buffer.
//   * protocol check on every returned beat: RID = 0, RLAST exactly on the last beat of the oldest read, no beat without
//     an outstanding read (bad_proto). bs_router checks RLAST for engine reads only; this covers bs_refine and STREAM too.
//   * register slices: AR 2 stages, R 2-entry FIFO, every ready is a function of registers only, so no combinational
//     path crosses from the PS into the engine. Cost: 2 cycles per read address, 1 per beat; full beat rate.
//   * drain mode: after a fault the reads already on the bus are completed and thrown away. An AR that was offered stays
//     offered until it is accepted (AXI rule), the core sees nothing more.
// The idea (window check before the handshake, independent read accounting) comes from bs_projection.sv of Khalid's
// BitSieve-FPGA-LLM-Decoding repository; this is a separate per-port block with reads of any length 1..16 beats
// (the LM-head refine pass uses single-beat scale reads), register slices and a drain mode.
`timescale 1ns/1ps
module bs_guard #(
  parameter int AW  = 40,
  parameter int OUT = 16                       // most reads outstanding (power of two; = bs_core OUT)
) (
  input  logic          clk,
  input  logic          rst_n,
  input  logic          open,                  // the core may issue reads (job running)
  input  logic          drain,                 // finish and discard what is on the bus, take nothing new
  input  logic          clr,                   // new job: clear the flags and the peak
  input  logic [AW-1:12] base,                 // physical address of the image / 4 KB
  input  logic [32:0]   win_bytes,             // image size
  // core side
  input  logic          c_arvalid,
  output logic          c_arready,
  input  logic [AW-1:0] c_araddr,
  input  logic [7:0]    c_arlen,
  output logic          c_rvalid,
  input  logic          c_rready,
  output logic [127:0]  c_rdata,
  output logic          c_rlast,
  output logic [1:0]    c_rresp,
  // bus side
  output logic          m_arvalid,
  input  logic          m_arready,
  output logic [AW-1:0] m_araddr,
  output logic [7:0]    m_arlen,
  input  logic          m_rvalid,
  output logic          m_rready,
  input  logic [127:0]  m_rdata,
  input  logic          m_rlast,
  input  logic [1:0]    m_rresp,
  input  logic          m_rid,
  // status
  output logic          idle,                  // nothing offered, nothing outstanding, nothing buffered
  output logic          ev_ar,                 // a read address was accepted by the bus
  output logic          ev_rb,                 // a beat was accepted from the bus
  output logic          bad_addr,              // sticky until clr
  output logic          bad_resp,              // sticky: RRESP != OKAY
  output logic          bad_proto,             // sticky, never cleared by clr (only by reset): the port cannot be trusted
  output logic [7:0]    peak,                  // most reads outstanding in this job
  input  logic [3:0]    inj                    // simulation only: 1 window check off, 3 RLAST check off, 6 stray beats ignored
);
  localparam int QW = $clog2(OUT);
  // ---------------- AR: stage A (address + end registered) -> check -> stage B (on the bus)
  logic          a_v, a_ok;
  logic [AW-1:0] a_ad;
  logic [AW:0]   a_end;
  logic [7:0]    a_ln;
  assign c_arready = open && !drain && !a_v;   // one address every 2nd cycle: a 16-beat read needs one every 16th
  assign a_ok = (a_ad[3:0] == 4'd0) && (a_ln[7:4] == 4'd0) && (({1'b0, a_ad[11:4]} + {5'd0, a_ln[3:0]}) <= 9'd255) &&
                ((a_end <= (AW+1)'(win_bytes)) || (inj == 4'd1));
  wire b_free = !m_arvalid || m_arready;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin a_v <= 1'b0; m_arvalid <= 1'b0; bad_addr <= 1'b0; end
    else begin
      if (clr) bad_addr <= 1'b0;
      if (m_arready) m_arvalid <= 1'b0;
      if (drain) a_v <= 1'b0;                  // not offered to the bus yet: drop it
      else if (c_arvalid && c_arready) a_v <= 1'b1;
      else if (a_v && !a_ok) begin a_v <= 1'b0; bad_addr <= 1'b1; end
      else if (a_v && b_free) begin a_v <= 1'b0; m_arvalid <= 1'b1; end
    end
  always_ff @(posedge clk) begin
    if (c_arvalid && c_arready) begin
      a_ad <= c_araddr; a_ln <= c_arlen;
      a_end <= {1'b0, c_araddr} + (AW+1)'({c_arlen, 4'd0}) + (AW+1)'(16);
    end
    if (a_v && b_free) begin m_araddr <= {a_ad[AW-1:12] + base, a_ad[11:0]}; m_arlen <= a_ln; end
  end
  assign ev_ar = m_arvalid && m_arready;

  // ---------------- reads on the bus: length FIFO, beat index, outstanding count
  logic [3:0]    lq [0:OUT-1];
  logic [QW-1:0] lw, lr;
  logic [QW:0]   osc;
  logic [3:0]    bi;
  always_ff @(posedge clk) if (ev_ar) lq[lw] <= m_arlen[3:0];
  logic [1:0] fn;                              // R FIFO fill
  assign m_rready = (osc != '0) && (drain || (fn != 2'd2));
  assign ev_rb    = m_rvalid && m_rready;
  wire   x_last   = (bi == lq[lr]);
  wire   beat_bad = (m_rid != 1'b0) || ((m_rlast != x_last) && (inj != 4'd3));
  wire   stray    = m_rvalid && (osc == '0) && (inj != 4'd6);
  wire   rd_end   = ev_rb && m_rlast;
  wire [QW:0] osc_n = osc + (QW+1)'(ev_ar) - (QW+1)'(rd_end);
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin lw <= '0; lr <= '0; osc <= '0; bi <= '0; peak <= '0; bad_proto <= 1'b0; bad_resp <= 1'b0; end
    else begin
      if (ev_ar) lw <= lw + QW'(1);
      if (rd_end) lr <= lr + QW'(1);
      if (ev_rb) bi <= m_rlast ? 4'd0 : bi + 4'd1;
      osc <= osc_n;
      if (clr) begin peak <= '0; bad_resp <= 1'b0; end
      else begin
        if (8'(osc_n) > peak) peak <= 8'(osc_n);
        if (ev_rb && m_rresp != 2'b00) bad_resp <= 1'b1;
      end
      if ((ev_rb && beat_bad) || stray) bad_proto <= 1'b1;
    end

  // ---------------- R: 2-entry FIFO towards the core
  logic [130:0] fd [0:1];
  logic         fw, fr;
  wire push = ev_rb && !drain;
  wire pop  = c_rvalid && c_rready;
  always_ff @(posedge clk) if (push) fd[fw] <= {m_rresp, m_rlast, m_rdata};
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin fn <= '0; fw <= 1'b0; fr <= 1'b0; end
    else if (drain) begin fn <= '0; fw <= 1'b0; fr <= 1'b0; end
    else begin
      if (push) fw <= ~fw;
      if (pop) fr <= ~fr;
      fn <= fn + 2'(push) - 2'(pop);
    end
  assign c_rvalid = (fn != 2'd0) && !drain;
  assign {c_rresp, c_rlast, c_rdata} = fd[fr];
  assign idle = !a_v && !m_arvalid && (osc == '0) && (fn == 2'd0);
endmodule
