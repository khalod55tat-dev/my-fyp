// ---------------------------------------------------------------------------------------------------------------------
// Run 36: pipelined fp32 operators of the A3 §7.5 mode (RNE, flush-to-zero inputs and results, no FMA) for the
// bs_refine stage B. Free-running (no clock enable, no reset): the caller tracks validity with its own shift register.
// Bit-exact with the Run-31 single-cycle functions f_mul / f_i2f / f_add (sim/2026-12-24_run36_refine_pipe/sv/tb_fp_equiv.sv).
//   bs_fp_mul  latency 3: M1 product (DSP) + exponent sum | M2 normalise select, guard / sticky | M3 round, FTZ, pack
//   bs_fp_i2f  latency 4: I1 |v| | I2 leading-zero count | I3 normalise shift, guard / sticky | I4 round, pack
//   bs_fp_add  latency 7: A1 FTZ + magnitude swap | A2 exponent difference | A3 align + sticky | A4 add / sub |
//                         A5 leading-zero count | A6 normalise shift | A7 round, pack
// ---------------------------------------------------------------------------------------------------------------------
module bs_fp_mul #(parameter int FAULT = 0) (     // FAULT 4: no rounding increment (truncate)
  input  logic        clk,
  input  logic [31:0] a, b,
  output logic [31:0] y
);
  logic        s1, z1; logic [9:0] e1; logic [47:0] p1;
  logic        s2, z2, u2; logic [9:0] e2; logic [23:0] m2;
  always_ff @(posedge clk) begin
    // M1
    s1 <= a[31] ^ b[31];
    z1 <= (a[30:23] == 8'd0) || (b[30:23] == 8'd0);
    e1 <= {2'b0, a[30:23]} + {2'b0, b[30:23]} - 10'd127;
    p1 <= {1'b1, a[22:0]} * {1'b1, b[22:0]};
    // M2
    s2 <= s1; z2 <= z1;
    if (p1[47]) begin m2 <= p1[47:24]; e2 <= e1 + 10'd1; u2 <= (FAULT == 4) ? 1'b0 : (p1[23] && ((|p1[22:0]) || p1[24])); end
    else        begin m2 <= p1[46:23]; e2 <= e1;         u2 <= (FAULT == 4) ? 1'b0 : (p1[22] && ((|p1[21:0]) || p1[23])); end
  end
  // M3
  logic [24:0] mr; logic [9:0] e3; logic [22:0] f3;
  always_comb begin
    mr = {1'b0, m2} + {24'd0, u2};
    e3 = e2 + {9'd0, mr[24]};
    f3 = mr[24] ? mr[23:1] : mr[22:0];
  end
  always_ff @(posedge clk) begin
    if (z2 || e3[9] || e3 == 10'd0) y <= {s2, 31'd0};
    else if (e3 >= 10'd255)        y <= {s2, 8'hFF, 23'd0};
    else                           y <= {s2, e3[7:0], f3};
  end
endmodule

module bs_fp_i2f #(parameter int EX = 0, parameter int FAULT = 0) (   // y = fp32(v * 2^EX); FAULT 3: truncate
  input  logic               clk,
  input  logic signed [39:0] v,
  output logic [31:0]        y
);
  logic        s1; logic [39:0] m1;
  logic        s2, n2; logic [39:0] m2; logic [5:0] lz2;
  logic        s3, n3, g3, t3; logic [23:0] t3m; logic signed [10:0] e3;
  // leading-zero count as a flat one-hot encoder (a priority loop maps to a 40-deep mux chain, cf. Run 19)
  logic [5:0]  lz; logic [39:0] oh;
  always_comb begin
    for (int i = 0; i < 40; i++) oh[i] = m1[i] && !(|(m1 & ({40{1'b1}} << (i + 1))));
    for (int k = 0; k < 6; k++) begin
      lz[k] = 1'b0;
      for (int i = 0; i < 40; i++) if (((39 - i) >> k) & 1) lz[k] = lz[k] | oh[i];
    end
  end
  always_ff @(posedge clk) begin
    // I1
    s1 <= v[39]; m1 <= v[39] ? (~v + 40'd1) : v;
    // I2
    s2 <= s1; n2 <= |m1; m2 <= m1; lz2 <= lz;
  end
  logic [39:0] sh;
  always_comb sh = m2 << lz2;                                          // leading one at bit 39
  always_ff @(posedge clk) begin
    // I3
    s3 <= s2; n3 <= n2;
    t3m <= sh[39:16]; g3 <= sh[15]; t3 <= |sh[14:0];
    e3 <= 11'sd166 + 11'(EX) - $signed({5'd0, lz2});                   // p + 127 + EX, p = 39 - lz
  end
  // I4
  logic up; logic [24:0] mr; logic signed [11:0] e4;
  always_comb begin
    up = (FAULT == 3) ? 1'b0 : (g3 && (t3 || t3m[0]));
    mr = {1'b0, t3m} + {24'd0, up};
    e4 = 12'(e3) + {11'd0, mr[24]};
  end
  always_ff @(posedge clk) begin
    if (!n3)            y <= 32'd0;
    else if (e4 <= 0)   y <= {s3, 31'd0};
    else                y <= {s3, e4[7:0], mr[24] ? mr[23:1] : mr[22:0]};
  end
endmodule

module bs_fp_add (
  input  logic        clk,
  input  logic [31:0] a, b,
  output logic [31:0] y
);
  // A1: flush denormal inputs, |x| >= |y|
  logic [31:0] x1, y1, ax, by;
  always_comb begin
    ax = (a[30:23] == 8'd0) ? 32'd0 : a;
    by = (b[30:23] == 8'd0) ? 32'd0 : b;
  end
  always_ff @(posedge clk) begin
    if (by[30:0] > ax[30:0]) begin x1 <= by; y1 <= ax; end else begin x1 <= ax; y1 <= by; end
  end
  // A2: special case (y = 0), exponent difference
  logic        sp2, sg2, sb2; logic [31:0] spv2; logic [7:0] d2; logic [22:0] fx2, fy2; logic [7:0] ex2;
  always_ff @(posedge clk) begin
    sp2  <= (y1[30:0] == 31'd0);
    spv2 <= (x1[30:0] == 31'd0) ? {x1[31] & y1[31], 31'd0} : x1;
    d2   <= x1[30:23] - y1[30:23];
    sg2  <= x1[31]; sb2 <= (x1[31] != y1[31]);
    fx2  <= x1[22:0]; fy2 <= y1[22:0]; ex2 <= x1[30:23];
  end
  // A3: align the smaller operand (sticky in bit 0)
  logic [26:0] my, sh;
  always_comb begin
    my = {1'b1, fy2, 3'b000};
    if (d2 >= 8'd27) sh = 27'd1;
    else begin sh = my >> d2; if ((my & ((27'd1 << d2) - 27'd1)) != 27'd0) sh[0] = 1'b1; end
  end
  logic        sp3, sg3, sb3; logic [31:0] spv3; logic [26:0] mx3, sh3; logic [7:0] ex3;
  always_ff @(posedge clk) begin
    sp3 <= sp2; spv3 <= spv2; sg3 <= sg2; sb3 <= sb2; ex3 <= ex2;
    mx3 <= {1'b1, fx2, 3'b000}; sh3 <= sh;
  end
  // A4: add / subtract
  logic        sp4, sg4; logic [31:0] spv4; logic [27:0] s4; logic [7:0] ex4;
  always_ff @(posedge clk) begin
    sp4 <= sp3; spv4 <= spv3; sg4 <= sg3; ex4 <= ex3;
    s4 <= sb3 ? ({1'b0, mx3} - {1'b0, sh3}) : ({1'b0, mx3} + {1'b0, sh3});
  end
  // A5: leading-zero count (or the carry-out case)
  logic [4:0] lz; logic [26:0] oh;
  always_comb begin
    for (int i = 0; i < 27; i++) oh[i] = s4[i] && !(|(s4[26:0] & ({27{1'b1}} << (i + 1))));
    for (int k = 0; k < 5; k++) begin
      lz[k] = 1'b0;
      for (int i = 0; i < 27; i++) if (((26 - i) >> k) & 1) lz[k] = lz[k] | oh[i];
    end
  end
  logic        sp5, sg5, c5, z5; logic [31:0] spv5; logic [27:0] s5; logic [4:0] lz5; logic [7:0] ex5;
  always_ff @(posedge clk) begin
    sp5 <= sp4; spv5 <= spv4; sg5 <= sg4; ex5 <= ex4; s5 <= s4;
    c5 <= s4[27]; z5 <= (s4 == 28'd0); lz5 <= lz;
  end
  // A6: normalise
  logic        sp6, sg6, z6; logic [31:0] spv6; logic [26:0] n6; logic [9:0] e6;
  always_ff @(posedge clk) begin
    sp6 <= sp5; spv6 <= spv5; sg6 <= sg5; z6 <= z5;
    if (c5) begin n6 <= {s5[27:2], s5[1] | s5[0]}; e6 <= {2'b0, ex5} + 10'd1; end
    else    begin n6 <= s5[26:0] << lz5;           e6 <= {2'b0, ex5} - {5'd0, lz5}; end
  end
  // A7: round to nearest even, FTZ, pack
  logic up; logic [24:0] mr; logic [9:0] e7;
  always_comb begin
    up = n6[2] && (n6[1] || n6[0] || n6[3]);
    mr = {1'b0, n6[26:3]} + {24'd0, up};
    e7 = e6 + {9'd0, mr[24]};
  end
  always_ff @(posedge clk) begin
    if (sp6)                         y <= spv6;
    else if (z6)                     y <= 32'd0;
    else if (e7[9] || e7 == 10'd0)   y <= {sg6, 31'd0};
    else if (e7 >= 10'd255)          y <= {sg6, 8'hFF, 23'd0};
    else                             y <= {sg6, e7[7:0], mr[24] ? mr[23:1] : mr[22:0]};
  end
endmodule
