// Run 37: testbench of rtl/bs_vu_norm.sv (VU RMSNorm). Runs in Icarus Verilog 12 and in Verilator 5 (--binary --timing).
// +DIR=<case dir> (mem.hex, jobs.hex, chk_a.hex, chk_d.hex from gen_vectors.py), +SEED=<n> random gap between jobs.
// Checks: every expected y beat equal to the golden value, every y beat written exactly once, no write elsewhere,
// busy / done handshake. Prints one JOB line per job (cycles from start to done) and PASS / FAIL.
`timescale 1ns/1ps
module tb_vu_norm;
  localparam int AW = 12, NB = 1 << AW;
  parameter int FAULT = 0;
  logic clk = 1'b0, rst_n = 1'b0;
  always #2 clk = ~clk;

  logic [511:0] mem [NB];
  logic [31:0]  jobs [1 + 9 * 64];
  logic [31:0]  chk_a [1 + NB];
  logic [511:0] chk_d [NB];
  logic         expd [NB];
  int           wcnt [NB];

  logic start = 1'b0, busy, done;
  logic [3:0] n_vec; logic [6:0] nbeat; logic [AW-1:0] h_base, h_stride, g_base, y_base, y_stride; logic [31:0] inv_d, eps;
  logic ra_en, rb_en, w_en; logic [AW-1:0] ra_addr, rb_addr, w_addr; logic [511:0] ra_data, rb_data, w_data;

  bs_vu_norm #(.AW(AW), .FAULT(FAULT)) dut (.*);

  always_ff @(posedge clk) begin            // vector memory: read latency 1, write
    if (ra_en) ra_data <= mem[ra_addr];
    if (rb_en) rb_data <= mem[rb_addr];
    if (w_en) begin mem[w_addr] <= w_data; wcnt[w_addr] <= wcnt[w_addr] + 1; end
  end

  string dir; int seed, nj, nchk, err, t0, cyc, totcyc, gap;
  initial begin
    if (!$value$plusargs("DIR=%s", dir)) begin $display("FAIL: +DIR missing"); $finish; end
    if (!$value$plusargs("SEED=%d", seed)) seed = 1;
    $readmemh({dir, "/mem.hex"}, mem); $readmemh({dir, "/jobs.hex"}, jobs);
    $readmemh({dir, "/chk_a.hex"}, chk_a); $readmemh({dir, "/chk_d.hex"}, chk_d);
    for (int i = 0; i < NB; i++) begin expd[i] = 1'b0; wcnt[i] = 0; end
    nj = jobs[0]; nchk = chk_a[0]; err = 0; totcyc = 0;
    for (int i = 0; i < nchk; i++) expd[chk_a[1 + i]] = 1'b1;
    {n_vec, nbeat, h_base, h_stride, g_base, y_base, y_stride, inv_d, eps} = '0;
    repeat (3) @(posedge clk); rst_n = 1'b1; repeat (2) @(posedge clk);
    for (int j = 0; j < nj; j++) begin
      seed = seed * 1103515245 + 12345; gap = (seed >>> 16) & 3; repeat (gap) @(posedge clk); #0.1;
      if (busy) begin $display("ERROR: busy before job %0d", j); err++; end
      n_vec = jobs[1 + 9 * j][3:0]; nbeat = jobs[2 + 9 * j][6:0];
      h_base = jobs[3 + 9 * j][AW-1:0]; h_stride = jobs[4 + 9 * j][AW-1:0]; g_base = jobs[5 + 9 * j][AW-1:0];
      y_base = jobs[6 + 9 * j][AW-1:0]; y_stride = jobs[7 + 9 * j][AW-1:0]; inv_d = jobs[8 + 9 * j]; eps = jobs[9 + 9 * j];
      start = 1'b1; t0 = $time; @(posedge clk); #0.1 start = 1'b0;
      {n_vec, nbeat, h_base, h_stride, g_base, y_base, y_stride, inv_d, eps} = '1;   // fields must have been latched
      cyc = 0;
      while (!done) begin @(posedge clk); #0.1; cyc++; if (cyc > 100000) begin $display("FAIL: job %0d hangs", j); $finish; end end
      $display("JOB %0d n_vec %0d nbeat %0d cycles %0d", j, jobs[1 + 9 * j], jobs[2 + 9 * j], cyc + 1);
      totcyc += cyc + 1;
    end
    repeat (4) @(posedge clk);
    for (int i = 0; i < nchk; i++) begin
      if (mem[chk_a[1 + i]] !== chk_d[i]) begin
        err++; if (err <= 8) $display("MISMATCH beat %0d: got %h exp %h", chk_a[1 + i], mem[chk_a[1 + i]], chk_d[i]);
      end
      if (wcnt[chk_a[1 + i]] != 1) begin err++; if (err <= 8) $display("WRITE COUNT beat %0d: %0d", chk_a[1 + i], wcnt[chk_a[1 + i]]); end
    end
    for (int i = 0; i < NB; i++) if (!expd[i] && wcnt[i] != 0) begin err++; if (err <= 8) $display("STRAY WRITE beat %0d", i); end
    $display("%s %s: %0d jobs, %0d y beats, %0d cycles, %0d errors (FAULT %0d)", (err == 0) ? "PASS" : "FAIL", dir, nj, nchk, totcyc, err, FAULT);
    $display("tb_vu_norm %s: %0d jobs, %0d errors, FAULT %0d: %s", dir.substr(dir.len() > 40 ? dir.len() - 40 : 0, dir.len() - 1), nj, err, FAULT, (err == 0) ? "PASS" : "FAIL");
    $finish;
  end
endmodule
