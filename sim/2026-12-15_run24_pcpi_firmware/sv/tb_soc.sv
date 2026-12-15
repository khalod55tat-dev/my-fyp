// Run 24: testbench for rtl/bs_soc.sv (PicoRV32 + bs_pcpi + firmware BRAM + scratchpad + bs_core). Only the 4 HP
// ports (Run-12 randomised AXI read-slave BFM over the combined layer DRAM image) are modelled; the firmware
// (fw/main.c, built into <case>/fw.hex) does everything else through the PCPI instructions.
// Checks:
//   - every y row bs_core writes = golden y of the descriptor running (order.hex, by job_done count), each row once
//     per descriptor;
//   - every mailbox record (17 words) against expect.hex: status, BEATS_TOTAL, AXI_TXN, JOBS, the firmware's CRC-32
//     of each y region; job ids 1, 2, ...;
//   - no CPU trap, the end marker 0xB5FFFFFF arrives, AXI protocol (BFM).
// Usage: vvp tb_soc +CASE=<dir> [+MB=<mailbox log>] [+PROG progress every 0.5 M cycles] [+STOPERR stop after the first failing record] [Run-12 BFM args +SEED= +PAR= +PRV= +LMIN= +LMAX=]
// Faults: -Ptb_soc.FAULT_PCPI=1 (bs.wait does not wait), 2 (bs.cfg address one word off), 3 (bs.run job id not counted)
`timescale 1ns/1ps
module tb_soc;
  parameter int FAULT_PCPI = 0;
  localparam int MAXW = 1 << 20, NREC = 7, RECW = 17;
  logic [127:0] mem [0:MAXW-1];
  `include "axi_rd_bfm.svh"
  logic clk = 0, rst_n = 0;
  always #2 clk = ~clk;
  logic mb_we, trap, irq_o, err_o; logic [31:0] mb_wdata;
  logic [3:0] d_arvalid, d_arready = 0, d_rvalid = 0, d_rready, d_rlast = 0; logic [7:0] d_rresp = 0;
  logic [159:0] d_araddr; logic [31:0] d_arlen; logic [511:0] d_rdata = 0;
  logic v_valid; logic [511:0] v_data;
  string cdir, mbf;
  bs_soc #(.FW_HEX("fw.hex"), .FAULT_PCPI(FAULT_PCPI)) dut (
    .clk, .rst_n, .mb_we, .mb_wdata, .trap, .irq(irq_o), .err(err_o),
    .arvalid(d_arvalid), .arready(d_arready), .araddr(d_araddr), .arlen(d_arlen),
    .rvalid(d_rvalid), .rready(d_rready), .rdata(d_rdata), .rlast(d_rlast), .rresp(d_rresp),
    .v_valid, .v_ready(1'b1), .v_data);

  logic [47:0] ey [0:4*8192-1]; logic [31:0] order [0:15]; logic [31:0] expect_w [0:NREC*7-1];
  int ywr [0:15][0:8191];
  int err = 0, ndesc = 0, njd = 0, nmb = 0, rec = 0, wi = 0, done = 0, nrows [0:3];
  logic [31:0] rw [0:RECW-1];
  longint mb_cyc [0:NREC-1];
  integer fmb;

  int seed0;
  initial begin
    int limit;
    bfm_args(); seed0 = seed;
    if (!$value$plusargs("CASE=%s", cdir)) cdir = "../../../work/run24/L13_N3.0";
    $readmemh({cdir, "/ddr.hex"}, mem);
    for (int g = 0; g < 4; g++) begin
      for (int r = 0; r < 8192; r++) ey[8192*g + r] = 'x;
      case (g) 0: $readmemh({cdir, "/y0.hex"}, ey, 0); 1: $readmemh({cdir, "/y1.hex"}, ey, 8192);
               2: $readmemh({cdir, "/y2.hex"}, ey, 16384); default: $readmemh({cdir, "/y3.hex"}, ey, 24576); endcase
      nrows[g] = 0; for (int r = 0; r < 8192; r++) if (ey[8192*g + r] !== 48'bx) nrows[g] = r + 1;
    end
    for (int i = 0; i < 16; i++) order[i] = 'x;
    $readmemh({cdir, "/order.hex"}, order); $readmemh({cdir, "/expect.hex"}, expect_w);
    for (int i = 0; i < 16; i++) if (order[i] !== 32'bx) ndesc = i + 1;
    for (int i = 0; i < 16; i++) for (int r = 0; r < 8192; r++) ywr[i][r] = 0;
    if (!$value$plusargs("MB=%s", mbf)) mbf = "";
    if (mbf != "") fmb = $fopen(mbf, "w");
    repeat (3) @(negedge clk); rst_n = 1;
    bfm_reset(); cyc = 0; limit = 40_000_000;
    while (!done && cyc < limit) begin
      for (int s = 0; s < NP; s++) begin arvalid[s] = d_arvalid[s]; araddr[s] = d_araddr[40*s +: 40]; arlen[s] = d_arlen[8*s +: 8]; end
      bfm_drive();
      for (int s = 0; s < NP; s++) begin d_arready[s] = arready[s]; d_rvalid[s] = rvalid[s]; d_rdata[128*s +: 128] = rdata[s];
        d_rlast[s] = rlast[s]; d_rresp[2*s +: 2] = rresp[s]; end
      #0.5;
      for (int s = 0; s < NP; s++) rready[s] = d_rready[s];
      // y rows written by bs_core: descriptor index = completed descriptors so far
      if (dut.sb_we) begin
        if (njd >= ndesc) begin err++; $display("y write after the last expected descriptor"); end
        else for (int k = 0; k < 4; k++) begin
          int a, r, g; longint v, e;
          g = order[njd][19:16]; a = dut.sb_addr + 16 * k; r = a - order[njd][15:0];
          v = $signed(dut.sb_wdata[36*k +: 36]); e = (r >= 0 && r < 8192) ? $signed(ey[8192*g + r]) : 0;
          if (r < 0 || r >= nrows[g]) begin err++; if (err < 8) $display("desc %0d: y row %0d out of range", njd, r); end
          else begin ywr[njd][r]++; if (v != e) begin err++; if (err < 8) $display("desc %0d (group %0d): y[%0d] = %0d exp %0d", njd, g, r, v, e); end end
        end
      end
      if (dut.job_done) njd++;
      if (dut.is_sp && dut.acc && dut.busy) begin err++; $display("CPU scratchpad access while the engine is busy"); end
      if (trap) begin err++; $display("CPU trap at cycle %0d (pc %h)", cyc, dut.u_cpu.reg_pc); done = 1; end
      if (mb_we) begin
        if (mbf != "") $fwrite(fmb, "%08x\n", mb_wdata);
        if (mb_wdata == 32'hB5FFFFFF) done = 1;
        else begin
          rw[wi] = mb_wdata; wi++;
          if (wi == RECW) begin
            wi = 0; mb_cyc[rec] = cyc;
            if (rw[0] != (32'hB5000000 | rec)) begin err++; $display("record %0d header %h", rec, rw[0]); end
            if (rw[1] != rec + 1) begin err++; $display("record %0d job id %0d", rec, rw[1]); end
            if (rw[2] != expect_w[7*rec]) begin err++; $display("record %0d status %h exp %h", rec, rw[2], expect_w[7*rec]); end
            if (rw[3] != expect_w[7*rec+1]) begin err++; $display("record %0d BEATS_TOTAL %0d exp %0d", rec, rw[3], expect_w[7*rec+1]); end
            if (rw[4] != expect_w[7*rec+2]) begin err++; $display("record %0d AXI_TXN %0d exp %0d", rec, rw[4], expect_w[7*rec+2]); end
            if (rw[5] != expect_w[7*rec+3]) begin err++; $display("record %0d JOBS %0d exp %0d", rec, rw[5], expect_w[7*rec+3]); end
            for (int c = 0; c < 3; c++) if (rw[14+c] != expect_w[7*rec+4+c]) begin err++; $display("record %0d CRC%0d %h exp %h", rec, c, rw[14+c], expect_w[7*rec+4+c]); end
            $display("record %0d: job %0d status %h beats %0d txn %0d jobs %0d busy %0d front %0d stall_dram %0d slice_idle %0d | copy %0d cfg+run %0d run->wait-return %0d stat %0d | crc %h %h %h",
                     rec, rw[1], rw[2], rw[3], rw[4], rw[5], rw[6], rw[7], rw[8], rw[9], rw[10], rw[11], rw[12], rw[13], rw[14], rw[15], rw[16]);
            rec++;
            if (err > 0 && $test$plusargs("STOPERR")) done = 1;
          end
        end
      end
      if (cyc % 500000 == 0 && $test$plusargs("PROG")) $display("[%0d] desc %0d rec %0d busy %0d pc %h", cyc, njd, rec, dut.busy, dut.u_cpu.reg_pc);
      @(posedge clk);
      bfm_update();
      cyc++;
      @(negedge clk);
    end
    if (!done) begin err++; $display("TIMEOUT at cycle %0d", cyc); end
    if (rec != NREC) begin err++; $display("records %0d exp %0d", rec, NREC); end
    if (njd != ndesc) begin err++; $display("descriptors completed %0d exp %0d", njd, ndesc); end
    for (int i = 0; i < ndesc; i++) for (int r = 0; r < nrows[order[i][19:16]]; r++)
      if (ywr[i][r] != 1) begin err++; if (err < 12) $display("desc %0d: row %0d written %0d times", i, r, ywr[i][r]); end
    err += bfm_err;
    if (mbf != "") $fclose(fmb);
    $display("tb_soc %s FAULT_PCPI %0d seed %0d LAT %0d-%0d: %0d cycles, %0d records, %0d descriptors, %0d mismatches -> %s",
             cdir, FAULT_PCPI, seed0, lmin, lmax, cyc, rec, njd, err, err ? "FAIL" : "PASS");
    $finish;
  end
endmodule
