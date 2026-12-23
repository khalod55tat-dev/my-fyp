// Run 34: testbench for firmware runs of the ONE-DESCRIPTOR LM head (pass 1 + pass 2, w0.refine_en) through
// rtl/bs_soc.sv (PicoRV32 + bs_pcpi + CSRs at 0x1100_0000 incl. RQ_BASE / RSC_BASE / RSX / RINVT + bs_core with REFINE).
// Only the 4 HP ports are modelled (Run-12 randomised AXI read-slave BFM over the case DRAM image + the sparse pass-2
// records rfd.hex); the firmware (fw/main_refine.c -> <case>/fw.hex) does everything else.
// Checks:
//   - every result word bs_core writes (sk_we) for the running descriptor, at y_dst + i:
//       i <  K       tracker word i       = tk<f>.hex[i]   (set and order)
//       i <  2K      refine word i - K    = rw<f>.hex[i-K] ({row, z}, bit-exact)
//       i == 2K      token word           = {row, score} of tw<f>.hex
//       i == 2K + 1  [31:0] = z of tw<f>.hex ([63:32] = pass-2 cycles, reported)
//     each of the 2K + 2 words exactly once; no y-row write (sb_we); no result word for a rejected descriptor;
//   - every mailbox record (16 words) against expect.hex: status, BEATS_TOTAL, AXI_TXN, JOBS, the firmware's check word
//     over the 2K + 1 result words, token row, score, z; job ids 1, 2, ...;
//   - no CPU scratchpad access / CSR write while the engine is busy, no trap, end marker 0xB5FFFFFF, AXI protocol (BFM).
// Usage: vvp tb_soc_refine +CASE=<dir> [+DDR=<pass-1 image>] [+MB=<log>] [+PROG] [+STOPERR] [BFM: +SEED= +PAR= +PRV= +LMIN= +LMAX=]
// Parameters: MAXW (2^21 synthetic, 2^24 real), FAULT_PCPI 1..3, FAULT_CSR 1..8 (bs_soc; 5..8 = Run-34 pass-2 CSR faults).
`timescale 1ns/1ps
module tb_soc_refine;
  parameter int FAULT_PCPI = 0;
  parameter int FAULT_CSR  = 0;
  parameter int MAXW = 1 << 21;
  localparam int RECW = 16, MAXREC = 16, MAXK = 512, MAXF = 8;
  logic [127:0] mem [0:MAXW-1];
  `include "axi_rd_bfm.svh"
  logic clk = 0, rst_n = 0;
  always #2 clk = ~clk;
  logic mb_we, trap, irq_o, err_o; logic [31:0] mb_wdata;
  logic [3:0] d_arvalid, d_arready = 0, d_rvalid = 0, d_rready, d_rlast = 0; logic [7:0] d_rresp = 0;
  logic [159:0] d_araddr; logic [31:0] d_arlen; logic [511:0] d_rdata = 0;
  logic v_valid; logic [511:0] v_data;
  string cdir, mbf, ddrf;
  bs_soc #(.FW_HEX("fw.hex"), .FAULT_PCPI(FAULT_PCPI), .FAULT_CSR(FAULT_CSR)) dut (
    .clk, .rst_n, .mb_we, .mb_wdata, .trap, .irq(irq_o), .err(err_o),
    .arvalid(d_arvalid), .arready(d_arready), .araddr(d_araddr), .arlen(d_arlen),
    .rvalid(d_rvalid), .rready(d_rready), .rdata(d_rdata), .rlast(d_rlast), .rresp(d_rresp),
    .v_valid, .v_ready(1'b1), .v_data);

  logic [63:0] etk [0:MAXF*MAXK-1]; logic [63:0] erw [0:MAXF*MAXK-1]; logic [31:0] etw [0:MAXF*3-1];
  logic [31:0] order [0:MAXF-1]; logic [31:0] expect_w [0:MAXREC*8-1];
  int kwr [0:MAXF-1][0:2*MAXK+1];
  int err = 0, ndesc = 0, njd = 0, rec = 0, wi = 0, done = 0, nrec = 0, nsb = 0, nsk_bad = 0;
  logic [31:0] rw [0:RECW-1];
  longint t_start [0:MAXF-1], t_done [0:MAXF-1], t_tok [0:MAXF-1]; longint p2c [0:MAXF-1];
  integer fmb;
  int seed0;
  initial begin
    int limit;
    bfm_args(); seed0 = seed;
    if (!$value$plusargs("CASE=%s", cdir)) cdir = "../vectors/syn_soc";
    if (!$value$plusargs("DDR=%s", ddrf)) ddrf = {cdir, "/ddr.hex"};
    $readmemh(ddrf, mem); $readmemh({cdir, "/rfd.hex"}, mem);
    for (int i = 0; i < MAXF; i++) order[i] = 'x;
    $readmemh({cdir, "/order.hex"}, order);
    for (int i = 0; i < MAXREC*8; i++) expect_w[i] = 'x;
    $readmemh({cdir, "/expect.hex"}, expect_w);
    for (int i = 0; i < MAXREC; i++) if (expect_w[8*i] !== 32'bx) nrec = i + 1;
    for (int i = 0; i < MAXF; i++) if (order[i] !== 32'bx) begin
      ndesc = i + 1;
      $readmemh($sformatf("%s/tk%0d.hex", cdir, i), etk, MAXK*i);
      $readmemh($sformatf("%s/rw%0d.hex", cdir, i), erw, MAXK*i);
      $readmemh($sformatf("%s/tw%0d.hex", cdir, i), etw, 3*i);
    end
    for (int i = 0; i < MAXF; i++) begin p2c[i] = -1; t_tok[i] = -1; for (int r = 0; r < 2*MAXK+2; r++) kwr[i][r] = 0; end
    if (!$value$plusargs("MB=%s", mbf)) mbf = "";
    if (mbf != "") fmb = $fopen(mbf, "w");
    repeat (3) @(negedge clk); rst_n = 1;
    bfm_reset(); cyc = 0; limit = 60_000_000;
    while (!done && cyc < limit) begin
      for (int s = 0; s < NP; s++) begin arvalid[s] = d_arvalid[s]; araddr[s] = d_araddr[40*s +: 40]; arlen[s] = d_arlen[8*s +: 8]; end
      bfm_drive();
      for (int s = 0; s < NP; s++) begin d_arready[s] = arready[s]; d_rvalid[s] = rvalid[s]; d_rdata[128*s +: 128] = rdata[s];
        d_rlast[s] = rlast[s]; d_rresp[2*s +: 2] = rresp[s]; end
      #0.5;
      for (int s = 0; s < NP; s++) rready[s] = d_rready[s];
      if (dut.sb_we) nsb++;
      if (dut.sk_we) begin
        if (njd >= ndesc || !dut.busy) begin err++; nsk_bad++; if (nsk_bad < 4) $display("result word at %h outside an expected descriptor run", dut.sk_addr); end
        else begin
          int f, K, i; f = order[njd][19:16]; K = order[njd][31:20]; i = dut.sk_addr - order[njd][15:0];
          if (i < 0 || i > 2*K + 1) begin err++; if (err < 8) $display("desc %0d: result word index %0d out of range", njd, i); end
          else begin
            kwr[njd][i]++;
            if (i < K) begin
              if (dut.sk_wdata !== etk[MAXK*f + i]) begin err++; if (err < 8) $display("desc %0d: tracker word %0d = %h exp %h", njd, i, dut.sk_wdata, etk[MAXK*f + i]); end
            end else if (i < 2*K) begin
              if (dut.sk_wdata !== erw[MAXK*f + i - K]) begin err++; if (err < 8) $display("desc %0d: refine word %0d = %h exp %h", njd, i - K, dut.sk_wdata, erw[MAXK*f + i - K]); end
            end else if (i == 2*K) begin
              t_tok[njd] = cyc;
              if (dut.sk_wdata !== {14'd0, etw[3*f][17:0], etw[3*f+1]}) begin err++; $display("desc %0d: token word %h exp row %0d score %h", njd, dut.sk_wdata, etw[3*f], etw[3*f+1]); end
            end else begin
              p2c[njd] = dut.sk_wdata[63:32];
              if (dut.sk_wdata[31:0] !== etw[3*f+2]) begin err++; $display("desc %0d: token z %h exp %h", njd, dut.sk_wdata[31:0], etw[3*f+2]); end
            end
          end
        end
      end
      if (dut.cmd_run && !dut.busy && njd < MAXF) t_start[njd] = cyc;
      if (dut.job_done) begin if (njd < MAXF) t_done[njd] = cyc; njd++; end
      if (dut.is_sp && dut.acc && dut.busy) begin err++; $display("CPU scratchpad access while the engine is busy"); end
      if (dut.cs_we && dut.busy) begin err++; $display("CSR write while the engine is busy"); end
      if (trap) begin err++; $display("CPU trap at cycle %0d (pc %h)", cyc, dut.u_cpu.reg_pc); done = 1; end
      if (mb_we) begin
        if (mbf != "") $fwrite(fmb, "%08x\n", mb_wdata);
        if (mb_wdata == 32'hB5FFFFFF) done = 1;
        else begin
          rw[wi] = mb_wdata; wi++;
          if (wi == RECW) begin
            wi = 0;
            if (rw[0] != (32'hB7000000 | rec)) begin err++; $display("record %0d header %h", rec, rw[0]); end
            if (rw[1] != rec + 1) begin err++; $display("record %0d job id %0d", rec, rw[1]); end
            for (int k = 0; k < 8; k++) begin
              if (rw[k + 2] != expect_w[8*rec + k]) begin err++; $display("record %0d field %0d = %h exp %h", rec, k, rw[k + 2], expect_w[8*rec + k]); end
            end
            $display("record %0d: job %0d status %h beats %0d txn %0d jobs %0d check %h row %0d score %h z %h | p2cyc %0d ins %0d | csr %0d polls %0d cfg+run %0d run->wait %0d",
                     rec, rw[1], rw[2], rw[3], rw[4], rw[5], rw[6], rw[7], rw[8], rw[9], rw[10], rw[11], rw[12], rw[13], rw[14], rw[15]);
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
    if (rec != nrec) begin err++; $display("records %0d exp %0d", rec, nrec); end
    if (njd != ndesc) begin err++; $display("descriptors completed %0d exp %0d", njd, ndesc); end
    if (nsb != 0) begin err++; $display("%0d y-row writes during head descriptors", nsb); end
    for (int i = 0; i < ndesc; i++) for (int r = 0; r < 2*order[i][31:20] + 2; r++)
      if (kwr[i][r] != 1) begin err++; if (err < 12) $display("desc %0d: result word %0d written %0d times", i, r, kwr[i][r]); end
    err += bfm_err;
    if (mbf != "") $fclose(fmb);
    for (int i = 0; i < njd && i < MAXF; i++)
      $display("desc %0d: K %0d y_dst %0d bs.run -> token word %0d cycles, -> job_done %0d cycles, pass-2 cycles %0d", i, order[i][31:20], order[i][15:0],
               t_tok[i] - t_start[i], t_done[i] - t_start[i], p2c[i]);
    $display("tb_soc_refine %s FAULT_PCPI %0d FAULT_CSR %0d seed %0d LAT %0d-%0d: %0d cycles, %0d records, %0d descriptors, %0d mismatches -> %s",
             cdir, FAULT_PCPI, FAULT_CSR, seed0, lmin, lmax, cyc, rec, njd, err, err ? "FAIL" : "PASS");
    $finish;
  end
endmodule
