// bs_ywr.sv -- BitSieve fp16 Y writer at the reduce output, RTL block 13 (Run 46, 2026-12-29; A4 §7 item 2, A3 §6.6).
//
// A near-memory unit returns its rows as fp16 after the A3 §7.5 final scale (A4 §2 / §4 Y packet), so y_int never
// leaves the unit and the host's final-scale pass disappears. Active for normal descriptors with w0.y16_en[7].
//   z_i   = fp32(y_int_i) * c_i,  c_i = fp32(s_x * 2^-4) * fp32(S_i)     (vu_a3.final_scale, bit for bit)
//   y16_i = fp16(z_i): RNE, fp16 subnormals kept, |z| > 65504 saturates to +-65504 (no inf), -0 stays -0.
// Operands (golden: model/golden/bitsieve_a3.py, Run-46 section):
//   s_x  fp32, fetched by bs_ctrl from the scratchpad word after x (x_src + d_in/4) = the A4 X packet.
//   S_i  fp16 per row, from the SS region in DDR at SS_base = SC_base + n_tiles * (d_in/128) * h; 4 bank sub-regions of
//        d_out/2 B: sub-region k holds the rows with row[5:4] = k in row order. At start the loader reads sub-region k on
//        HP port k (reads of <= 16 beats that never cross a 256-B line, <= OUT outstanding per port) into SS bank k
//        (256 x 128 b, 8 rows per word). bs_core gives the loader the HP ports until every SS beat has arrived; the engine
//        sees ARREADY = 0 meanwhile (its first read comes d/4 + 69 cycles after start, so the load is mostly hidden).
//   y    the reduce beat {tau, r, 4 x 36 b} (rows r + 16k); lane k reads bank k, word {row[12:6], row[3]}, entry row[2:0].
// Output: one 64-b word per beat {y16 of row r + 48, + 32, + 16, r} at y_dst + tau*h/4 + r[9:6]*16 + r[3:0] (bs_core's sk
// port). Pipeline (free running, no clock enable, Run-35 style): Y0 accept (register y, SS read address) | Y1 SS word ->
// fp16 -> fp32 of S_i | Y1-Y3 c = q4 * S (bs_fp_mul) and Y0-Y3 fp32(y_int) (bs_fp_i2f) | Y4-Y6 z = fp32(y) * c | Y7-Y8
// fp32 -> fp16 (bs_fp_f2h) | Y9 into a 16-entry output FIFO. y_ready = credits (beats in the pipeline + FIFO < 16): one
// beat per cycle with an always-ready scratchpad, the reduce simply pauses otherwise.
// FAULT (verification only): 1 = S_i taken from the wrong bank (lane k reads bank k+1), 2 = overflow -> inf (no saturation),
//   3 = fp16 subnormals flushed to zero, 4 = q4 not applied (c = S_i), 5 = output word at y_dst + tau*h + r (y_int layout),
//   6 = loader releases the ports one beat early (last SS word of bank 3 missing).
`timescale 1ns/1ps
module bs_ywr #(
  parameter int S     = 4,
  parameter int OUT   = 16,
  parameter int AW    = 40,
  parameter int SSMAX = 8192,     // rows per descriptor in y16 mode (bs_ctrl rejects more); 4 banks x SSMAX/32 words
  parameter int FAULT = 0
) (
  input  logic              clk,
  input  logic              rst_n,
  input  logic              start,        // descriptor start pulse with y16 on
  input  logic [15:0]       d_in,
  input  logic [15:0]       n_tiles,
  input  logic [1:0]        hs,
  input  logic [31:0]       sc_base,
  input  logic [31:0]       sx,           // fp32 s_x of this x vector
  input  logic [15:0]       y_dst,
  // SS loader on the HP read ports (bs_core muxes them while ld_busy)
  output logic              ld_busy,
  output logic [S-1:0]      arvalid,
  input  logic [S-1:0]      arready,
  output logic [S*AW-1:0]   araddr,
  output logic [S*8-1:0]    arlen,
  input  logic [S-1:0]      rvalid,
  output logic [S-1:0]      rready,
  input  logic [S*128-1:0]  rdata,
  input  logic [S-1:0]      rlast,
  // reduce stream
  input  logic              y_valid,
  output logic              y_ready,
  input  logic [15:0]       y_tau,
  input  logic [9:0]        y_row,
  input  logic [4*36-1:0]   y_data,
  // output words (scratchpad, 64 b each)
  output logic              o_valid,
  input  logic              o_ready,
  output logic [15:0]       o_addr,
  output logic [63:0]       o_data,
  output logic              busy          // loader, pipeline or FIFO not empty
);
  localparam int NW = SSMAX / 32;                    // words per bank
  localparam int WA = $clog2(NW);
  localparam int RW = $clog2(SSMAX);                 // row index bits

  function automatic logic [31:0] f_q4(input logic [31:0] a);    // = f_mul(a, 2^-4) for every a (FTZ, RNE), as bs_refine
    f_q4 = (a[30:23] <= 8'd4) ? {a[31], 31'd0} : {a[31], a[30:23] - 8'd4, a[22:0]};
  endfunction
  function automatic logic [31:0] f_h2f(input logic [15:0] h);    // fp16 -> fp32, exact incl. subnormals (as bs_refine)
    logic [9:0] w; int p;
    if (h[14:10] == 5'd0) begin
      if (h[9:0] == 10'd0) f_h2f = {h[15], 31'd0};
      else begin
        p = 0; for (int i = 0; i < 10; i++) if (h[i]) p = i;
        w = h[9:0] << (10 - p);
        f_h2f = {h[15], 8'(p - 24 + 127), w[9:0], 13'd0};
      end
    end else if (h[14:10] == 5'h1F) f_h2f = {h[15], 8'hFF, h[9:0], 13'd0};
    else f_h2f = {h[15], 8'({3'd0, h[14:10]} + 8'd112), h[9:0], 13'd0};
  endfunction

  // ---------------- job registers
  logic [31:0] q4;
  logic [31:0] ssb_c, ntg, pb_c;
  always_comb begin
    ntg   = 32'(n_tiles) * 32'(d_in[15:7]);                       // n_tiles * n_groups
    ssb_c = sc_base + (ntg << (4'd10 - {2'd0, hs}));               // + n_tiles * n_groups * h
    pb_c  = 32'(n_tiles) << (4'd9 - {2'd0, hs});                   // d_out / 2 bytes per port
  end
  always_ff @(posedge clk) if (start) begin
    q4 <= (FAULT == 4) ? 32'h3F800000 : f_q4(sx);
  end

  // ---------------- SS loader: port k reads sub-region k (SS_base + k * d_out/2, d_out/2 bytes) into bank k
  logic [31:0] la [S]; logic [12:0] lrem [S]; logic [4:0] lo [S]; logic [WA:0] lw [S]; logic lact; logic [S-1:0] ldone;
  logic [8:0] lbytes [S];
  always_comb for (int k = 0; k < S; k++) begin
    lbytes[k] = (lrem[k] < 13'd256 && lrem[k] < (13'd256 - {5'd0, la[k][7:0]})) ? lrem[k][8:0] : (9'd256 - {1'b0, la[k][7:0]});
    arvalid[k] = lact && (lrem[k] != 13'd0) && (lo[k] < 5'(OUT));
    araddr[AW*k +: AW] = {{(AW-32){1'b0}}, la[k]};
    arlen[8*k +: 8] = {4'd0, 4'(lbytes[k][8:4] - 5'd1)};
    rready[k] = 1'b1;
    ldone[k] = (lrem[k] == 13'd0) && (lo[k] == 5'd0);
  end
  assign ld_busy = lact;
  logic wen [S]; logic [WA-1:0] wad [S]; logic [127:0] wdt [S];
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      lact <= 1'b0; for (int k = 0; k < S; k++) begin la[k] <= '0; lrem[k] <= '0; lo[k] <= '0; lw[k] <= '0; end
    end else if (start) begin
      lact <= 1'b1;
      for (int k = 0; k < S; k++) begin
        la[k] <= ssb_c + 32'(k) * pb_c;
        lrem[k] <= 13'(pb_c - ((FAULT == 6 && k == S - 1) ? 32'd16 : 32'd0));
        lo[k] <= '0; lw[k] <= '0;
      end
    end else if (lact) begin
      for (int k = 0; k < S; k++) begin
        if (arvalid[k] && arready[k]) begin la[k] <= la[k] + {23'd0, lbytes[k]}; lrem[k] <= lrem[k] - {4'd0, lbytes[k]}; end
        lo[k] <= lo[k] + {4'd0, arvalid[k] && arready[k]} - {4'd0, rvalid[k] && rlast[k]};
        if (rvalid[k]) lw[k] <= lw[k] + 1'b1;
      end
      if (&ldone) lact <= 1'b0;
    end
  always_comb for (int k = 0; k < S; k++) begin wen[k] = lact && rvalid[k]; wad[k] = lw[k][WA-1:0]; wdt[k] = rdata[128*k +: 128]; end

  // ---------------- SS banks (simple dual port: loader write, lane read; registered read)
  logic [WA-1:0] rad [S]; logic [127:0] rq [S], bq [S];
  genvar gb;
  generate for (gb = 0; gb < S; gb++) begin : g_bank      // one block RAM per bank (written in always_ff, no reset)
    logic [127:0] ssm [NW];
    always_ff @(posedge clk) begin
      if (wen[gb]) ssm[wad[gb]] <= wdt[gb];
      bq[gb] <= ssm[rad[gb]];
    end
  end endgenerate
  always_comb for (int k = 0; k < S; k++) rq[k] = bq[(FAULT == 1) ? ((k + 1) % S) : k];   // FAULT 1: lane k gets bank k+1

  // ---------------- pipeline
  localparam int LAT = 9;                     // accept (Y0) .. f2h result (end of Y8); FIFO write in Y9
  logic acc; logic [LAT-1:0] vld; logic [15:0] cred_used; logic [4:0] fcnt;
  assign acc = y_valid && y_ready;
  logic [RW-1:0] row0 [S]; logic [15:0] wa0;
  always_comb begin
    for (int k = 0; k < S; k++) row0[k] = RW'(({y_tau, 10'd0} >> hs) + 26'(y_row) + 26'(16 * k));
    wa0 = (FAULT == 5) ? y_dst + 16'(({y_tau, 10'd0} >> hs)) + {6'd0, y_row}
                       : y_dst + 16'(({y_tau, 8'd0} >> hs)) + {8'd0, y_row[9:6], 4'd0} + {12'd0, y_row[3:0]};
    for (int k = 0; k < S; k++) rad[k] = WA'({row0[k][RW-1:6], row0[k][3]});
  end
  // Y0 registers
  logic [2:0] e1 [S]; logic [15:0] a_d [LAT-1:0];
  always_ff @(posedge clk) begin
    for (int k = 0; k < S; k++) e1[k] <= row0[k][2:0];
    a_d[0] <= wa0;
    for (int i = 1; i < LAT; i++) a_d[i] <= a_d[i-1];
  end
  // Y1: S_i -> fp32 (registered into the multiplier input)
  logic [31:0] s32 [S];
  always_comb for (int k = 0; k < S; k++) s32[k] = f_h2f(rq[k][16*e1[k] +: 16]);
  logic [31:0] cS [S], yf [S], zz [S]; logic [15:0] hh [S];
  genvar gk;
  generate for (gk = 0; gk < S; gk++) begin : g_l
    logic [31:0] cin; logic signed [39:0] yv;
    always_comb cin = (FAULT == 4) ? 32'h3F800000 : q4;
    always_comb yv = 40'($signed(y_data[36*gk +: 36]));
    bs_fp_mul u_c (.clk, .a(cin), .b(s32[gk]), .y(cS[gk]));        // inputs at Y1 -> out after Y3
    bs_fp_i2f #(.EX(0)) u_i (.clk, .v(yv), .y(yf[gk]));             // inputs at Y0 -> out after Y3
    bs_fp_mul u_z (.clk, .a(yf[gk]), .b(cS[gk]), .y(zz[gk]));       // Y4 .. Y6
    bs_fp_f2h #(.FAULT(FAULT)) u_h (.clk, .a(zz[gk]), .y(hh[gk]));  // Y7 .. Y8
  end endgenerate
  // valid shift register: vld[0] = accepted one cycle ago ... vld[LAT-1] = f2h result ready (FIFO write)
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) vld <= '0; else vld <= {vld[LAT-2:0], acc};
  // check of the latency alignment: i2f (4) + mul (3) + f2h (2) = 9; S path: RAM (1) + mul (3) = 4 = i2f
  // ---------------- output FIFO (16 x {addr, data}) with credits
  logic [79:0] fm [16]; logic [3:0] fw, fr; logic push, pop;
  assign push = vld[LAT-1];                    // vld[i] = accepted i + 1 cycles ago; f2h result valid at i = LAT - 1
  assign pop  = o_valid && o_ready;
  always_ff @(posedge clk) if (push) fm[fw] <= {a_d[LAT-1], hh[3], hh[2], hh[1], hh[0]};
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin fw <= '0; fr <= '0; fcnt <= '0; cred_used <= '0; end
    else begin
      if (push) fw <= fw + 4'd1;
      if (pop) fr <= fr + 4'd1;
      fcnt <= fcnt + {4'd0, push} - {4'd0, pop};
      cred_used <= cred_used + {15'd0, acc} - {15'd0, pop};
    end
  assign y_ready = (cred_used < 16'd16) && !lact;     // rows wait until every S_i is in its bank
  assign o_valid = (fcnt != 5'd0);
  assign o_addr  = fm[fr][79:64];
  assign o_data  = fm[fr][63:0];
  assign busy    = lact || (cred_used != 16'd0);
endmodule

// fp32 (A3 §7.5: FTZ inputs, no NaN) -> fp16, latency 2: F1 fields, guard / sticky, subnormal shift | F2 round (RNE), pack.
// Normal fp16 (E >= -14): 10 fraction bits, carry into the exponent; E + 15 >= 31 after rounding -> +-65504 (0x7BFF).
// Subnormal fp16 (E < -14): N = RNE(m >> (-E - 1)), m = 1.f as 24 b; N = 1024 becomes the smallest normal by itself.
// FAULT 2: overflow -> inf (0x7C00); FAULT 3: fp16 subnormals flushed to +-0.
module bs_fp_f2h #(parameter int FAULT = 0) (
  input  logic        clk,
  input  logic [31:0] a,
  output logic [15:0] y
);
  logic s1, z1, sb1, ov1; logic [10:0] m1; logic g1, t1; logic [5:0] e1;
  logic [23:0] mm; logic signed [9:0] E; logic [5:0] sh; logic [23:0] q; logic gq, tq;
  always_comb begin
    mm = {1'b1, a[22:0]};
    E  = $signed({2'b0, a[30:23]}) - 10'sd127;
    sh = (E < -10'sd14) ? ((-E - 10'sd1 > 10'sd25) ? 6'd25 : 6'(-E - 10'sd1)) : 6'd0;
    q  = mm >> sh;
    gq = (sh == 6'd0 || sh > 6'd24) ? 1'b0 : mm[5'(sh - 6'd1)];
    tq = (sh <= 6'd1) ? 1'b0 : ((mm & ((24'd1 << (sh - 6'd1)) - 24'd1)) != 24'd0);
  end
  always_ff @(posedge clk) begin
    s1  <= a[31];
    z1  <= (a[30:23] == 8'd0);
    sb1 <= (a[30:23] != 8'd0) && (E < -10'sd14);
    ov1 <= (a[30:23] != 8'd0) && (E > 10'sd15);
    if (E < -10'sd14) begin m1 <= q[10:0]; g1 <= gq; t1 <= tq; e1 <= 6'd0; end
    else begin m1 <= mm[23:13]; g1 <= mm[12]; t1 <= |mm[11:0]; e1 <= 6'(E + 10'sd15); end
  end
  logic up; logic [11:0] mr; logic [5:0] e2; logic [15:0] nv, sv;
  always_comb begin
    up = g1 && (t1 || m1[0]);
    mr = {1'b0, m1} + {11'd0, up};
    // normal: mr in [1024, 2048]; 2048 -> exponent + 1
    e2 = e1 + {5'd0, mr[11]};
    nv = (e2 >= 6'd31) ? ((FAULT == 2) ? {s1, 15'h7C00} : {s1, 15'h7BFF})
                       : {s1, e2[4:0], mr[11] ? mr[10:1] : mr[9:0]};
    sv = (FAULT == 3) ? {s1, 15'd0} : {s1, 4'd0, mr[10:0]};      // mr = 1024 -> exponent field 1
  end
  always_ff @(posedge clk) begin
    if (z1)       y <= {s1, 15'd0};
    else if (ov1) y <= (FAULT == 2) ? {s1, 15'h7C00} : {s1, 15'h7BFF};
    else if (sb1) y <= sv;
    else          y <= nv;
  end
endmodule
