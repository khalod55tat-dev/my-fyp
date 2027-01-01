// Activation side: reads the packed x9 vector at port rate, counts bins, finds the cut, then streams the
// chosen depths. 16 activations per cycle (16/K columns x K lanes). Selection is bit-identical to R2.
module bs_select #(parameter int K = 1)(
  input  logic         clk, rstn, go,
  input  logic [1:0]   d10,                         // columns / 1024: 1, 2 or 3
  input  logic         a5, q33, input logic [3:0] mask, input logic [31:0] base,
  output logic         req_v, output logic [31:0] req_a, output logic req_short, input logic req_r,
  input  logic         b_v, input logic [127:0] b_d,        // always taken
  output logic         x_phase,
  output logic         put, output logic [9:0] index, output logic [191:0] values,   // {depth, x} x 16
  output logic [5:0]   groups,                      // 128-column groups written so far
  output logic         done, bad
);
  localparam int C = 16 / K, LK = $clog2(K), CB = $clog2(C + 1), AW = $clog2(192 * K);
  // ---- requests: 9*K*d10 lines of 128 B, 256 B at a time, split at a 4 KiB page
  logic [6:0] lines;
  logic [31:0] ptr;
  assign req_v = lines != 0;
  assign req_a = ptr;
  assign req_short = lines == 1 || ptr[11:7] == 5'h1f;
  // ---- 128 -> 144 bit gearbox: nine beats give eight words
  logic [3:0] fillq;                                // half-words of 16 bits held (0..8)
  logic [127:0] hold;
  logic [143:0] w0; logic v0;
  logic [143:0] joined;
  logic [127:0] rest;
  always_comb begin
    joined = {16'd0, hold}; rest = b_d;
    for (int i = 1; i <= 8; i++) if (fillq == 4'(i)) begin
      joined = (144'(b_d) << (16 * i)) | 144'(hold);
      rest = 128'(256'(b_d) >> (144 - 16 * i));
    end
  end
  // ---- bins
  function automatic logic [3:0] binof(input logic [8:0] v);
    logic [7:0] m;
    begin
      m = v[8] ? (~v[7:0] + 8'd1) : v[7:0];
      binof = m == 0 ? 4'd0 : 4'd1;
      for (int j = 1; j <= 7; j++) if (m[j]) binof = {3'(j), m[j-1]};
    end
  endfunction
  logic v1, v2, v3;
  logic [143:0] x1; logic [63:0] b1; logic [15:0] inv1;
  logic [9:0] wi, total;                            // words written, words in the job
  (* ram_style = "block" *) logic [207:0] mem [0:192*K-1];
  logic [207:0] rq;
  logic all_in;
  // ---- cut: one level per cycle, from 15 down to 0
  logic cut_run, cut_v1, cut_v2, pass_run;
  logic [3:0] lev, lev1, lev2;
  logic [9:0] ra; logic p1, p2, p3;
  logic [9:0] i2, i3, i4;
  logic [13:0] budget;
  always_comb case ({q33, d10})
    3'b0_01: budget = 14'd1382; 3'b0_10: budget = 14'd2764; 3'b0_11: budget = 14'd4147;
    3'b1_01: budget = 14'd1689; 3'b1_10: budget = 14'd3379; default: budget = 14'd5068;
  endcase
  for (genvar k = 0; k < K; k++) begin : lane
    logic [11:0] hist [0:15];
    logic [CB-1:0] pop [1:15];
    logic [12:0] ha, hb; logic [13:0] hs, tot, left; logic [4:0] thr; logic stop;
    wire [14:0] nt = {1'b0, tot} + {1'b0, hs};
    logic [C-1:0] tie3; logic [2:0] dep3 [0:C-1]; logic [8:0] x3 [0:C-1];
    logic [CB-1:0] pre4 [0:C-1]; logic [C-1:0] tie4; logic [CB-1:0] n4; logic [2:0] dep4 [0:C-1]; logic [8:0] x4 [0:C-1];
    always_ff @(posedge clk) begin
      for (int b = 1; b < 16; b++) begin
        logic [CB-1:0] n; n = '0;
        for (int c = 0; c < C; c++) n = n + CB'(b1[4*(c*K+k)+:4] == 4'(b));
        pop[b] <= n;
        if (go) hist[b] <= '0; else if (v2) hist[b] <= hist[b] + 12'(pop[b]);
      end
      hist[0] <= '0;                                // x = 0 never earns a plane
      // planes with score exactly lev come from bins lev, lev+3, lev+6, lev+10
      ha <= 13'(hist[lev]) + (lev <= 12 ? 13'(hist[4'(lev + 4'd3)]) : 13'd0);
      hb <= (lev <= 9 ? 13'(hist[4'(lev + 4'd6)]) : 13'd0) + (lev <= 5 ? 13'(hist[4'(lev + 4'd10)]) : 13'd0);
      hs <= 14'(ha) + 14'(hb);
      if (go) begin tot <= '0; thr <= 5'd16; stop <= 0; left <= '0; end
      else if (cut_v2 && !stop) begin
        if (nt <= {1'b0, budget}) begin tot <= nt[13:0]; thr <= {1'b0, lev2}; end else stop <= 1;
      end
      // second pass, stage 2: depth and tie of every column
      for (int c = 0; c < C; c++) begin
        logic [4:0] b; logic [2:0] e; logic t;
        b = {1'b0, rq[13*(c*K+k)+9+:4]};
        e = 3'(b >= thr) + 3'(b >= thr + 5'd3) + 3'(b >= thr + 5'd6) + 3'(b >= thr + 5'd10);
        t = thr != 0 && (b == thr - 5'd1 || b == thr + 5'd2 || b == thr + 5'd5 || b == thr + 5'd9);
        x3[c] <= rq[13*(c*K+k)+:9];
        dep3[c] <= b == 0 ? 3'd0 : !a5 ? 3'd2 : e;
        tie3[c] <= a5 && b != 0 && t;
      end
      // stage 3: how many ties come before me
      begin
        logic [CB-1:0] n; n = '0;
        for (int c = 0; c < C; c++) begin pre4[c] <= n; n = n + CB'(tie3[c]); end
        n4 <= n;
      end
      tie4 <= tie3;
      for (int c = 0; c < C; c++) begin dep4[c] <= dep3[c]; x4[c] <= x3[c]; end
      // stage 4: grant while planes are left
      for (int c = 0; c < C; c++)
        values[12*(c*K+k)+:12] <= {dep4[c] + 3'(tie4[c] && left > 14'(pre4[c])), x4[c]};
      if (pass_run && !p1) left <= budget - tot;    // first word of the second pass
      else if (p3) left <= left > 14'(n4) ? left - 14'(n4) : 14'd0;
    end
  end
  always_ff @(posedge clk) begin
    if (v1) mem[wi[AW-1:0]] <= {b1[63:60], x1[143:135], b1[59:56], x1[134:126], b1[55:52], x1[125:117], b1[51:48], x1[116:108],
                        b1[47:44], x1[107:99],  b1[43:40], x1[98:90],   b1[39:36], x1[89:81],   b1[35:32], x1[80:72],
                        b1[31:28], x1[71:63],   b1[27:24], x1[62:54],   b1[23:20], x1[53:45],   b1[19:16], x1[44:36],
                        b1[15:12], x1[35:27],   b1[11:8],  x1[26:18],   b1[7:4],   x1[17:9],    b1[3:0],   x1[8:0]};
    rq <= mem[ra[AW-1:0]];
    w0 <= joined; x1 <= w0;
    for (int i = 0; i < 16; i++) begin
      b1[4*i+:4] <= binof(w0[9*i+:9]);
      inv1[i] <= w0[9*i+:9] == 9'h100 || (!mask[i % K] && w0[9*i+:9] != 0);
    end
    lev1 <= lev; lev2 <= lev1;
    i2 <= ra; i3 <= i2; i4 <= i3; index <= i4;
    total <= 10'(64 * K) * 10'(d10);
    if (!rstn) begin
      lines <= 0; fillq <= 0; v0 <= 0; v1 <= 0; v2 <= 0; v3 <= 0; wi <= 0; all_in <= 0; x_phase <= 0; bad <= 0; done <= 0;
      cut_run <= 0; cut_v1 <= 0; cut_v2 <= 0; pass_run <= 0; {p1, p2, p3, put} <= '0; groups <= 0; ra <= 0; lev <= 0;
    end else begin
      done <= 0; all_in <= 0;
      if (go) begin
        lines <= 7'(9 * K) * 7'(d10); ptr <= base; x_phase <= 1; fillq <= 0; wi <= 0; groups <= 0;
      end else if (req_v && req_r) begin
        ptr <= ptr + (req_short ? 32'd128 : 32'd256); lines <= lines - (req_short ? 7'd1 : 7'd2);
      end
      v0 <= b_v && x_phase && fillq != 0;
      if (b_v && x_phase) begin hold <= rest; fillq <= fillq == 0 ? 4'd8 : fillq - 4'd1; end
      v1 <= v0; v2 <= v1;
      if (v1) begin
        wi <= wi + 1'b1; if (|inv1) bad <= 1;
        if (wi + 1'b1 == total) begin all_in <= 1; x_phase <= 0; end
      end
      v3 <= all_in;                                 // histogram has settled one cycle after all_in
      if (v3) begin if (a5) begin cut_run <= 1; lev <= 4'd15; end else begin pass_run <= 1; ra <= 0; end end
      if (cut_run) begin lev <= lev - 1'b1; if (lev == 0) cut_run <= 0; end
      cut_v1 <= cut_run; cut_v2 <= cut_v1;
      if (cut_v2 && !cut_v1) begin pass_run <= 1; ra <= 0; end
      if (pass_run) begin ra <= ra + 1'b1; if (ra + 1'b1 == total) pass_run <= 0; end
      p1 <= pass_run; p2 <= p1; p3 <= p2; put <= p3;
      if (put && &index[2+LK:0]) groups <= groups + 1'b1;
      if (put && index + 1'b1 == total) done <= 1;
    end
  end
endmodule
