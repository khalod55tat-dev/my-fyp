// Run 32: testbench for the whole two-pass LM head in ONE descriptor through rtl/bs_core.sv (w0.topk_en + refine_en):
// descriptor -> front-end -> planner -> engine (4 slices on the Run-12 randomised AXI BFM) -> reduce -> bs_gumbel ->
// bs_topk -> (tracker word to the scratchpad + row to bs_refine) -> pass-2 reads on the same 4 HP ports -> refine words
// -> token words. Only the scratchpad and the 4 HP ports are modelled; everything else is RTL.
// Gumbel cases: GSEED (g_seed_load pulse), TOK, GSCALE, GSH written, then bs.cfg / bs.run at once (START waits for rk_ok).
// The pass-2 CSRs (RQ_BASE, RSC_BASE, RSX, RINVT) are driven from rf.hex.
// Checks: every tier word / Plan RAM write (as Run 29), no port-B y row, exactly 2K + 2 result words, each address once:
//   y_dst + i = topk.hex[i] (tracker words, set and order), y_dst + K + i = exp.hex[i] (refine {row, z}, bit-exact),
//   y_dst + 2K = {row, score} and y_dst + 2K + 1 [31:0] = z of tok.hex (the [63:32] pass-2 cycle count is reported);
//   counters BEATS_TOTAL = pass-1 + pass-2 golden beats, AXI_TXN = pass-1 + pass-2 golden reads, BEATS_PLANNED = pass-1
//   beats, JOBS 1, one irq; no AR on any port before the engine finished (mux) is implied by the read counts; BFM protocol.
// Usage: vvp tb_head2 +CASE=<dir> [+DDR=<pass-1 image>] [+SBR=<% port-B ready>] [+CSV=<file>] [BFM: +SEED= +PAR= +PRV= +LMIN= +LMAX=]
//   +BAD=n (descriptor / CSR must be rejected: err, irq, no read, no write, JOBS 0): 10 refine_en without topk_en,
//     11 d_in = 512 with refine_en, 12 RQ_BASE not 1 KB aligned, 13 RSC_BASE not 16-B aligned
//   +LIMIT=<cycles>: timeout (default 40 (beats + 20000) + 400 K + 200000)
//   +P2ERR: the 3rd R beat of port 1 after the engine finished returns SLVERR -> err, irq, JOBS 1, no hang, results after
//     the error discarded
// Faults: -Ptb_head2.FAULT_CTL=9..13 (Run-32 bs_core faults); big images: -Ptb_head2.MAXW=16777216
`timescale 1ns/1ps
module tb_head2;
  parameter int FAULT_CTL = 0;
  parameter int MAXW = 1 << 20;
  parameter     ROMF = "bs_gumbel_rom.hex";
  localparam int MAXD = 4096, MAXE = 8192, MAXK = 512;
  logic [127:0] mem [0:MAXW-1];
  `include "axi_rd_bfm.svh"
  logic clk = 0, rst_n = 0;
  always #2 clk = ~clk;
  logic cmd_cfg = 0, cmd_run = 0, busy, irq, job_done, err_o; logic [15:0] cmd_addr = 0; logic [3:0] stat_sel = 0; logic [63:0] stat_data;
  logic sa_re, sb_we, sk_we, sb_ready = 1; logic [15:0] sa_addr, sb_addr, sk_addr; logic [31:0] sa_rdata = 0; logic [143:0] sb_wdata;
  logic [63:0] sk_wdata;
  logic [63:0] g_seed = 0; logic g_seed_load = 0, g_rk_ok; logic [13:0] g_tok = 0; logic [17:0] g_scale = 0; logic [4:0] g_sh = 0;
  logic [31:0] rf_qbase = 0, rf_scbase = 0, rf_sx = 0, rf_invt = 0;
  logic [3:0] d_arvalid, d_arready = 0, d_rvalid = 0, d_rready, d_rlast = 0; logic [7:0] d_rresp = 0;
  logic [159:0] d_araddr; logic [31:0] d_arlen; logic [511:0] d_rdata = 0;
  logic v_valid, v_ready = 1; logic [511:0] v_data;
  bs_core #(.ROM_FILE(ROMF), .FAULT_CTL(FAULT_CTL)) dut (
    .clk, .rst_n, .cmd_cfg, .cmd_addr, .cmd_run, .busy, .irq, .job_done, .stat_sel, .stat_data,
    .sa_re, .sa_addr, .sa_rdata, .sb_we, .sb_addr, .sb_wdata, .sb_ready, .rresp(d_rresp),
    .sk_we, .sk_addr, .sk_wdata, .g_seed, .g_seed_load, .g_rk_ok, .g_tok, .g_scale, .g_sh,
    .rf_qbase, .rf_scbase, .rf_sx, .rf_invt,
    .arvalid(d_arvalid), .arready(d_arready), .araddr(d_araddr), .arlen(d_arlen),
    .rvalid(d_rvalid), .rready(d_rready), .rdata(d_rdata), .rlast(d_rlast), .v_valid, .v_ready, .v_data, .err(err_o));

  localparam logic [15:0] XSRC = 16'h1000, YDST = 16'h2000;
  logic [31:0] spa [0:65535]; int kwr [0:2*MAXK+1];
  logic [31:0] desc [0:7]; logic [7:0] xm [0:MAXD-1]; logic [3:0] etier [0:MAXD-1]; logic [31:0] eplan [0:MAXE-1];
  logic [63:0] etk [0:MAXK-1]; logic [63:0] ex [0:MAXK-1]; logic [31:0] et [0:2]; logic [31:0] cnt [0:2]; logic [31:0] csr [0:4];
  logic [31:0] rfc [0:3];
  logic re_q = 0; logic [15:0] addr_q = 0; int idle_n = 0;
  int bad = 0, n_plan = 0, err = 0, nirq = 0, njd = 0, tw = 0, pw = 0, nsk = 0, sbr = 100, K, gum, d_in, n_tiles, p2err = 0, p2beats = 0;
  int p2_rd, p2_bt, ar_early = 0;
  longint cyc_done = -1, first_pw = -1, last_y = -1, first_k = -1, last_tk = -1, first_rf = -1, last_rf = -1, cyc_tok = -1, cyc_fin = -1;
  longint p2c = 0;
  string cdir, ddr, csv; int seed0; integer fcsv;
  longint ctr [0:15];

  initial begin
    int limit, finished;
    bfm_args(); seed0 = seed;
    void'($value$plusargs("SBR=%d", sbr)); p2err = $test$plusargs("P2ERR");
    for (int i = 0; i < 65536; i++) spa[i] = 0;
    for (int i = 0; i < 2 * MAXK + 2; i++) kwr[i] = 0;
    if (!$value$plusargs("CASE=%s", cdir)) cdir = "../vectors/syn_rf_k64";
    if (!$value$plusargs("DDR=%s", ddr)) ddr = {cdir, "/ddr.hex"};
    $readmemh({cdir, "/desc.hex"}, desc); $readmemh({cdir, "/x.hex"}, xm); $readmemh(ddr, mem); $readmemh({cdir, "/rfd.hex"}, mem);
    $readmemh({cdir, "/tiers.hex"}, etier); $readmemh({cdir, "/plan.hex"}, eplan); $readmemh({cdir, "/topk.hex"}, etk);
    $readmemh({cdir, "/cnt.hex"}, cnt); $readmemh({cdir, "/csr.hex"}, csr); $readmemh({cdir, "/rf.hex"}, rfc);
    $readmemh({cdir, "/exp.hex"}, ex); $readmemh({cdir, "/tok.hex"}, et);
    begin int stop; stop = 0; for (int e = 0; e < MAXE; e++) if (!stop) begin n_plan++; if (eplan[e][6]) stop = 1; end end
    d_in = desc[1][15:0]; n_tiles = desc[1][31:16]; K = 1 << desc[0][29:26]; gum = desc[0][30];
    p2_rd = 5 * K; p2_bt = 65 * K;
    for (int k = 0; k < 8; k++) spa[k] = desc[k];
    spa[5] = {YDST, XSRC}; spa[0][24] = 1'b1;              // irq_en
    rf_qbase = rfc[0]; rf_scbase = rfc[1]; rf_sx = rfc[2]; rf_invt = rfc[3];
    void'($value$plusargs("BAD=%d", bad));
    case (bad)
      10: begin spa[0][25] = 1'b0; spa[0][30] = 1'b0; end
      11: spa[1][15:0] = 16'd512;
      12: rf_qbase = rf_qbase + 32'h200;
      13: rf_scbase = rf_scbase + 32'h8;
      default: ;
    endcase
    for (int i = 0; i < d_in / 4; i++) spa[XSRC + i] = {xm[4*i+3], xm[4*i+2], xm[4*i+1], xm[4*i]};
    void'($value$plusargs("CSV=%s", csv));
    repeat (3) @(negedge clk); rst_n = 1;
    @(negedge clk);
    if (gum) begin
      g_seed = {csr[1], csr[0]}; g_tok = csr[2][13:0]; g_scale = csr[3][17:0]; g_sh = csr[4][4:0];
      g_seed_load = 1; @(negedge clk); g_seed_load = 0;
    end
    cmd_cfg = 1; cmd_addr = 0; @(negedge clk); cmd_cfg = 0; cmd_run = 1; @(negedge clk); cmd_run = 0;
    bfm_reset(); cyc = 0; limit = 40 * (cnt[0] + 20000) + 400 * K + 200000; finished = 0;
    void'($value$plusargs("LIMIT=%d", limit));
    while (!finished && cyc < limit) begin
      for (int s = 0; s < NP; s++) begin arvalid[s] = d_arvalid[s]; araddr[s] = d_araddr[40*s +: 40]; arlen[s] = d_arlen[8*s +: 8]; end
      bfm_drive();
      for (int s = 0; s < NP; s++) begin d_arready[s] = arready[s]; d_rvalid[s] = rvalid[s]; d_rdata[128*s +: 128] = rdata[s];
        d_rlast[s] = rlast[s]; d_rresp[2*s +: 2] = rresp[s]; end
      if (p2err && dut.rf_sel && rvalid[1] && p2beats == 2) d_rresp[3:2] = 2'd2;
      sb_ready = (sbr >= 100) ? 1'b1 : (rnd100() < sbr);
      if (re_q) sa_rdata = spa[addr_q];
      #0.5;
      re_q = sa_re; addr_q = sa_addr;
      for (int s = 0; s < NP; s++) rready[s] = d_rready[s];
      if (dut.rf_sel && cyc_fin < 0) cyc_fin = cyc;
      if (dut.rf_sel && d_rvalid[1] && d_rready[1]) p2beats++;
      if (dut.t_valid && dut.t_ready) begin
        for (int k = 0; k < 4; k++) if (dut.t_data[2*k +: 2] != etier[4*tw + k][1:0]) begin
          err++; if (err < 6) $display("tier col %0d = %0d exp %0d", (4*tw + k), dut.t_data[2*k +: 2], etier[4*tw + k]); end
        tw++; if (4 * tw == d_in) tw = 0;
      end
      if (dut.p_valid && dut.p_ready) begin
        if (first_pw < 0) first_pw = cyc;
        if (dut.p_word !== eplan[pw]) begin err++; if (err < 6) $display("plan entry %0d = %h exp %h", pw, dut.p_word, eplan[pw]); end
        pw++; if (pw == n_plan) pw = 0;
      end
      if (dut.y_valid && dut.e_y_ready) last_y = cyc;
      if (sb_we && sb_ready) begin err++; if (err < 6) $display("port-B y write at %h in a head descriptor", sb_addr); end
      if (sk_we && sb_ready) begin
        int i; i = sk_addr - YDST; nsk++;
        if (i < 0 || i > 2 * K + 1) begin err++; if (err < 8) $display("result word at %h outside y_dst .. y_dst + 2K + 1", sk_addr); end
        else begin
          kwr[i]++;
          if (i < K) begin
            if (first_k < 0) first_k = cyc; last_tk = cyc;
            if (sk_wdata !== etk[i]) begin err++; if (err < 8) $display("tracker word %0d = %h exp %h", i, sk_wdata, etk[i]); end
          end else if (i < 2 * K) begin
            if (first_rf < 0) first_rf = cyc; last_rf = cyc;
            if (sk_wdata !== ex[i - K]) begin err++; if (err < 8) $display("refine word %0d = %h exp %h (row %0d exp %0d)", i - K, sk_wdata, ex[i - K], sk_wdata[49:32], ex[i - K][49:32]); end
          end else if (i == 2 * K) begin
            cyc_tok = cyc;
            if (sk_wdata !== {14'd0, et[0][17:0], et[1]}) begin err++; $display("token word = %h exp row %0d score %h", sk_wdata, et[0], et[1]); end
          end else begin
            p2c = sk_wdata[63:32];
            if (sk_wdata[31:0] !== et[2]) begin err++; $display("token z = %h exp %h", sk_wdata[31:0], et[2]); end
          end
        end
      end
      if (irq) nirq++;
      if (job_done) njd++;
      @(posedge clk);
      bfm_update();
      cyc++;
      @(negedge clk);
      if (!busy && cyc > 4) begin if (cyc_done < 0) cyc_done = cyc; idle_n++; if (idle_n == 3) finished = 1; end
    end
    if (!finished) begin err++; $display("TIMEOUT at cycle %0d (result words %0d)", cyc, nsk); end
    for (int k = 0; k < 16; k++) begin stat_sel = k; #0.1; ctr[k] = stat_data; end
    if (bad) begin
      if (!err_o) begin err++; $display("BAD %0d: descriptor not rejected (err low)", bad); end
      if (nsk != 0 || ctr[5] != 0 || ctr[11] != 0) begin err++; $display("BAD %0d: writes %0d reads %0d jobs %0d", bad, nsk, ctr[5], ctr[11]); end
      if (nirq != 1) begin err++; $display("BAD %0d: irq pulses %0d", bad, nirq); end
      err += bfm_err;
      $display("tb_head2 BAD %0d %s: %0d cycles, err %0d, irq %0d, writes %0d, reads %0d, jobs %0d, %0d mismatches -> %s", bad, cdir, cyc_done, err_o, nirq, nsk, ctr[5], ctr[11], err, err ? "FAIL" : "PASS");
      $finish;
    end
    if (p2err) begin
      // expected: err set, irq once, JOBS 1, no hang, every tracker word before the error written once at most, no
      // refine / token word after the error (all K tracker words were written before pass 2 could fail? no: interleaved)
      int ok; ok = err_o && (nirq == 1) && (ctr[11] == 1) && finished && (kwr[2 * K] == 0);
      $display("tb_head2 P2ERR %s: done %0d cycles, err %0d, irq %0d, jobs %0d, writes %0d (token word %0d), BEATS %0d (pass 1 %0d + pass 2 %0d) -> %s",
               cdir, cyc_done, err_o, nirq, ctr[11], nsk, kwr[2 * K], ctr[2], cnt[0], p2_bt, ok ? "PASS" : "FAIL");
      $finish;
    end
    if (err_o) begin err++; $display("error flag"); end
    for (int i = 0; i < 2 * K + 2; i++) if (kwr[i] != 1) begin err++; if (err < 12) $display("result word %0d written %0d times", i, kwr[i]); end
    if (nsk != 2 * K + 2) begin err++; $display("result writes %0d exp %0d", nsk, 2 * K + 2); end
    if (ctr[2] != cnt[0] + p2_bt) begin err++; $display("BEATS_TOTAL %0d exp %0d + %0d", ctr[2], cnt[0], p2_bt); end
    if (ctr[3] != cnt[0]) begin err++; $display("BEATS_PLANNED %0d exp %0d", ctr[3], cnt[0]); end
    if (ctr[5] != cnt[1] + p2_rd) begin err++; $display("AXI_TXN %0d exp %0d + %0d", ctr[5], cnt[1], p2_rd); end
    if (ctr[11] != 1 || njd != 1) begin err++; $display("JOBS %0d / pulses %0d exp 1", ctr[11], njd); end
    if (nirq != 1) begin err++; $display("irq pulses %0d", nirq); end
    err += bfm_err;
    $display("tb_head2 %s FAULT_CTL %0d seed %0d LAT %0d-%0d SBR %0d K %0d gumbel %0d: done %0d cycles, last y %0d, engine fin %0d, first tracker word %0d, last tracker word %0d, first refine word %0d, last refine word %0d, token %0d (pass-2 cycles %0d), pick %0d, BEATS %0d TXN %0d, TOPK ins %0d, %0d mismatches -> %s",
             cdir, FAULT_CTL, seed0, lmin, lmax, sbr, K, gum, cyc_done, last_y, cyc_fin, first_k, last_tk, first_rf, last_rf, cyc_tok, p2c, et[0], ctr[2], ctr[5], ctr[13], err, err ? "FAIL" : "PASS");
    if (csv != "") begin
      fcsv = $fopen(csv, "a");
      $fwrite(fcsv, "%s,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%s\n", cdir, FAULT_CTL, seed0, lmin, lmax, sbr, K, gum,
              cyc_done, last_y, cyc_fin, first_k, last_tk, first_rf, last_rf, cyc_tok, p2c, et[0], ctr[2], ctr[5], ctr[13], err, err ? "FAIL" : "PASS");
      $fclose(fcsv);
    end
    $finish;
  end
endmodule
