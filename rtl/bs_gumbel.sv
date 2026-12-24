// bs_gumbel.sv -- BitSieve A3.1 Gumbel noise unit (A3 §6.6 Gumbel mode, bit-exact spec of Run 14), RTL block 10
// (Run 28, 2026-12-17).
//
// Sits between the reduce output and the top-K tracker (bs_topk) of the LM-head pass 1 when the descriptor sets
// gumbel_en. For every reduce row it adds a Gumbel noise value scaled to y LSBs:
//   v   = Speck32/64(key = GSEED, block = {TOK[13:0], row[17:0]})        counter mode, 22 rounds, 32-b output {x, y}
//   s   = leading ones of v (31 if >= 31),  m = the 6 bits after the first zero (missing bits = 0)
//   g   = ROM[(s << 6) | m]                                              segmented Gumbel ROM, 2 048 x 17 b, Q5.11
//   n   = (g * GSCALE + 2^(GSH-1)) >>> GSH                                1 DSP48E2 per lane, round half up
//   key = sat36(y_int + n)                                               -> tracker (it adds 2^35 and the row itself)
// Golden: model/golden/bitsieve_a3.py gumbel_unit_seg (speck_round_keys, gn_v32, gn_seg_index, gn_lut_seg, gn_noise,
// gn_key). Vectors: sim/2026-12-09_run14_gumbel_blkagu/vectors/gnu_* and sim/2026-12-17_run28_gumbel_rtl/.
//
// Modules:
//   bs_gnu_ks   : Speck32/64 key schedule, one round key per cycle after seed_load (21 cycles), rk_ok when done.
//   bs_gnu_lane : one noise lane, a fixed pipeline of LAT = 30 stages with one enable (en) for all stages:
//                 s0 block register, s1..s22 one Speck round each, s23 leading-one count, s24 ROM index,
//                 s25 ROM read (block RAM), s26 g * GSCALE (DSP), s27 shift by GSH-1, s28 +1 and >>> 1 (round
//                 half up), s29 sat36 add (overflow from the top 4 bits of the sum).
//                 No reset: y / row / CSR copies are pure delay lines (shift-register LUTs in Xilinx parts).
//   bs_gumbel   : 4 lanes (one per reduce row of a beat), row = 1024 tau + y_row + 16 k per lane.
//                 Run 28-34: valid shift register with a global stall adv = !out_valid || k_ready (y_ready = adv):
//                 the tracker's ready reached the reduce combinationally and enabled every lane flip-flop.
//                 Run 35 (review left-over (a)): free-running pipeline (lanes en = 1, no enable net) + a 32-entry
//                 output FIFO + a credit counter cnt = rows admitted and not yet popped by the tracker;
//                 y_ready = (cnt < 32) is a register bit (cnt[5] = 0), so the tracker's ready ends at the FIFO pop.
//                 Item lifetime with an always-ready tracker = 31 cycles <= 32: one beat per cycle, latency +1.
//                 gumbel_en = 0 passes y unchanged (same latency); TOK / GSCALE / GSH / gumbel_en are CSRs that the
//                 firmware keeps constant while the head runs.
// FAULT (verification only): 1 Speck rotation by 8 instead of 7, 2 no rounding term, 3 no saturation,
//   4 v words swapped, 5 key schedule without the round counter, 6 lane row offset 4k instead of 16k,
//   7 the unit ignores the tracker's back-pressure (y_ready = 1: Run 35 credit check off, the output FIFO overflows).
`timescale 1ns/1ps

module bs_gnu_ks #(parameter int FAULT = 0) (
  input  logic             clk,
  input  logic             rst_n,
  input  logic [63:0]      gseed,          // {l2, l1, l0, k0}
  input  logic             seed_load,
  output logic [22*16-1:0] rk,             // round key i at [16i +: 16]
  output logic             rk_ok
);
  logic [15:0] k, l0, l1, l2; logic [4:0] i; logic run;
  wire  [15:0] lr  = (FAULT == 1) ? {l0[7:0], l0[15:8]} : {l0[6:0], l0[15:7]};
  wire  [15:0] ln  = (k + lr) ^ ((FAULT == 5) ? 16'd0 : {11'd0, i});
  wire  [15:0] kn  = {k[13:0], k[15:14]} ^ ln;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin run <= 1'b0; rk_ok <= 1'b0; i <= '0; k <= '0; l0 <= '0; l1 <= '0; l2 <= '0; end
    else if (seed_load) begin
      run <= 1'b1; rk_ok <= 1'b0; i <= 5'd0;
      k <= gseed[15:0]; l0 <= gseed[31:16]; l1 <= gseed[47:32]; l2 <= gseed[63:48];
    end else if (run) begin
      k <= kn; l0 <= l1; l1 <= l2; l2 <= ln; i <= i + 5'd1;
      if (i == 5'd20) begin run <= 1'b0; rk_ok <= 1'b1; end
    end
  // round keys as a shift register (no write decoder): k0 enters at the top at load, each step shifts one word down
  // and puts the new key on top; after 21 steps round key j sits at [16j +: 16].
  always_ff @(posedge clk) begin
    if (seed_load) rk[21*16 +: 16] <= gseed[15:0];
    else if (run) rk <= {kn, rk[22*16-1:16]};
  end
endmodule

module bs_gnu_lane #(
  parameter int FAULT = 0,
  parameter int CARRY = 1,                  // 1: GSCALE / GSH travel with each row (unit test); 0: static CSRs
  parameter int DBG   = 0,                  // 1: v / idx / g / n delayed to the key stage (unit test outputs)
  parameter     ROM_FILE = "bs_gumbel_rom.hex"
) (
  input  logic             clk,
  input  logic             en,              // advance all stages
  input  logic [22*16-1:0] rk,
  input  logic [31:0]      blk,             // {TOK[13:0], row[17:0]}
  input  logic [35:0]      y_in,
  input  logic [17:0]      gs_in,
  input  logic [4:0]       gsh_in,
  input  logic             gon,             // gumbel_en (static CSR), sampled at the last stage
  output logic [35:0]      key,
  output logic [31:0]      d_v,
  output logic [10:0]      d_idx,
  output logic [16:0]      d_g,
  output logic [39:0]      d_n
);
  localparam int LAT = 30;
  // ---------------- y delay line (stage 0 .. 28 -> used at stage 29) ----------------
  logic [35:0] yd [0:28];
  logic [17:0] gsd [0:26];
  logic [4:0]  ghd [0:27];
  always_ff @(posedge clk) if (en) begin
    yd[0] <= y_in; for (int j = 1; j < 29; j++) yd[j] <= yd[j-1];
    gsd[0] <= gs_in; for (int j = 1; j < 27; j++) gsd[j] <= gsd[j-1];
    ghd[0] <= gsh_in; for (int j = 1; j < 28; j++) ghd[j] <= ghd[j-1];
  end
  wire [17:0] gs26  = (CARRY != 0) ? gsd[25] : gs_in;     // used by stage 26 (value of stage 25 regs)
  wire [4:0]  gsh27 = (CARRY != 0) ? ghd[26] : gsh_in;    // used by stage 27 (value of stage 26 regs)
  // ---------------- Speck32/64: s0 block, s1..s22 rounds ----------------
  logic [23*32-1:0] st;                    // stage r = {x, y} at [32r +: 32]
  function automatic logic [31:0] sround(input logic [15:0] x, input logic [15:0] y, input logic [15:0] kk);
    logic [15:0] xr, xn;
    xr = (FAULT == 1) ? {x[7:0], x[15:8]} : {x[6:0], x[15:7]};
    xn = (xr + y) ^ kk;
    sround = {xn, {y[13:0], y[15:14]} ^ xn};
  endfunction
  always_ff @(posedge clk) if (en) begin
    st[31:0] <= blk;
    for (int r = 0; r < 22; r++) st[32*(r+1) +: 32] <= sround(st[32*r+16 +: 16], st[32*r +: 16], rk[16*r +: 16]);
  end
  wire [31:0] v22 = (FAULT == 4) ? {st[22*32 +: 16], st[22*32+16 +: 16]} : st[22*32 +: 32];
  // ---------------- s23 leading ones, s24 ROM index ----------------
  function automatic logic [4:0] lead1(input logic [31:0] v);
    logic [4:0] s; logic f; integer b;
    s = 5'd31; f = 1'b0;
    for (b = 31; b >= 0; b = b - 1) if (!f && !v[b]) begin s = 5'(31 - b); f = 1'b1; end
    lead1 = s;
  endfunction
  logic [31:0] v23; logic [4:0] s23; logic [10:0] idx24;
  wire  [5:0]  sh1 = {1'b0, s23} + 6'd1;
  wire  [31:0] vsh = v23 << sh1;
  always_ff @(posedge clk) if (en) begin
    v23 <= v22; s23 <= lead1(v22);
    idx24 <= {s23, (s23 == 5'd31) ? 6'd0 : vsh[31:26]};
  end
  // ---------------- s25 ROM (block RAM, registered read) ----------------
  (* rom_style = "block" *) logic [16:0] rom [0:2047];
  initial $readmemh(ROM_FILE, rom);
  logic signed [16:0] g25;
  always_ff @(posedge clk) if (en) g25 <= rom[idx24];
  // ---------------- s26 multiply (DSP48E2: 17 b signed x 19 b signed) ----------------
  logic signed [36:0] p26;
  always_ff @(posedge clk) if (en) p26 <= g25 * $signed({1'b0, gs26});
  // ---------------- s27 shift by GSH-1, s28 round half up: (p + 2^(GSH-1)) >>> GSH = ((p >>> (GSH-1)) + 1) >>> 1 ----------------
  logic signed [36:0] q27; logic gz27; logic signed [37:0] n28;
  always_ff @(posedge clk) if (en) begin
    gz27 <= (gsh27 == 5'd0);
    q27  <= (gsh27 == 5'd0) ? p26 : (p26 >>> (gsh27 - 5'd1));
    n28  <= gz27 ? 38'(q27) : (FAULT == 2) ? (38'(q27) >>> 1) : ((38'(q27) + 38'sd1) >>> 1);
  end
  // ---------------- s29 saturating add (overflow = the top bits of the 39-b sum differ) ----------------
  wire signed [38:0] sum = 39'($signed(yd[28])) + 39'(n28);
  wire               ovf = (sum[38:35] != {4{sum[38]}});
  wire signed [35:0] sat = (FAULT == 3 || !ovf) ? sum[35:0] : sum[38] ? -36'sh8_0000_0000 : 36'sh7_ffff_ffff;
  always_ff @(posedge clk) if (en) key <= gon ? sat : yd[28];
  // ---------------- debug copies aligned with key ----------------
  generate if (DBG != 0) begin : g_dbg
    logic [31:0] dv [24:29]; logic [10:0] di [25:29]; logic [16:0] dg [26:29]; logic [39:0] dn29;
    always_ff @(posedge clk) if (en) begin
      dv[24] <= v23;   for (int j = 25; j <= 29; j++) dv[j] <= dv[j-1];
      di[25] <= idx24; for (int j = 26; j <= 29; j++) di[j] <= di[j-1];
      dg[26] <= g25;   for (int j = 27; j <= 29; j++) dg[j] <= dg[j-1];
      dn29 <= 40'(n28);
    end
    assign d_v = dv[29]; assign d_idx = di[29]; assign d_g = dg[29]; assign d_n = dn29;
  end else begin : g_nodbg
    assign d_v = '0; assign d_idx = '0; assign d_g = '0; assign d_n = '0;
  end endgenerate
endmodule

module bs_gumbel #(
  parameter int FAULT = 0,
  parameter     ROM_FILE = "bs_gumbel_rom.hex"
) (
  input  logic             clk,
  input  logic             rst_n,
  // CSRs (A3 §7.1 Gumbel-mode CSRs; constant while the head runs)
  input  logic [63:0]      gseed,
  input  logic             seed_load,       // pulse: recompute the 22 round keys (21 cycles)
  output logic             rk_ok,
  input  logic             gumbel_en,
  input  logic [13:0]      tok,
  input  logic [17:0]      gscale,
  input  logic [4:0]       gsh,
  // reduce output stream
  input  logic             y_valid,
  output logic             y_ready,
  input  logic [15:0]      y_tau,
  input  logic [9:0]       y_row,
  input  logic [4*36-1:0]  y_data,
  // key stream to the tracker (same format as the reduce stream)
  output logic             k_valid,
  input  logic             k_ready,
  output logic [15:0]      k_tau,
  output logic [9:0]       k_row,
  output logic [4*36-1:0]  k_data,
  output logic [22*16-1:0] rk_o             // Run 32: round keys for the pass-2 Gumbel lane in bs_refine
);
  localparam int LAT = 30;
  logic [22*16-1:0] rk;
  assign rk_o = rk;
  bs_gnu_ks #(.FAULT(FAULT)) u_ks (.clk, .rst_n, .gseed, .seed_load, .rk, .rk_ok);

  // Run 35: credit-based flow control (see header). D = output FIFO depth >= item lifetime (31 cycles).
  localparam int D = 32;
  logic [LAT-1:0] vld;
  logic [5:0]     cnt;                       // admitted, not yet popped (0 .. D)
  logic [5:0]     wp, rp;                    // FIFO pointers (wrap bit + 5-b address)
  assign y_ready = (FAULT == 7) ? 1'b1 : !cnt[5];
  wire acc = y_valid && y_ready;
  wire pop = k_valid && k_ready;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin vld <= '0; cnt <= '0; wp <= '0; rp <= '0; end
    else begin
      vld <= {vld[LAT-2:0], acc};
      cnt <= cnt + {5'd0, acc} - {5'd0, pop};
      if (vld[LAT-1]) wp <= wp + 6'd1;
      if (pop) rp <= rp + 6'd1;
    end
  assign k_valid = (wp != rp);

  // tau / y_row delay line (no reset, no enable)
  logic [25:0] td [0:LAT-1];
  always_ff @(posedge clk) begin
    td[0] <= {y_tau, y_row}; for (int j = 1; j < LAT; j++) td[j] <= td[j-1];
  end
  wire [4*36-1:0] key4;
  // output FIFO, 32 x 170 b (LUTRAM in Xilinx parts: one write port, asynchronous read at rp)
  logic [169:0] fm [0:D-1];
  always_ff @(posedge clk) if (vld[LAT-1]) fm[wp[4:0]] <= {td[LAT-1], key4};
  assign {k_tau, k_row, k_data} = fm[rp[4:0]];

  wire [17:0] rbase = {y_tau[7:0], 10'd0} + {8'd0, y_row};
  genvar k;
  generate for (k = 0; k < 4; k++) begin : g_lane
    wire [17:0] row = rbase + 18'((FAULT == 6) ? 4 * k : 16 * k);
    bs_gnu_lane #(.FAULT(FAULT == 6 ? 0 : FAULT), .CARRY(0), .DBG(0), .ROM_FILE(ROM_FILE)) u_l (
      .clk, .en(1'b1), .rk, .blk({tok, row}), .y_in(y_data[36*k +: 36]), .gs_in(gscale), .gsh_in(gsh),
      .gon(gumbel_en), .key(key4[36*k +: 36]), .d_v(), .d_idx(), .d_g(), .d_n());
  end endgenerate
endmodule
