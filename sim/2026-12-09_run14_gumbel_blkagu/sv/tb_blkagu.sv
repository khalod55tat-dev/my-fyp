// Run 14: block-refine AGU + lanes (A3 §5 / §6.6 block refine, read order fixed in Run 14). Independent SystemVerilog
// reference: from the descriptor (w0 mode = M1, blk_en = w0[31]; w1 d_in / n_tiles; w2-w4 bases) and the block list
// (word 0 = n_blocks, then block ids) it generates every read (per block, per scale group: one 4-beat s8 read, then
// P0, P1, R0, R1 16-B reads per column) and compares with reads.hex; then it runs the M1 lanes (all columns hi) on the
// data and compares the 64 rows per block with y.hex.  Data: +DDR (ddr.hex, 128-b words by address) or the beat stream
// (beats.hex, the beats in read order, first n blocks).
// Usage: vvp tb_blkagu +CASE=<dir> [+DDR] [+FAULT=1 wrong beat index | 2 P0/P1 swapped | 3 flipped data bit (s8 of row 0) | 4 R0 sign]
`timescale 1ns/1ps
module tb_blkagu;
  localparam int MAXR = 131072, MAXD = 40000, MAXB = 32768;
  logic [31:0]  desc [0:7];
  logic [31:0]  lst  [0:4096];
  logic [7:0]   xv   [0:4095];
  logic [39:0]  er   [0:MAXR-1];
  logic [127:0] ddr  [0:MAXD-1];
  logic [127:0] bts  [0:MAXB-1];
  logic [47:0]  ey   [0:MAXB-1];
  int fault = 0, nbt = 0, nr = 0, ear = 0, ey_err = 0, nblk, din, ntl, ng, nyb = 0, bi = 0, k = 0;
  logic [31:0] b0, b1, b2; bit use_ddr;
  string dir;

  function automatic logic [127:0] rdbeat(input logic [31:0] a);
    logic [127:0] v;
    if (use_ddr) v = ddr[a >> 4]; else begin v = bts[bi]; bi++; end
    nbt++; if (fault == 3 && nbt == 1) v[3] = ~v[3];              // flip bit 3 of row 0's s8 byte
    return v;
  endfunction

  initial begin
    if (!$value$plusargs("CASE=%s", dir)) dir = "../vectors/blk_syn";
    void'($value$plusargs("FAULT=%d", fault)); use_ddr = $test$plusargs("DDR");
    $readmemh({dir, "/desc.hex"}, desc); $readmemh({dir, "/list.hex"}, lst); $readmemh({dir, "/x.hex"}, xv);
    for (int i = 0; i < MAXR; i++) er[i] = 'x; for (int i = 0; i < MAXB; i++) ey[i] = 'x;
    $readmemh({dir, "/reads.hex"}, er); $readmemh({dir, "/y.hex"}, ey);
    if (use_ddr) $readmemh({dir, "/ddr.hex"}, ddr); else $readmemh({dir, "/beats.hex"}, bts);
    while (nyb < MAXB && ey[nyb] !== 48'bx) nyb++; nyb = nyb / 64;          // blocks with data + expected y
    if (desc[0][1:0] != 2'd1 || !desc[0][31]) begin $display("descriptor is not M1 + blk_en"); ear++; end
    din = desc[1][15:0]; ntl = desc[1][31:16]; ng = din / 128; b0 = desc[2]; b1 = desc[3]; b2 = desc[4]; nblk = lst[0];
    for (int q = 0; q < nblk; q++) begin
      int blk, tau, bb; logic signed [63:0] y [0:63];
      blk = lst[q + 1]; tau = blk >> 4; bb = blk & 15; if (fault == 1) bb = (bb + 1) & 15;
      for (int l = 0; l < 64; l++) y[l] = 0;
      for (int g = 0; g < ng; g++) begin
        logic [31:0] a; logic [7:0] s8 [0:63]; logic signed [31:0] acc0 [0:63], acc1 [0:63]; bit sg [0:63];
        a = b2 + tau * ng * 1024 + g * 1024 + 64 * bb;
        if (er[nr] !== {a, 4'd4, 4'd0}) begin ear++; if (ear < 4) $display("read %0d: %h exp %h", nr, {a, 4'd4, 4'd0}, er[nr]); end
        nr++;
        if (q < nyb) for (int w = 0; w < 4; w++) begin logic [127:0] v; v = rdbeat(a + 16 * w); for (int c = 0; c < 16; c++) s8[16 * w + c] = v[8 * c +: 8]; end
        for (int l = 0; l < 64; l++) begin acc0[l] = 0; acc1[l] = 0; sg[l] = 0; end
        for (int j = 128 * g; j < 128 * g + 128; j++) begin
          logic signed [31:0] x; x = $signed(xv[j]);
          for (int pt = 0; pt < 4; pt++) begin
            logic [31:0] off, base; int kind;
            base = (pt < 2) ? b0 : b1; off = (pt % 2) ? 256 : 0;
            if (fault == 2 && pt < 2) off = (pt == 0) ? 256 : 0;
            a = base + tau * din * 512 + j * 512 + off + 16 * bb; kind = pt + 1;
            if (er[nr] !== {a, 4'd1, 4'(kind)}) begin ear++; if (ear < 4) $display("read %0d: %h exp %h", nr, {a, 4'd1, 4'(kind)}, er[nr]); end
            nr++;
            if (q < nyb) begin
              logic [127:0] v; v = rdbeat(a);
              for (int l = 0; l < 64; l++) begin
                logic [1:0] c; c = v[2 * l +: 2];
                case (pt)
                  0: begin sg[l] = c[1]; acc0[l] += c[0] ? (c[1] ? -4 * x : 4 * x) : 0; end
                  1: acc0[l] += sg[l] ? -(32'(c) * x) : 32'(c) * x;
                  2: acc1[l] += 4 * ((c == 1) ? x : (c == 2) ? ((fault == 4) ? 2 * x : -2 * x) : (c == 3) ? -x : 0);
                  3: acc1[l] += 32'(c) * x;
                endcase
              end
            end
          end
        end
        if (q < nyb) for (int l = 0; l < 64; l++) y[l] += $signed({1'b0, s8[l]}) * ((64'(acc0[l]) <<< 4) + 64'(acc1[l]));
      end
      if (q < nyb) for (int l = 0; l < 64; l++)
        if (y[l][47:0] != ey[64 * q + l]) begin ey_err++; if (ey_err < 4) $display("block %0d row %0d: y %0d exp %0d", q, l, y[l], $signed(ey[64 * q + l])); end
    end
    if (er[nr] !== 40'bx) begin ear++; $display("fewer reads generated (%0d) than expected", nr); end
    $display("tb_blkagu %s FAULT %0d: %0d blocks, %0d reads, %0d read mismatches; y checked on %0d blocks (%0d rows), %0d mismatches -> %s",
             dir, fault, nblk, nr, ear, nyb, 64 * nyb, ey_err, (ear || ey_err) ? "FAIL" : "PASS");
    $finish;
  end
endmodule
