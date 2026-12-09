// Run 14: Gumbel noise unit (A3 §6.6 Gumbel mode, bit-exact spec of Run 14). Independent SystemVerilog reference of
//   Speck32/64 counter-mode PRNG (key schedule + 22 rounds) -> v = {x, y} (32 b) -> leading-one count s + next B bits m ->
//   segmented Gumbel ROM (rom.hex, 32 x 2^B entries, Q5.11 in 17 b) -> n = (g*GSCALE + rnd) >>> GSH,
//   key = sat36(y_int + n); checked against the golden vectors (gnu_speck, gnu_real, gnu_edge).
// Usage: vvp tb_gumbel +CASE=<dir> +ROM=<rom.hex> [+B=6] [+SPECK=<speck.hex>] [+FAULT=1 ROR 8 | 2 no rounding | 3 no saturation | 4 words swapped]
`timescale 1ns/1ps
module tb_gumbel;
  localparam int MAXN = 16384;
  logic [16:0]  lut [0:32767];
  logic [127:0] sp  [0:1023];
  logic [99:0]  rw  [0:MAXN-1];
  logic [143:0] ex  [0:MAXN-1];
  logic [63:0]  prm [0:0];
  logic [15:0]  rk  [0:21];
  int B = 6, fault = 0, n = 0, err = 0, nsp = 0, esp = 0, nsat = 0;
  string dir, lutf, spf;

  function automatic logic [15:0] ror(input logic [15:0] v, input int s); return (v >> s) | (v << (16 - s)); endfunction
  function automatic logic [15:0] rol(input logic [15:0] v, input int s); return (v << s) | (v >> (16 - s)); endfunction
  task automatic keysched(input logic [63:0] key);
    logic [15:0] l [0:23]; logic [15:0] k;
    k = key[15:0]; l[0] = key[31:16]; l[1] = key[47:32]; l[2] = key[63:48]; rk[0] = k;
    for (int i = 0; i < 21; i++) begin
      l[i + 3] = (rk[i] + ror(l[i], (fault == 1) ? 8 : 7)) ^ 16'(i);
      rk[i + 1] = rol(rk[i], 2) ^ l[i + 3];
    end
  endtask
  function automatic logic [31:0] enc(input logic [31:0] pt);
    logic [15:0] x, y; x = pt[31:16]; y = pt[15:0];
    for (int i = 0; i < 22; i++) begin
      x = (ror(x, (fault == 1) ? 8 : 7) + y) ^ rk[i];
      y = rol(y, 2) ^ x;
    end
    return {x, y};
  endfunction

  initial begin
    if (!$value$plusargs("CASE=%s", dir)) dir = "../vectors/gnu_real";
    if (!$value$plusargs("ROM=%s", lutf)) lutf = "../vectors/gnu_rom/rom.hex"; void'($value$plusargs("B=%d", B));
    void'($value$plusargs("FAULT=%d", fault));
    $readmemh(lutf, lut);
    if ($value$plusargs("SPECK=%s", spf)) begin
      for (int i = 0; i < 1024; i++) sp[i] = 'x;
      $readmemh(spf, sp);
      for (int i = 0; i < 1024 && sp[i] !== 128'bx; i++) begin
        keysched(sp[i][127:64]); nsp++;
        if (enc(sp[i][63:32]) != sp[i][31:0]) begin esp++; if (esp < 3) $display("speck %0d: got %h exp %h", i, enc(sp[i][63:32]), sp[i][31:0]); end
      end
      $display("tb_gumbel speck %s FAULT %0d: %0d vectors (first = Beaulieu et al. 2013 test vector), %0d mismatches -> %s", spf, fault, nsp, esp, esp ? "FAIL" : "PASS");
    end
    for (int i = 0; i < MAXN; i++) rw[i] = 'x;
    $readmemh({dir, "/params.hex"}, prm); $readmemh({dir, "/rows.hex"}, rw); $readmemh({dir, "/exp.hex"}, ex);
    keysched(prm[0]);
    while (n < MAXN && rw[n] !== 100'bx) n++;
    for (int i = 0; i < n; i++) begin
      logic [13:0] tok; logic [17:0] row, gs; logic [4:0] gsh; logic signed [35:0] y;
      logic [31:0] ct, v, sh; logic [14:0] idx; int s1; logic signed [16:0] g; logic signed [39:0] p, nn; logic signed [37:0] s; logic signed [35:0] key;
      tok = rw[i][97:84]; row = rw[i][81:64]; gs = rw[i][61:44]; gsh = rw[i][40:36]; y = rw[i][35:0];
      ct = enc({tok, row});
      v = (fault == 4) ? {ct[15:0], ct[31:16]} : ct;
      s1 = 0; while (s1 < 32 && v[31 - s1]) s1++;                       // leading-one detector
      if (s1 >= 31) begin s1 = 31; sh = 0; end else sh = v << (s1 + 1);  // drop the ones and the zero
      idx = (15'(s1) << B) | 15'(sh >> (32 - B));
      g = lut[idx];
      p = 40'(g) * $signed({22'b0, gs});
      nn = (fault == 2) ? (p >>> gsh) : ((p + (40'(1) <<< gsh >>> 1)) >>> gsh);
      s = 38'(y) + 38'(nn);
      if (fault == 3) key = s[35:0];
      else key = (s > 38'sh07_ffff_ffff) ? 36'sh7_ffff_ffff : (s < -38'sh08_0000_0000) ? -36'sh8_0000_0000 : s[35:0];
      if (key == 36'sh7_ffff_ffff || key == -36'sh8_0000_0000) nsat++;
      if (v != ex[i][143:112] || idx != ex[i][110:96] || g != $signed(ex[i][92:76]) || nn != $signed(ex[i][75:36]) || key != ex[i][35:0]) begin
        err++; if (err < 4) $display("row %0d: v %h idx %h g %h n %h key %h | exp %h", i, v, idx, g, nn, key, ex[i]);
      end
    end
    $display("tb_gumbel %s FAULT %0d: %0d rows, %0d saturated keys, %0d mismatches -> %s", dir, fault, n, nsat, err, err ? "FAIL" : "PASS");
    $finish;
  end
endmodule
