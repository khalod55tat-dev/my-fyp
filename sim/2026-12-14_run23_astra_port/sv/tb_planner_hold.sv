// Run 23 (Astra port 3): planner retirement under Plan-RAM back-pressure. Drives rtl/bs_planner.sv directly with a
// case's tier map (4 columns per beat), accepts plan words with p_ready = 1 except that the word carrying 'last' is
// refused for HOLD (default 100) cycles. Checks: every accepted word = plan.hex, done pulses exactly once and not
// before the last word was accepted, busy stays high until then, empty never pulses for a non-empty plan.
// Usage: vvp tb_planner_hold +CASE=<dir> [+HOLD=n]  (+HOLD=0: plain run)
`timescale 1ns/1ps
module tb_planner_hold;
  logic clk = 0, rst_n = 0; always #2 clk = ~clk;
  logic start = 0, t_valid = 0, t_ready, t_last = 0, p_valid, p_ready = 1, busy, done, empty;
  logic [1:0] mode; logic [2:0] theta; logic [7:0] t_data = 0; logic [31:0] p_word;
  bs_planner #(.CPC(4), .G(128)) dut (.clk, .rst_n, .start, .mode, .theta, .t_valid, .t_ready, .t_data, .t_last,
    .p_valid, .p_ready, .p_word, .busy, .done, .empty);
  logic [31:0] desc [0:7]; logic [3:0] tiers [0:4095]; logic [31:0] eplan [0:8191];
  int hold = 100, d_in, n_plan = 0, acc = 0, err = 0, ndone = 0, nempty = 0, held = 0, tb_i = 0; longint cyc = 0, acc_last = -1, done_cyc = -1;
  string cdir;
  initial begin
    if (!$value$plusargs("CASE=%s", cdir)) cdir = "../../2026-12-06_run8_golden_vectors/vectors/syn_m1_d256";
    void'($value$plusargs("HOLD=%d", hold));
    $readmemh({cdir, "/desc.hex"}, desc); $readmemh({cdir, "/tiers.hex"}, tiers); $readmemh({cdir, "/plan.hex"}, eplan);
    begin int stop; stop = 0; for (int e = 0; e < 8192; e++) if (!stop) begin n_plan++; if (eplan[e][6]) stop = 1; end end
    mode = desc[0][1:0]; theta = desc[0][5:3]; d_in = desc[1][15:0];
    repeat (3) @(negedge clk); rst_n = 1; @(negedge clk); start = 1; @(negedge clk); start = 0;
    while (cyc < 200000 && !(ndone > 0 && cyc > done_cyc + 200)) begin
      // tier stream source
      t_valid = (tb_i < d_in / 4);
      for (int k = 0; k < 4; k++) t_data[2*k +: 2] = tiers[(4*tb_i + k) % 4096][1:0];
      t_last = (tb_i == d_in / 4 - 1);
      // plan sink: refuse the 'last' word for hold cycles
      if (p_valid && p_word[6] && held < hold) begin p_ready = 0; held++; end else p_ready = 1;
      #0.5;
      if (p_valid && p_ready) begin
        if (p_word !== eplan[acc]) begin err++; if (err < 6) $display("entry %0d = %h exp %h", acc, p_word, eplan[acc]); end
        if (p_word[6]) acc_last = cyc;
        acc++;
      end
      if (done) begin ndone++; done_cyc = cyc; if (acc_last < 0) begin err++; $display("done at %0d before the last word was accepted", cyc); end end
      if (empty) nempty++;
      if (!busy && acc_last < 0 && cyc > 2 && held > 0) begin err++; if (err < 6) $display("busy low at %0d with the last word pending", cyc); end
      if (t_valid && t_ready) tb_i++;
      @(posedge clk); cyc++; @(negedge clk);
    end
    if (acc != n_plan) begin err++; $display("accepted %0d entries exp %0d", acc, n_plan); end
    if (ndone != 1) begin err++; $display("done pulses %0d", ndone); end
    if (nempty != 0) begin err++; $display("empty pulses %0d", nempty); end
    $display("tb_planner_hold %s HOLD %0d: %0d entries, last accepted at %0d, done at %0d, %0d errors -> %s",
             cdir, hold, acc, acc_last, done_cyc, err, err ? "FAIL" : "PASS");
    $finish;
  end
endmodule
