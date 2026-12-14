// Run 12: AXI4 read-slave BFM for the BitSieve HP ports, with randomised back-pressure (include file, behavioural).
// NP ports share one DRAM array `mem` (128-bit words). Per port: an AR queue of accepted reads; each read becomes
// ready after a random latency in [lmin, lmax] cycles and returns its beats in order (single AXI ID, like the HP ports).
// Randomised: ARREADY (p_ar %), RVALID gaps (p_rv %). The master drives RREADY (its own back-pressure).
// Protocol checks (count into bfm_err): ARLEN <= 15 (A3 §6.3: 16-beat reads), 16-B aligned address, no 4 KB crossing,
// outstanding reads <= max_out. Fault injection for negative controls (+FAULT=n):
//   1 = swap beats 3 and 4 of the 10th read of port 0   2 = flip data bit 77 of one beat   3 = RLAST one beat early (port 0, 8th read)
// Usage: declare `mem`, include this file inside the testbench module, call bfm_drive() then bfm_update() once per clock
// (the master samples rvalid/rdata and sets rready in between) (see tb_engine_axi.sv / tb_stream_axi.sv).
localparam int NP = 4, QD = 64;
int  p_ar = 70, p_rv = 80, lmin = 40, lmax = 160, max_out = 16, fault = 0, seed = 1;
int  bfm_err = 0;
int  rerr_port = -1, rerr_id = -1;   // Run 23: +RERR=<port> +RERRID=<k>: read k of that port returns RRESP = SLVERR (2) on every beat
// per-port AR queue
longint q_addr [NP][QD];
int     q_len  [NP][QD], q_rdy [NP][QD], q_id [NP][QD];
int     q_h [NP], q_t [NP], q_n [NP], beat_i [NP], rd_cnt [NP];
// channel signals (master view)
logic   arvalid [NP], arready [NP];
longint araddr  [NP];
int     arlen   [NP], arid_tag [NP];
logic   rvalid  [NP], rready [NP], rlast [NP];
logic [127:0] rdata [NP];
logic [1:0]   rresp [NP];          // Run 23 (Astra port): read response (0 OKAY), valid with rvalid
int     rtag    [NP];
longint cyc = 0;

function automatic int rnd100();
  int r; r = $random(seed); if (r < 0) r = -r; return r % 100;
endfunction

task automatic bfm_reset();
  for (int p = 0; p < NP; p++) begin q_h[p] = 0; q_t[p] = 0; q_n[p] = 0; beat_i[p] = 0; rd_cnt[p] = 0;
    arready[p] = 0; rvalid[p] = 0; rlast[p] = 0; rdata[p] = '0; rresp[p] = 2'd0; end
endtask

// drive ARREADY and the R channel for this cycle (call before the master samples)
task automatic bfm_drive();
  for (int p = 0; p < NP; p++) begin
    arready[p] = (q_n[p] < QD) && (rnd100() < p_ar);
    rvalid[p] = 0; rlast[p] = 0; rresp[p] = 2'd0;
    if (q_n[p] > 0 && q_rdy[p][q_h[p]] <= cyc && rnd100() < p_rv) begin
      int b; longint w; b = beat_i[p];
      if (fault == 1 && p == 0 && q_id[p][q_h[p]] == 9 && (b == 3 || b == 4)) b = 7 - b;
      w = (q_addr[p][q_h[p]] >> 4) + b;
      rvalid[p] = 1; rdata[p] = mem[w]; rtag[p] = q_id[p][q_h[p]];
      if (p == rerr_port && q_id[p][q_h[p]] == rerr_id) rresp[p] = 2'd2;
      if (fault == 2 && p == 1 && q_id[p][q_h[p]] == 5 && beat_i[p] == 2) rdata[p][77] = ~rdata[p][77];
      rlast[p] = (beat_i[p] == q_len[p][q_h[p]]) || (fault == 3 && p == 0 && q_id[p][q_h[p]] == 7 && beat_i[p] == q_len[p][q_h[p]] - 1);
    end
  end
endtask

// update the BFM state after the handshakes of this cycle
task automatic bfm_update();
  for (int p = 0; p < NP; p++) begin
    if (arvalid[p] && arready[p]) begin
      int lat; longint a; a = araddr[p];
      if (arlen[p] > 15) begin bfm_err++; $display("BFM p%0d: ARLEN %0d > 15", p, arlen[p]); end
      if (a % 16 != 0) begin bfm_err++; $display("BFM p%0d: unaligned %h", p, a); end
      if ((a / 4096) != ((a + 16 * (arlen[p] + 1) - 1) / 4096)) begin bfm_err++; $display("BFM p%0d: 4 KB crossing at %h", p, a); end
      if (q_n[p] >= max_out) begin bfm_err++; $display("BFM p%0d: more than %0d outstanding", p, max_out); end
      lat = lmin + ((lmax > lmin) ? (rnd100() * (lmax - lmin)) / 99 : 0);
      q_addr[p][q_t[p]] = a; q_len[p][q_t[p]] = arlen[p]; q_rdy[p][q_t[p]] = cyc + lat; q_id[p][q_t[p]] = rd_cnt[p];
      rd_cnt[p]++; q_t[p] = (q_t[p] + 1) % QD; q_n[p]++;
    end
    if (rvalid[p] && rready[p]) begin
      if (rlast[p]) begin beat_i[p] = 0; q_h[p] = (q_h[p] + 1) % QD; q_n[p]--; end
      else beat_i[p]++;
    end
  end
endtask

task automatic bfm_args();
  void'($value$plusargs("SEED=%d", seed)); void'($value$plusargs("PAR=%d", p_ar)); void'($value$plusargs("PRV=%d", p_rv));
  void'($value$plusargs("LMIN=%d", lmin)); void'($value$plusargs("LMAX=%d", lmax)); void'($value$plusargs("OUT=%d", max_out));
  void'($value$plusargs("FAULT=%d", fault));
  void'($value$plusargs("RERR=%d", rerr_port)); void'($value$plusargs("RERRID=%d", rerr_id));
endtask
