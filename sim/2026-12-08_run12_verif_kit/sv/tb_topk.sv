// Run 12: LM-head top-K tracker check (A3 §6.6). Independent SystemVerilog reference of the key transform, the tie rule
// and the selection; it streams the rows in order (4 per cycle, like the tile-end reduce) through a K-entry tracker kept
// as a sorted array (functionally equal to the BRAM min-heap + pre-filter of the spec) and compares with topk.hex.
//   MODE=u (default, uniform-S head): ok = y_int + 2^35 computed here from y.hex
//   MODE=f (per-row S fallback): ok = ~bits(f) if f < 0 else bits(f) | 2^31, from key.hex (fp32(y_int*S_i) of the FP IP)
// Compared value: {ok, ~row[17:0]}; the larger wins, so equal keys go to the lower row.
// Usage: vvp tb_topk +CASE=<dir> +K=<K> [+MODE=f] [+FAULT=1: break the tie rule]
`timescale 1ns/1ps
module tb_topk;
  localparam int MAXV = 151936, MAXK = 512;
  logic [47:0] ey [0:MAXV-1];
  logic [31:0] ekey [0:MAXV-1];
  logic [63:0] etop [0:MAXK-1];
  logic [57:0] tv [0:MAXK-1];          // tracker entries {ok[39:0], ~row[17:0]}, sorted descending
  int K = 128, n = 0, cnt = 0, err = 0, fault = 0, inserts = 0;
  string dir, mode;

  function automatic logic [39:0] okey(input int i);
    if (mode == "f") return (ekey[i][31]) ? {8'b0, ~ekey[i]} : {8'b0, ekey[i] | 32'h8000_0000};
    return 40'($signed(ey[i][35:0])) + 40'h8_0000_0000;
  endfunction

  initial begin
    if (!$value$plusargs("CASE=%s", dir)) dir = "../vectors/topk_ties";
    void'($value$plusargs("K=%d", K)); if (!$value$plusargs("MODE=%s", mode)) mode = "u"; void'($value$plusargs("FAULT=%d", fault));
    for (int i = 0; i < MAXV; i++) ey[i] = 'x;
    $readmemh({dir, "/y.hex"}, ey); if (mode == "f") $readmemh({dir, "/key.hex"}, ekey);
    $readmemh({dir, "/topk.hex"}, etop);
    while (n < MAXV && ey[n] !== 48'bx) n++;
    for (int i = 0; i < n; i++) begin
      logic [57:0] v; int p;
      v = {okey(i), ~18'(i)};
      if (fault == 1) v = {okey(i), 18'(i)};                       // wrong tie rule: higher row wins
      if (cnt < K || v > tv[cnt - 1]) begin                       // pre-filter vs threshold (= current minimum)
        p = (cnt < K) ? cnt : K - 1;
        while (p > 0 && tv[p - 1] < v) begin tv[p] = tv[p - 1]; p--; end
        tv[p] = v; if (cnt < K) cnt++; else inserts++;
      end
    end
    for (int k = 0; k < K; k++) begin
      int row; logic [39:0] ok; row = (~tv[k][17:0]) & 18'h3ffff; ok = tv[k][57:18];
      if (fault == 1) row = tv[k][17:0];
      if (row != etop[k][57:40] || ok != etop[k][39:0]) begin err++; if (err < 4) $display("rank %0d: row %0d key %h exp row %0d key %h", k, row, ok, etop[k][57:40], etop[k][39:0]); end
    end
    $display("tb_topk %s MODE %s K %0d FAULT %0d: %0d rows, %0d replacements after the fill, %0d mismatches -> %s", dir, mode, K, fault, n, inserts, err, err ? "FAIL" : "PASS");
    $finish;
  end
endmodule
