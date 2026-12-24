// bs_spad.sv -- 64 KB scratchpad of the KV260 board layer: 4 banks x 2 048 x 64 b (same map as rtl/bs_soc.sv).
//   64-b word q lives in bank q[5:4] at index {q[12:6], q[3:0]}, so the 4 result rows r + 16k that bs_core writes in one
//   cycle land in 4 different banks.
//   Read: one 32-b word per cycle, data in the next cycle (engine descriptor / x reads, or the host).
//   Write, by priority: 4 result rows (y_we), one 64-b result word (k_we, LM head), a host 32-b word with byte strobes.
// y_a must have y_a[5:4] = 0 (bs_dcheck requires a 64-word aligned y_dst for normal descriptors): then row k always goes
// to bank k and all four banks use the same index, so no 4 x 4 steering network is needed (steering result of the drain
// study in Khalid's BitSieve-FPGA-LLM-Decoding repository; bs_soc keeps the general version).
`timescale 1ns/1ps
module bs_spad (
  input  logic          clk,
  // read (32-b word address)
  input  logic          re,
  input  logic [13:0]   ra,
  output logic [31:0]   rd,
  // engine: 4 rows (first row's 64-b word address)
  input  logic          y_we,
  input  logic [12:0]   y_a,
  input  logic [4*36-1:0] y_d,
  // engine: one 64-b word
  input  logic          k_we,
  input  logic [12:0]   k_a,
  input  logic [63:0]   k_d,
  // host: 32-b word address + strobes
  input  logic          h_we,
  input  logic [13:0]   h_a,
  input  logic [3:0]    h_be,
  input  logic [31:0]   h_d
);
  logic [10:0] wi;
  logic [7:0]  be [0:3];
  logic [63:0] wd [0:3];
  always_comb begin
    wi = y_we ? {y_a[12:6], y_a[3:0]} : k_we ? {k_a[12:6], k_a[3:0]} : {h_a[13:7], h_a[4:1]};
    for (int b = 0; b < 4; b++) begin
      be[b] = 8'd0;
      wd[b] = y_we ? {{28{y_d[36*b + 35]}}, y_d[36*b +: 36]} : k_we ? k_d : {h_d, h_d};
      if (y_we) be[b] = 8'hFF;
      else if (k_we) begin if (k_a[5:4] == 2'(b)) be[b] = 8'hFF; end
      else if (h_we && h_a[6:5] == 2'(b)) be[b] = h_a[0] ? {h_be, 4'd0} : {4'd0, h_be};
    end
  end
  logic [63:0] q [0:3];
  logic [1:0]  bq; logic hq;
  genvar g;
  generate for (g = 0; g < 4; g++) begin : g_bank
    (* ram_style = "block" *) logic [63:0] ram [0:2047];
    always_ff @(posedge clk) begin
      for (int i = 0; i < 8; i++) if (be[g][i]) ram[wi][8*i +: 8] <= wd[g][8*i +: 8];
    end
    always_ff @(posedge clk) if (re) q[g] <= ram[{ra[13:7], ra[4:1]}];
  end endgenerate
  always_ff @(posedge clk) if (re) begin bq <= ra[6:5]; hq <= ra[0]; end
  assign rd = hq ? q[bq][63:32] : q[bq][31:0];
endmodule
