// One HP read port: up to OUT bursts in flight, data in request order (one ID), two-entry R buffer.
module bs_port #(parameter int OUT = 8)(
  input  logic         clk, rstn, clear,
  input  logic         req_v, input logic [31:0] req_a, input logic req_short, output logic req_r,  // short: 8 beats, else 16
  output logic         b_v, output logic [127:0] b_d, input logic b_r,
  output logic [3:0]   fault,                       // 1 response, 2 RLAST, 3 data nobody asked for
  output logic [39:0]  araddr, output logic [7:0] arlen, output logic arvalid, input logic arready,
  input  logic [127:0] rdata, input logic rvalid, rlast, input logic [1:0] rresp, output logic rready,
  output logic [31:0]  beats, bursts,
  output logic         waiting, idle                // bursts in flight but no data / nothing in flight
);
  localparam int CW = $clog2(OUT + 1), PW = $clog2(OUT);
  logic [CW-1:0] cnt, own;                          // requested and not finished / accepted by the slave
  logic [OUT-1:0] shortq;
  logic [PW-1:0] wp, rp;
  logic [3:0] beat;
  logic ar_v, ar_s, s_v, dead;
  logic [31:0] ar_a;
  logic [127:0] s_d;
  assign req_r   = (!ar_v || arready) && cnt != CW'(OUT) && !dead;
  assign arvalid = ar_v;
  assign araddr  = {8'd0, ar_a};
  assign arlen   = ar_s ? 8'd7 : 8'd15;
  assign rready  = !s_v && !dead;
  assign idle    = cnt == 0;
  assign waiting = own != 0 && !rvalid;
  wire add  = req_v && req_r;
  wire take = rvalid && rready && own != 0;
  wire last = beat == (shortq[rp] ? 4'd7 : 4'd15);
  wire good = take && rresp == 0 && rlast == last;
  wire fin  = good && last;
  function automatic logic [PW-1:0] inc(input logic [PW-1:0] p);
    inc = p == PW'(OUT - 1) ? '0 : p + 1'b1;
  endfunction
  always_ff @(posedge clk) begin
    if (add) begin ar_a <= req_a; ar_s <= req_short; shortq[wp] <= req_short; end
    if (good && b_v && !b_r) s_d <= rdata;
    if (!b_v || b_r) b_d <= s_v ? s_d : rdata;
    if (!rstn) begin
      ar_v <= 0; cnt <= 0; own <= 0; wp <= 0; rp <= 0; beat <= 0; b_v <= 0; s_v <= 0; dead <= 0; fault <= 0;
      beats <= 0; bursts <= 0;
    end else begin
      if (add) begin ar_v <= 1; wp <= inc(wp); end else if (arready) ar_v <= 0;
      cnt <= cnt + CW'(add) - CW'(fin);
      own <= own + CW'(ar_v && arready) - CW'(fin);
      if (good) begin beat <= last ? 4'd0 : beat + 1'b1; if (last) rp <= inc(rp); end
      if (!b_v || b_r) begin b_v <= s_v || good; s_v <= 0; end
      else if (good) s_v <= 1;
      if (clear) begin beats <= 0; bursts <= 0; end
      else begin
        if (good) beats <= beats + 1'b1;
        if (ar_v && arready) bursts <= bursts + 1'b1;
      end
      if (!dead) begin
        if (rvalid && own == 0) begin fault <= 3; dead <= 1; end
        else if (take && !good) begin fault <= rresp != 0 ? 4'd1 : 4'd2; dead <= 1; end
      end
    end
  end
endmodule
