// Run 36: equivalence of the pipelined fp32 operators of rtl/bs_refine.sv (bs_fp_mul, bs_fp_i2f, bs_fp_add, and the
// exact s_x * 2^-4 shortcut f_q4) with the Run-31 single-cycle reference functions (fp_ref_funcs.svh = the Run-35
// stage-B functions copied verbatim). One new operand set per cycle; operand classes chosen to hit rounding ties,
// carries out of the mantissa, flush-to-zero results, cancellation and large alignment shifts.
// Usage: vvp tb_fp_equiv [+N=<cycles>] [+SEED=<n>]
`timescale 1ns/1ps
module tb_fp_equiv;
  localparam int FAULT = 0;
  `include "fp_ref_funcs.svh"
  // exact s_x * 2^-4 (as in rtl/bs_refine.sv)
  function automatic logic [31:0] f_q4(input logic [31:0] a);
    f_q4 = (a[30:23] <= 8'd4) ? {a[31], 31'd0} : {a[31], a[30:23] - 8'd4, a[22:0]};
  endfunction
  logic clk = 0; always #1 clk = ~clk;
  logic [31:0] ma, mb, aa, ab, yq; logic signed [39:0] iv, gv;
  wire  [31:0] my, ay, iy, gy;
  bs_fp_mul u_mul (.clk, .a(ma), .b(mb), .y(my));
  bs_fp_add u_add (.clk, .a(aa), .b(ab), .y(ay));
  bs_fp_i2f #(.EX(0))   u_i2f (.clk, .v(iv), .y(iy));
  bs_fp_i2f #(.EX(-11)) u_i2g (.clk, .v(gv), .y(gy));
  localparam int LM = 3, LA = 7, LI = 4, D = 8;
  logic [31:0] em [0:D-1], ea [0:D-1], ei [0:D-1], eg [0:D-1];
  int seed, n, k, bad_m = 0, bad_a = 0, bad_i = 0, bad_g = 0, bad_q = 0;
  int cls_m [0:5], cls_a [0:5], tie_m = 0, ftz_m = 0, ftz_a = 0, canc_a = 0, zero_i = 0;
  function automatic logic [31:0] rnd_fp(input int c);
    logic [31:0] r; logic [7:0] e; logic [22:0] f;
    r = $urandom; f = r[22:0];
    case (c)
      0: return $urandom;                                               // any pattern
      1: begin e = 8'd100 + 8'($urandom % 55); return {r[31], e, f}; end  // the range real heads use
      2: begin e = 8'd100 + 8'($urandom % 55); f = 23'($urandom) & 23'($urandom) & 23'($urandom) & 23'($urandom);
               return {r[31], e, f}; end                                // sparse mantissa -> exact ties
      3: begin e = 8'(1 + ($urandom % 12)); return {r[31], e, f}; end   // near underflow
      4: begin e = 8'(243 + ($urandom % 12)); return {r[31], e, f}; end // near overflow
      default: begin e = 8'd127; f = 23'h7FFFFF ^ (23'($urandom) & 23'h7); return {r[31], e, f}; end  // all-ones mantissa
    endcase
  endfunction
  function automatic logic signed [39:0] rnd_int();
    logic [63:0] r; int w, c;
    r = {$urandom, $urandom}; c = $urandom % 6; w = 1 + ($urandom % 40);
    case (c)
      0: return 40'(r);
      1: return $signed(40'(r)) >>> (40 - w);                           // random width
      2: return 40'(64'd1 << ($urandom % 39)) * (($urandom & 1) ? -40'sd1 : 40'sd1);
      3: return 40'((64'd1 << ($urandom % 38)) + 64'd1 - 64'(($urandom % 3)));
      4: begin logic [39:0] t; t = 40'(r) >>> (40 - w); t[($urandom % 30)] = 1'b1; return t & ~(40'(64'hFFFF) >> ($urandom % 16)); end
      default: return ($urandom & 1) ? 40'sd0 : -40'sd1;
    endcase
  endfunction
  initial begin
    if (!$value$plusargs("N=%d", n)) n = 2000000;
    if (!$value$plusargs("SEED=%d", seed)) seed = 1;
    begin int s0; s0 = seed; void'($urandom(s0)); end
    for (int i = 0; i < 6; i++) begin cls_m[i] = 0; cls_a[i] = 0; end
    for (k = 0; k < n + D; k++) begin
      int c1, c2; logic [31:0] t;
      c1 = $urandom % 6; c2 = ($urandom % 3 == 0) ? c1 : $urandom % 6;
      ma = rnd_fp(c1); mb = rnd_fp(c2); cls_m[c1]++;
      c1 = $urandom % 6; aa = rnd_fp(c1); cls_a[c1]++;
      case ($urandom % 5)
        0: ab = {~aa[31], aa[30:0]} ^ 32'(($urandom & 32'hF) );           // near cancellation
        1: ab = {$urandom % 2 == 0, aa[30:23] - 8'($urandom % 30), 23'($urandom)};  // alignment 0 .. 29
        2: ab = {aa[31], aa[30:23], 23'($urandom) & 23'($urandom) & 23'($urandom)};  // equal exponents
        default: ab = rnd_fp($urandom % 6);
      endcase
      iv = rnd_int(); gv = 40'($signed(17'($urandom)));
      // reference results, delayed by each operator's latency
      em[k % D] = f_mul(ma, mb); ea[k % D] = f_add(aa, ab); ei[k % D] = f_i2f(iv, 0); eg[k % D] = f_i2f(gv, -11);
      if (f_q4(ma) !== f_mul(ma, 32'h3D80_0000)) bad_q++;
      if (ma[30:23] == 8'd0 || mb[30:23] == 8'd0 || em[k % D][30:23] == 8'd0) ftz_m++;
      if (ea[k % D][30:0] == 31'd0 && aa[30:0] != 31'd0) canc_a++;
      if (iv == 0) zero_i++;
      @(posedge clk); #0.1;
      if (k >= LM) if (my !== em[(k - LM + 1) % D]) begin if (bad_m < 5) $display("MUL mismatch k=%0d got %h exp %h", k, my, em[(k - LM + 1) % D]); bad_m++; end
      if (k >= LA) if (ay !== ea[(k - LA + 1) % D]) begin if (bad_a < 5) $display("ADD mismatch k=%0d got %h exp %h", k, ay, ea[(k - LA + 1) % D]); bad_a++; end
      if (k >= LI) if (iy !== ei[(k - LI + 1) % D]) begin if (bad_i < 5) $display("I2F mismatch k=%0d got %h exp %h", k, iy, ei[(k - LI + 1) % D]); bad_i++; end
      if (k >= LI) if (gy !== eg[(k - LI + 1) % D]) begin if (bad_g < 5) $display("I2G mismatch k=%0d got %h exp %h", k, gy, eg[(k - LI + 1) % D]); bad_g++; end
    end
    // f_q4 over every exponent x 4 096 mantissas
    for (int e = 0; e < 256; e++) for (int j = 0; j < 4096; j++) begin
      t = {1'($urandom), 8'(e), 23'($urandom)};
      if (f_q4(t) !== f_mul(t, 32'h3D80_0000)) bad_q++;
    end
    $display("tb_fp_equiv seed=%0d N=%0d mul_bad=%0d add_bad=%0d i2f_bad=%0d i2g_bad=%0d q4_bad=%0d | mul_ftz_or_zero=%0d add_cancel_to_zero=%0d i2f_zero=%0d %s",
             seed, n, bad_m, bad_a, bad_i, bad_g, bad_q, ftz_m, canc_a, zero_i,
             (bad_m + bad_a + bad_i + bad_g + bad_q == 0) ? "PASS" : "FAIL");
    $finish;
  end
  logic [31:0] t;
endmodule
