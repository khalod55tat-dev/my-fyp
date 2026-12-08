// Run 12: STREAM descriptor (mode 2, KV stream mode, A3 §6.4 / §7.1) under randomised AXI back-pressure.
// Read k (256 B, 16 beats) is issued by slice k mod 4. Each slice lands beats in a staging buffer of STG slots of 256 B
// (RREADY low when no slot is free); the VU input FIFO drains reads in global order k = 0, 1, 2 ..., one 64-B word per
// cycle when the VU is ready (random, PVU %), cut-through (word w of read k leaves once beats 4w..4w+3 are in).
// Checks: issued reads = golden stream_reads() (reads.hex), every VU word = golden stream_fifo() (vufifo.hex), BFM
// protocol. Reports cycles and VU-side efficiency (words per cycle; 1.0 = 64 B/cycle = 16 GB/s at 250 MHz).
// Usage: vvp tb_stream_axi +CASE=<dir> [+STG=2 +PVU=100 +SEED= +PAR= +PRV= +LMIN= +LMAX= +OUT= +FAULT=]
`timescale 1ns/1ps
module tb_stream_axi;
  localparam int MAXW = 65536, MAXN = 8192, MAXSTG = 8;
  logic [127:0] mem [0:MAXW-1];
  `include "axi_rd_bfm.svh"
  logic [31:0]  desc [0:7];
  logic [63:0]  ereads [0:MAXN-1];
  logic [511:0] efifo [0:4*MAXN-1];
  int stg = 2, p_vu = 100, err = 0, n, seed0;
  longint start;
  int ptr_ar [NP], ptr_rd [NP], bir [NP];
  // staging: per slice, slot = (read index / 4) % STG; beats received per read
  logic [127:0] st_data [NP][MAXSTG][16];
  int st_cnt [NP][MAXSTG];
  int kd = 0, wd = 0, words = 0, issued = 0;
  longint vu_stall = 0;
  string dir, cname;

  initial begin
    int done, limit;
    if (!$value$plusargs("CASE=%s", dir)) dir = "../vectors/stream_syn";
    bfm_args(); seed0 = seed; void'($value$plusargs("STG=%d", stg)); void'($value$plusargs("PVU=%d", p_vu));
    $readmemh({dir, "/desc.hex"}, desc); $readmemh({dir, "/ddr.hex"}, mem);
    $readmemh({dir, "/reads.hex"}, ereads); $readmemh({dir, "/vufifo.hex"}, efifo);
    if (desc[0][1:0] != 2) begin err++; $display("not a STREAM descriptor"); end
    n = desc[1]; start = desc[2];
    if (start % 256 != 0) begin err++; $display("start not 256-B aligned"); end
    for (int s = 0; s < NP; s++) begin ptr_ar[s] = 0; ptr_rd[s] = 0; bir[s] = 0; for (int q = 0; q < MAXSTG; q++) st_cnt[s][q] = 0; end
    bfm_reset(); done = 0; limit = 400 * n + 20000;
    while (!done && cyc < limit) begin
      // AR: slice s issues its m-th read = global read k = 4m + s
      for (int s = 0; s < NP; s++) begin
        int k; k = 4 * ptr_ar[s] + s;
        arvalid[s] = (k < n) && (q_n[s] < max_out);
        araddr[s] = start + 256 * k; arlen[s] = 15;
      end
      bfm_drive();
      // R: accept a beat if its read owns a staging slot (slot of read k = (k/4) % STG, free when st_cnt = 0 or already ours)
      for (int s = 0; s < NP; s++) begin
        int k, sl, mine; k = 4 * ptr_rd[s] + s; sl = ptr_rd[s] % stg;
        mine = (bir[s] > 0) || (st_cnt[s][sl] == 0);
        rready[s] = mine;
        if (rvalid[s] && rready[s]) begin
          if (rtag[s] != ptr_rd[s]) begin err++; $display("slice %0d: beat of read %0d expected %0d", s, rtag[s], ptr_rd[s]); end
          if (rlast[s] != (bir[s] == 15)) begin err++; if (err < 5) $display("slice %0d read %0d: RLAST at beat %0d", s, k, bir[s]); end
          st_data[s][sl][bir[s]] = rdata[s]; st_cnt[s][sl] = bir[s] + 1;
          if (bir[s] == 15) begin bir[s] = 0; ptr_rd[s]++; end else bir[s]++;
        end
      end
      for (int s = 0; s < NP; s++) if (arvalid[s] && arready[s]) begin
        logic [63:0] e; e = {2'(s), 14'b0, 8'd15, 40'(start + 256 * (4 * ptr_ar[s] + s))};
        if (e !== ereads[4 * ptr_ar[s] + s]) begin err++; $display("read %0d: %h exp %h", 4 * ptr_ar[s] + s, e, ereads[4 * ptr_ar[s] + s]); end
        ptr_ar[s]++; issued++;
      end
      bfm_update();
      // VU drain: word wd of read kd, in global order, cut-through
      if (kd < n) begin
        int s, sl; s = kd % 4; sl = (kd / 4) % stg;
        // the slot holds read kd only if the slice has already started on it (ptr_rd > kd/4, or == with beats in)
        if ((ptr_rd[s] > kd / 4 || (ptr_rd[s] == kd / 4 && bir[s] > 0)) && st_cnt[s][sl] >= 4 * wd + 4 && (rnd100() < p_vu)) begin
          logic [511:0] w; w = {st_data[s][sl][4*wd+3], st_data[s][sl][4*wd+2], st_data[s][sl][4*wd+1], st_data[s][sl][4*wd]};
          if (w !== efifo[4 * kd + wd]) begin err++; if (err < 5) $display("VU word %0d mismatch", 4 * kd + wd); end
          words++;
          if (wd == 3) begin wd = 0; st_cnt[s][sl] = 0; kd++; end else wd++;
        end else vu_stall++;
      end
      cyc++;
      done = (kd == n);
    end
    if (!done) begin err++; $display("TIMEOUT at cycle %0d", cyc); end
    err += bfm_err;
    cname = dir; for (int c = 0; c < dir.len(); c++) if (dir[c] == "/") cname = dir.substr(c + 1, dir.len() - 1);
    $display("tb_stream_axi %s seed %0d STG %0d PVU %0d PAR %0d PRV %0d LAT %0d-%0d OUT %0d FAULT %0d: %0d reads, %0d words, %0d cycles, eff %0d.%02d, %0d mismatches -> %s",
             cname, seed0, stg, p_vu, p_ar, p_rv, lmin, lmax, max_out, fault, issued, words, cyc, (100 * words / cyc) / 100, (100 * words / cyc) % 100,
             err, err ? "FAIL" : "PASS");
    $finish;
  end
endmodule
