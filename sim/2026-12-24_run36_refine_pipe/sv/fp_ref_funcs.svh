  // ======================= fp32 helpers (RNE, FTZ) =======================
  function automatic logic [31:0] f_mul(input logic [31:0] a, input logic [31:0] b);
    logic        sg; logic [9:0] e; logic [47:0] p; logic [23:0] m; logic g, st, up; logic [24:0] mr;
    sg = a[31] ^ b[31];
    if (a[30:23] == 8'd0 || b[30:23] == 8'd0) f_mul = {sg, 31'd0};
    else begin
      p = {1'b1, a[22:0]} * {1'b1, b[22:0]};
      e = {2'b0, a[30:23]} + {2'b0, b[30:23]} - 10'd127;
      if (p[47]) begin m = p[47:24]; g = p[23]; st = |p[22:0]; e = e + 10'd1; end
      else       begin m = p[46:23]; g = p[22]; st = |p[21:0]; end
      up = (FAULT == 4) ? 1'b0 : (g && (st || m[0]));
      mr = {1'b0, m} + {24'd0, up};
      if (mr[24]) begin mr = mr >> 1; e = e + 10'd1; end
      if (e[9] || e == 10'd0) f_mul = {sg, 31'd0};                     // FTZ (also exponent underflow)
      else if (e >= 10'd255)  f_mul = {sg, 8'hFF, 23'd0};              // overflow (not expected)
      else                    f_mul = {sg, e[7:0], mr[22:0]};
    end
  endfunction
  function automatic logic [31:0] f_add(input logic [31:0] a, input logic [31:0] b);
    logic [31:0] x, y; logic [7:0] d; logic [26:0] mx, my, sh; logic [27:0] s; logic [9:0] e; logic sg; logic up;
    logic [4:0] lz; logic [26:0] n; integer i; logic f;
    if (a[30:23] == 8'd0) x = 32'd0; else x = a;
    if (b[30:23] == 8'd0) y = 32'd0; else y = b;
    if (y[30:0] > x[30:0]) begin logic [31:0] t; t = x; x = y; y = t; end     // |x| >= |y|
    if (y[30:0] == 31'd0) f_add = (x[30:0] == 31'd0) ? {x[31] & y[31], 31'd0} : x;
    else begin
      d  = x[30:23] - y[30:23];
      mx = {1'b1, x[22:0], 3'b000}; my = {1'b1, y[22:0], 3'b000};
      if (d >= 8'd27) sh = 27'd1;                                     // all sticky
      else begin sh = my >> d; if ((my & ((27'd1 << d) - 27'd1)) != 27'd0) sh[0] = 1'b1; end
      sg = x[31]; e = {2'b0, x[30:23]};
      if (x[31] == y[31]) s = {1'b0, mx} + {1'b0, sh};
      else                s = {1'b0, mx} - {1'b0, sh};
      if (s == 28'd0) f_add = 32'd0;                                  // exact cancellation -> +0 (RNE)
      else begin
        if (s[27]) begin n = s[27:1]; n[0] = s[1] | s[0]; e = e + 10'd1; end
        else begin
          lz = 5'd0; f = 1'b0;
          for (i = 26; i >= 0; i = i - 1) if (!f && s[i]) begin lz = 5'(26 - i); f = 1'b1; end
          n = s[26:0] << lz; e = e - {5'd0, lz};
        end
        up = n[2] && (n[1] || n[0] || n[3]);
        begin logic [24:0] mr; mr = {1'b0, n[26:3]} + {24'd0, up};
          if (mr[24]) begin mr = mr >> 1; e = e + 10'd1; end
          if (e[9] || e == 10'd0) f_add = {sg, 31'd0};
          else if (e >= 10'd255) f_add = {sg, 8'hFF, 23'd0};
          else f_add = {sg, e[7:0], mr[22:0]};
        end
      end
    end
  endfunction
  // signed 40-b integer -> fp32 RNE; ex = extra exponent offset (added, may be negative: exact 2^ex scaling)
  function automatic logic [31:0] f_i2f(input logic signed [39:0] v, input integer ex);
    logic sg; logic [39:0] m; integer p, i; logic f; logic [63:0] w; logic [23:0] mt; logic g, st, up; logic [24:0] mr; integer e;
    sg = v[39]; m = sg ? (~v + 40'd1) : v;
    if (m == 40'd0) f_i2f = 32'd0;
    else begin
      p = 0; f = 1'b0;
      for (i = 39; i >= 0; i = i - 1) if (!f && m[i]) begin p = i; f = 1'b1; end
      w = {24'd0, m} << (63 - p);                                    // leading one at bit 63
      mt = w[63:40]; g = w[39]; st = |w[38:0];
      up = (FAULT == 3) ? 1'b0 : (g && (st || mt[0]));
      mr = {1'b0, mt} + {24'd0, up}; e = p + 127 + ex;
      if (mr[24]) begin mr = mr >> 1; e = e + 1; end
      if (e <= 0) f_i2f = {sg, 31'd0};
      else        f_i2f = {sg, 8'(e), mr[22:0]};
    end
  endfunction
  function automatic logic [31:0] f_h2f(input logic [15:0] h);    // fp16 -> fp32 (exact)
    logic [19:0] w; integer p, i; logic f;
    if (h[14:10] == 5'd0) begin
      if (h[9:0] == 10'd0 || FAULT == 9) f_h2f = {h[15], 31'd0};       // FAULT 9: fp16 subnormals flushed
      else begin                                                    // subnormal fp16: m * 2^-24 = 1.f * 2^(p-24)
        p = 0; f = 1'b0;
        for (i = 9; i >= 0; i = i - 1) if (!f && h[i]) begin p = i; f = 1'b1; end
        w = {10'd0, h[9:0]} << (10 - p);                             // leading one at bit 10
        f_h2f = {h[15], 8'(p - 24 + 127), w[9:0], 13'd0};
      end
    end else if (h[14:10] == 5'h1F) f_h2f = {h[15], 8'hFF, h[9:0], 13'd0};
    else f_h2f = {h[15], 8'({3'd0, h[14:10]} + 8'd112), h[9:0], 13'd0};
  endfunction
  function automatic logic [32:0] f_key(input logic [31:0] a);    // total order key, -0 == +0
    logic [31:0] b; b = (a[30:0] == 31'd0) ? 32'd0 : a;
    f_key = b[31] ? {1'b0, ~b} : {1'b1, b};
  endfunction

