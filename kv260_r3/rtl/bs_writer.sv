// Joins the four slices while their last groups drain, packs y as signed 37-bit numbers in the native row
// order and writes them in 128-byte bursts, several write responses in flight.
module bs_writer #(parameter int K = 1)(
  input  logic          clk, rstn, go, two, input logic [31:0] base,
  input  logic          ready_all,                  // all four slices hold only their last group
  output logic          e_v, e_end, output logic [7:0] e_a,
  input  logic          e_dv, input logic [16*K*37-1:0] e_d,        // slice, j, lane
  output logic          started, done, bad,
  output logic [39:0]   awaddr, output logic awvalid, input logic awready,
  output logic [127:0]  wdata, output logic wvalid, wlast, input logic wready,
  input  logic [1:0]    bresp, input logic bvalid, output logic bready
);
  localparam int LK = $clog2(K);
  // ---- step the drains; a credit keeps the result queue from overflowing
  logic run, tile, active; logic [9:0] step; logic [5:0] credit;
  wire pop;
  wire [9:0] last_step = 10'(256 * K - 1);
  assign e_v = run && credit != 0;
  assign e_a = 8'(step >> LK);
  assign e_end = e_v && step == last_step;
  // ---- 4 slices -> 1, one lane at a time
  logic [LK:0] ek; logic c1, c2, c3; logic [36:0] s1 [0:15]; logic [36:0] s2 [0:7]; logic [147:0] vec;
  always_ff @(posedge clk) begin
    for (int j = 0; j < 4; j++) begin
      for (int s = 0; s < 4; s++) s1[4*j+s] <= e_d[37*(4*K*s + K*j + {29'd0, ek})+:37];
      s2[2*j] <= s1[4*j] + s1[4*j+1]; s2[2*j+1] <= s1[4*j+2] + s1[4*j+3];
      vec[37*j+:37] <= s2[2*j] + s2[2*j+1];
    end
  end
  (* ram_style = "distributed" *) logic [147:0] vq [0:31]; logic [4:0] vw, vr; logic [5:0] vn;
  // ---- 148 -> 128 bit packer
  logic [275:0] acc; logic [8:0] n;
  (* ram_style = "distributed" *) logic [127:0] oq [0:15]; logic [3:0] ow, orp; logic [4:0] on;
  wire full_o = on >= 5'd14;
  wire push = n >= 9'd128 && !full_o;
  wire [8:0] n1 = push ? n - 9'd128 : n;
  wire [275:0] acc1 = push ? acc >> 128 : acc;
  assign pop = vn != 0 && n1 < 9'd128;
  wire [147:0] vhead = vq[vr];
  always_ff @(posedge clk) begin
    if (c3) vq[vw] <= vec;
    if (push) oq[ow] <= acc[127:0];
    if (!rstn || go) begin
      ek <= 0; c1 <= 0; c2 <= 0; c3 <= 0; vw <= 0; vr <= 0; vn <= 0; acc <= '0; n <= 0; ow <= 0; credit <= 6'd32;
    end else begin
      if (e_dv) ek <= ek == (LK+1)'(K - 1) ? '0 : ek + 1'b1;
      c1 <= e_dv; c2 <= c1; c3 <= c2;
      if (c3) vw <= vw + 1'b1;
      if (pop) vr <= vr + 1'b1;
      vn <= vn + 6'(c3) - 6'(pop);
      credit <= credit - 6'(e_v) + 6'(pop);
      if (push) ow <= ow + 1'b1;
      n <= n1 + (pop ? 9'd148 : 9'd0);
      acc <= acc1 | (pop ? 276'(vhead) << {n1[6:2], 2'b00} : 276'd0);
    end
  end
  // ---- AXI writes: 37*K bursts of 8 beats per tile
  logic [8:0] aw_left, b_left, w_ok; logic [31:0] addr; logic [2:0] wb;
  wire w_load = (!wvalid || wready) && on != 0 && (w_ok != 0);
  wire burst_end = w_load && wb == 7;
  assign awvalid = aw_left != 0; assign awaddr = {8'd0, addr}; assign bready = 1'b1;
  wire aw_fire = awvalid && awready;
  wire start = active && !run && ready_all;
  assign started = start;
  always_ff @(posedge clk) begin
    if (w_load) begin wdata <= oq[orp]; wlast <= wb == 7; end
    if (!rstn) begin
      run <= 0; tile <= 0; active <= 0; step <= 0; aw_left <= 0; b_left <= 0; w_ok <= 0; wvalid <= 0; wb <= 0; orp <= 0; on <= 0;
      done <= 0; bad <= 0; addr <= 0;
    end else begin
      done <= 0;
      if (go) begin active <= 1; tile <= 0; addr <= base; orp <= 0; on <= 0; wb <= 0; end
      else begin
        on <= on + 5'(push) - 5'(w_load);
        if (w_load) begin orp <= orp + 1'b1; wb <= wb + 1'b1; end
        if (!wvalid || wready) wvalid <= w_load;
        if (start) begin run <= 1; step <= 0; end
        if (e_v) step <= step + 1'b1;
        if (e_end) begin run <= 0; tile <= 1; if (!two || tile) active <= 0; end
        if (aw_fire) addr <= addr + 32'd128;
        aw_left <= aw_left + (start ? 9'(37 * K) : 9'd0) - 9'(aw_fire);
        b_left <= b_left + (start ? 9'(37 * K) : 9'd0) - 9'(bvalid);
        w_ok <= w_ok + 9'(aw_fire) - 9'(burst_end);
        if (bvalid && b_left == 9'd1 && !active) done <= 1;
        if (bvalid && (bresp != 0 || b_left == 0)) bad <= 1;
      end
    end
  end
endmodule
