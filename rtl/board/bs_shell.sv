// bs_shell.sv -- KV260 board layer of BitSieve (24 Dec 2026): the engine behind an AXI4-Lite register file, so the ARM
// cores can run it alone for bring-up (the first board step the 22 Dec review asks for). PicoRV32 is not in this top;
// bs_soc stays the RISC-V system, and both use the same bs_core, descriptors and scratchpad map.
//
//   PS M_AXI_HPM0_FPD --AXI4-Lite--> registers + bs_spad (x in, results out)
//                                    bs_dcheck -> bs_core -> 4 x bs_guard --AXI4 reads--> PS S_AXI_HP0..3_FPD
//
// It runs every descriptor bs_core runs: normal matrices (M0 / M1 / M3), the LM head (top-K, Gumbel, refine pass) and
// STREAM. STREAM has no VU here: the data goes to a 64-b XOR checksum, which makes it a clean DDR read-bandwidth probe.
//
// One job: IDLE -START-> CHECK -> CFG -> RUN -> EXEC -> SNAP -> VERIFY -> HELD -ACK-> IDLE
//   CHECK   bs_dcheck; a bad descriptor or range goes straight to HELD with a fault code, no read is issued
//   EXEC    the engine runs; watchdog, host abort, RRESP errors and illegal addresses end in DRAIN
//   DRAIN   reads already on the bus are finished and discarded, then SNAP -> CRST (engine reset, Gumbel keys reloaded)
//           -> HELD with the fault code: the next job runs without reloading the bitstream
//   VERIFY  the engine's own counters must equal the counts taken here (reads, beats, result words, one job)
//   QUAR    a port broke the AXI protocol or never returned its data: nothing more is started until the PL is reset
//
// Registers (byte offsets; 32 b; full-word writes only; writes are taken in IDLE only, except ACK and CTRL):
//   000 ID       RO 0x4253_4B31          004 START  WO job number (not 0)        008 ACK   WO the same job number
//   00C CTRL     WO [0] abort            010 STATUS RO see below                 014 SEQ   RO job number of the held job
//   018 BASE_LO  RW image address, 4 KB  01C BASE_HI RW [7:0]                    020 BYTES RW image size, multiple of 16
//   024 WDOG     RW cycles, not 0        028 FLAGS  RO sticky port flags         02C PEAK  RO reads outstanding, 8 b/port
//   030 WORDS    RO result words written 034 CYCLES RO START to HELD             038 BADACC RO rejected accesses
//   03C BUILD    RO {HS, REFINE, TOPK, OUT[7:0], S[7:0]}  (HS, Run 43: normal descriptors may set the tile height w6[27:26])
//   040-05C      RW descriptor w0..w7 (A3 §7.1; w6[15:0] = 0, no chaining here)
//   060 GSEED_LO 064 GSEED_HI (write starts the key schedule) 068 TOK 06C GSCALE 070 GSH 074 RQ_BASE 078 RSC_BASE
//   07C RSX 080 RINVT (LM-head CSRs, same meaning as in bs_soc)   090 / 094 XSUM RO STREAM checksum
//   100-17C      RO the 16 monitor counters of the held job (64 b, low half first; A3 §7.3)
//   10000-1FFFF  RW scratchpad, 64 KB, byte strobes (x_src in 32-b words, y_dst in 64-b words)
//   STATUS = {8'0, fault[7:0], 4'0, seeded, rk_ok, ports_idle, irq, phase[3:0], quar, error, held, busy}
// Fault codes: 1 descriptor, 2 DDR range, 3 engine read outside the image, 4 RRESP, 5 AXI protocol (QUAR),
//   6 watchdog, 7 drain never ended (QUAR), 8 rejected by bs_ctrl, 9 counter mismatch, 10 abort.
// A rejected access still answers OKAY and counts in BADACC: an SLVERR on the HPM port is an external abort on the A53
// and can kill the program or the kernel. AXIL_SLVERR = 1 answers SLVERR instead.
// Ideas taken from bs_projection.sv in Khalid's BitSieve-FPGA-LLM-Decoding repository: the ARM-first shell, job numbers
// with a held result, the counter cross-check, the quarantine state. Different here: the LM head and STREAM run too, a
// fault recovers through DRAIN, the image is relocatable, the descriptor check takes several short cycles.
`timescale 1ns/1ps
module bs_shell #(
  parameter int S      = 4,
  parameter int AW     = 40,
  parameter int OUT    = 16,
  parameter int TOPK   = 1,
  parameter int REFINE = 1,
  parameter     ROM_FILE = "bs_gumbel_rom.hex",
  parameter int DRAIN_LOG2  = 16,              // cycles a drain may take before QUAR
  parameter int AXIL_SLVERR = 0
) (
  input  logic              clk,
  input  logic              rst_n,
  // AXI4-Lite slave
  input  logic              s_awvalid, output logic s_awready, input logic [16:0] s_awaddr,
  input  logic              s_wvalid,  output logic s_wready,  input logic [31:0] s_wdata, input logic [3:0] s_wstrb,
  output logic              s_bvalid,  input  logic s_bready,  output logic [1:0] s_bresp,
  input  logic              s_arvalid, output logic s_arready, input logic [16:0] s_araddr,
  output logic              s_rvalid,  input  logic s_rready,  output logic [31:0] s_rdata, output logic [1:0] s_rresp,
  // 4 AXI4 read ports (INCR, 16 B beats, ARID 0)
  output logic [S-1:0]      m_arvalid,
  input  logic [S-1:0]      m_arready,
  output logic [S*AW-1:0]   m_araddr,
  output logic [S*8-1:0]    m_arlen,
  input  logic [S-1:0]      m_rvalid,
  output logic [S-1:0]      m_rready,
  input  logic [S*128-1:0]  m_rdata,
  input  logic [S-1:0]      m_rlast,
  input  logic [S*2-1:0]    m_rresp,
  input  logic [S-1:0]      m_rid,
  output logic              irq,               // level: a job is held or the shell is in quarantine
  input  logic [3:0]        inj                // simulation only (0 in bs_kv260): planted faults, see the bench
);
  localparam logic [31:0] ID = 32'h4253_4B31;
  typedef enum logic [3:0] {P_IDLE, P_CHECK, P_CFG, P_RUN, P_EXEC, P_SNAP, P_VERIFY, P_HELD, P_DRAIN, P_CRST, P_QUAR} ph_t;
  ph_t ph;
  logic [7:0]  fault;
  logic [31:0] seq, wdog, bytes, desc [0:7];
  wire idle_ph = (ph == P_IDLE);
  wire host_ok = idle_ph || (ph == P_HELD) || (ph == P_QUAR);     // the host may read the scratchpad

  // ---------------- AXI4-Lite: one write and one read at a time
  logic aw_v, w_v; logic [16:0] aw_a; logic [31:0] w_d; logic [3:0] w_s;
  wire  do_w = aw_v && w_v && (!s_bvalid || s_bready);
  assign s_awready = !aw_v; assign s_wready = !w_v;
  logic ar_v, ar_q; logic [16:0] ar_a;
  wire  do_r = ar_v && !ar_q && (!s_rvalid || s_rready);
  assign s_arready = !ar_v;
  wire  w_sp = aw_a[16], w_cs = !aw_a[16] && (aw_a[15:12] == 4'd0);
  wire  w_full = (w_s == 4'hF);
  wire [9:0] wa = aw_a[11:2];
  wire  cs_we = do_w && w_cs && w_full;
  wire  ack_ok = (ph == P_HELD) && (w_d == seq);
  logic w_ok;
  always_comb begin
    w_ok = 1'b0;
    if (w_sp) w_ok = idle_ph || (inj == 4'd9);
    else if (w_cs && w_full) begin
      if (wa == 10'h001) w_ok = idle_ph && (w_d != 32'd0);
      else if (wa == 10'h002) w_ok = ack_ok;
      else if (wa == 10'h003) w_ok = 1'b1;
      else if ((wa >= 10'h006 && wa <= 10'h009) || (wa >= 10'h010 && wa <= 10'h020)) w_ok = idle_ph;
    end
  end
  wire r_sp = ar_a[16];
  wire r_ok = r_sp ? host_ok : (ar_a[15:9] == 7'd0);

  // ---------------- registers
  logic [27:0] base_pg;
  logic [31:0] gs_lo, gs_hi, rf_qbase, rf_scbase, rf_sx, rf_invt; logic [13:0] g_tok; logic [17:0] g_scale; logic [4:0] g_sh;
  logic        g_load, seeded, rk_ok, abort_q; logic [31:0] badacc;
  wire start_we = cs_we && (wa == 10'h001) && w_ok;
  wire ack_we   = cs_we && (wa == 10'h002) && w_ok;
  logic reseed;                                 // from the FSM: engine was reset, load the keys again
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      aw_v <= 1'b0; w_v <= 1'b0; s_bvalid <= 1'b0; s_bresp <= 2'b00; aw_a <= '0; w_d <= '0; w_s <= '0;
      seq <= '0; wdog <= 32'd100_000_000; bytes <= '0; base_pg <= '0; gs_lo <= '0; gs_hi <= '0; rf_qbase <= '0; rf_scbase <= '0;
      rf_sx <= '0; rf_invt <= '0; g_tok <= '0; g_scale <= '0; g_sh <= '0; g_load <= 1'b0; seeded <= 1'b0; badacc <= '0;
      abort_q <= 1'b0; for (int i = 0; i < 8; i++) desc[i] <= '0;
    end else begin
      if (s_awvalid && s_awready) begin aw_v <= 1'b1; aw_a <= s_awaddr; end
      if (s_wvalid && s_wready) begin w_v <= 1'b1; w_d <= s_wdata; w_s <= s_wstrb; end
      if (s_bvalid && s_bready) s_bvalid <= 1'b0;
      g_load <= reseed && seeded && (inj != 4'd8);
      abort_q <= cs_we && (wa == 10'h003) && w_d[0];
      if (do_w) begin
        aw_v <= 1'b0; w_v <= 1'b0; s_bvalid <= 1'b1; s_bresp <= (!w_ok && AXIL_SLVERR != 0) ? 2'b10 : 2'b00;
      end
      if ((do_w && !w_ok) || (do_r && !r_ok)) badacc <= badacc + 32'd1;
      if (cs_we && w_ok) begin
        case (wa)
          10'h001: seq <= w_d;
          10'h006: base_pg[19:0]  <= w_d[31:12];
          10'h007: base_pg[27:20] <= w_d[7:0];
          10'h008: bytes <= w_d;
          10'h009: wdog <= w_d;
          10'h018: gs_lo <= w_d;
          10'h019: begin gs_hi <= w_d; g_load <= 1'b1; seeded <= 1'b1; end
          10'h01A: g_tok <= w_d[13:0];
          10'h01B: g_scale <= w_d[17:0];
          10'h01C: g_sh <= w_d[4:0];
          10'h01D: rf_qbase <= w_d;
          10'h01E: rf_scbase <= w_d;
          10'h01F: rf_sx <= w_d;
          10'h020: rf_invt <= w_d;
          default: if (wa[9:3] == 7'h02) desc[wa[2:0]] <= w_d;
        endcase
      end
    end

  // ---------------- engine
  logic core_rst_n, cmd_cfg, cmd_run, core_busy, core_err; logic [3:0] stat_sel; logic [63:0] stat_data;
  logic sa_re, sb_we, sk_we; logic [15:0] sa_addr, sb_addr, sk_addr; logic [31:0] sa_rdata; logic [4*36-1:0] sb_wdata; logic [63:0] sk_wdata;
  logic [S-1:0] c_arv, c_arr, c_rv, c_rr, c_rl; logic [S*AW-1:0] c_ara; logic [S*8-1:0] c_arl; logic [S*128-1:0] c_rd; logic [S*2-1:0] c_rs;
  logic v_valid; logic [511:0] v_data;
  bs_core #(.S(S), .OUT(OUT), .AW(AW), .TOPK(TOPK), .REFINE(REFINE), .ROM_FILE(ROM_FILE), .SPY(8192), .SPX(16384)) u_core (
    .clk, .rst_n(core_rst_n), .cmd_cfg, .cmd_addr(16'h4000), .cmd_run, .busy(core_busy), .irq(), .job_done(), .stat_sel, .stat_data,
    .sa_re, .sa_addr, .sa_rdata, .sb_we, .sb_addr, .sb_wdata, .sb_ready(1'b1), .sk_we, .sk_addr, .sk_wdata,
    .g_seed({gs_hi, gs_lo}), .g_seed_load(g_load), .g_rk_ok(rk_ok), .g_tok, .g_scale, .g_sh, .rf_qbase, .rf_scbase, .rf_sx, .rf_invt,
    .arvalid(c_arv), .arready(c_arr), .araddr(c_ara), .arlen(c_arl), .rvalid(c_rv), .rready(c_rr), .rdata(c_rd), .rlast(c_rl), .rresp(c_rs),
    .v_valid, .v_ready(1'b1), .v_data, .err(core_err));

  // the descriptor sits in registers at 32-b word address 0x4000 (just above the 16 K words of the scratchpad)
  logic d_sel; logic [31:0] d_q, sp_rd;
  always_ff @(posedge clk) if (sa_re) begin d_sel <= sa_addr[14]; d_q <= desc[sa_addr[2:0]]; end
  assign sa_rdata = d_sel ? d_q : sp_rd;
  bs_spad u_spad (.clk,
    .re((sa_re && !sa_addr[14]) || (do_r && r_sp && r_ok)), .ra(sa_re ? sa_addr[13:0] : ar_a[15:2]), .rd(sp_rd),
    .y_we(sb_we), .y_a(sb_addr[12:0]), .y_d(sb_wdata), .k_we(sk_we && !sb_we), .k_a(sk_addr[12:0]), .k_d(sk_wdata),
    .h_we(do_w && w_sp && w_ok), .h_a(aw_a[15:2]), .h_be(w_s), .h_d(w_d));

  // ---------------- bus guards
  logic g_open, g_drain, g_clr;
  logic [S-1:0] g_idle, e_ar, e_rb, f_addr, f_resp, f_prot; logic [S*8-1:0] g_peak;
  genvar g;
  generate for (g = 0; g < S; g++) begin : g_port
    bs_guard #(.AW(AW), .OUT(OUT)) u_guard (.clk, .rst_n, .open(g_open), .drain(g_drain), .clr(g_clr), .base(base_pg), .win_bytes({1'b0, bytes}),
      .c_arvalid(c_arv[g]), .c_arready(c_arr[g]), .c_araddr(c_ara[AW*g +: AW]), .c_arlen(c_arl[8*g +: 8]),
      .c_rvalid(c_rv[g]), .c_rready(c_rr[g]), .c_rdata(c_rd[128*g +: 128]), .c_rlast(c_rl[g]), .c_rresp(c_rs[2*g +: 2]),
      .m_arvalid(m_arvalid[g]), .m_arready(m_arready[g]), .m_araddr(m_araddr[AW*g +: AW]), .m_arlen(m_arlen[8*g +: 8]),
      .m_rvalid(m_rvalid[g]), .m_rready(m_rready[g]), .m_rdata(m_rdata[128*g +: 128]), .m_rlast(m_rlast[g]), .m_rresp(m_rresp[2*g +: 2]), .m_rid(m_rid[g]),
      .idle(g_idle[g]), .ev_ar(e_ar[g]), .ev_rb(e_rb[g]), .bad_addr(f_addr[g]), .bad_resp(f_resp[g]), .bad_proto(f_prot[g]), .peak(g_peak[8*g +: 8]), .inj);
  end endgenerate
  assign g_open  = (ph == P_EXEC);
  assign g_clr   = (ph == P_CHECK);
  assign g_drain = (ph == P_DRAIN) || (ph == P_CRST) || (ph == P_QUAR);

  // ---------------- counts taken here, independent of the engine's counters
  function automatic logic [2:0] pc4(input logic [S-1:0] v); pc4 = '0; for (int k = 0; k < S; k++) pc4 = pc4 + {2'd0, v[k]}; endfunction
  logic [31:0] n_ar, n_rb, words, cycles, wd_left; logic [2:0] q_ar, q_rb; logic drop1;
  logic v_q; logic [511:0] v_dq; logic [63:0] xsum;
  always_ff @(posedge clk) begin
    v_dq <= v_data;
    q_ar <= pc4(e_ar); q_rb <= pc4(e_rb);
  end
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin n_ar <= '0; n_rb <= '0; words <= '0; cycles <= '0; xsum <= '0; v_q <= 1'b0; drop1 <= 1'b0; end
    else begin
      v_q <= v_valid;
      if (start_we) begin n_ar <= '0; n_rb <= '0; words <= '0; cycles <= '0; xsum <= '0; drop1 <= 1'b0; end
      else begin
        n_ar <= n_ar + {29'd0, q_ar};
        if (inj == 4'd5 && q_rb != 3'd0 && !drop1) drop1 <= 1'b1;            // planted: one group of beats not counted
        else n_rb <= n_rb + {29'd0, q_rb};
        words <= words + {29'd0, sb_we, 2'b00} + {31'd0, sk_we};
        if (!host_ok) cycles <= cycles + 32'd1;
        if (v_q) xsum <= xsum ^ v_dq[63:0] ^ v_dq[127:64] ^ v_dq[191:128] ^ v_dq[255:192] ^ v_dq[319:256] ^ v_dq[383:320] ^ v_dq[447:384] ^ v_dq[511:448];
      end
    end

  // ---------------- descriptor check
  logic dc_go, dc_done; logic [1:0] dc_code; logic [13:0] y_end; logic [255:0] desc_f; logic win_ok;
  always_comb for (int i = 0; i < 8; i++) desc_f[32*i +: 32] = desc[i];
  always_ff @(posedge clk) win_ok <= (bytes != 32'd0) && (bytes[3:0] == 4'd0) && (wdog != 32'd0);
  bs_dcheck u_dcheck (.clk, .rst_n, .go(dc_go), .desc(desc_f), .rq_base(rf_qbase), .rsc_base(rf_scbase), .win_bytes({1'b0, bytes}),
                      .win_ok, .nohs(inj == 4'd10), .done(dc_done), .code(dc_code), .y_end);   // Run 43: planted fault 10

  // ---------------- job FSM
  logic [4:0]  k; logic [DRAIN_LOG2:0] dr; logic ok_acc;
  logic [63:0] snap [0:15]; logic [63:0] st_q;
  wire         snap_we = (ph == P_SNAP) && (k >= 5'd1) && (k <= 5'd16);      // st_q holds counter k - 1
  wire  [4:0]  snap_a  = k - 5'd1;
  logic [31:0] c_beats, c_plan, c_txn, c_jobs;
  wire refi = desc[0][6] && desc[0][25] && (desc[0][1:0] != 2'd2);
  wire strm = (desc[0][1:0] == 2'd2);
  logic [31:0] rf_beats;
  always_ff @(posedge clk) rf_beats <= refi ? (32'd65 << desc[0][29:26]) : 32'd0;     // pass 2: 65 beats per row
  assign stat_sel = k[3:0];
  always_ff @(posedge clk) if (snap_we) snap[snap_a[3:0]] <= st_q;
  wire fin = !core_busy && (&g_idle);
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      ph <= P_IDLE; fault <= '0; k <= '0; dr <= '0; cmd_cfg <= 1'b0; cmd_run <= 1'b0; dc_go <= 1'b0; wd_left <= '0; core_rst_n <= 1'b0;
      reseed <= 1'b0; st_q <= '0; c_beats <= '0; c_plan <= '0; c_txn <= '0; c_jobs <= '0; ok_acc <= 1'b0;
    end else begin
      cmd_cfg <= 1'b0; cmd_run <= 1'b0; dc_go <= 1'b0; reseed <= 1'b0;
      if (ph != P_CRST) core_rst_n <= (ph != P_QUAR);
      st_q <= stat_data;
      case (ph)
        P_IDLE: begin fault <= '0; k <= '0; if (start_we) begin ph <= P_CHECK; dc_go <= 1'b1; end end
        P_CHECK: if (dc_done) begin
          if (dc_code != 2'd0 && inj != 4'd1 && inj != 4'd2) begin fault <= {6'd0, dc_code}; ph <= P_HELD; end
          else begin cmd_cfg <= 1'b1; ph <= P_CFG; end
        end
        P_CFG: begin cmd_run <= 1'b1; k <= '0; ph <= P_RUN; end
        P_RUN: begin k <= k + 5'd1; wd_left <= wdog; if (k == 5'd2) begin k <= '0; ph <= P_EXEC; end end   // busy is up now
        P_EXEC: begin
          wd_left <= wd_left - 32'd1; dr <= '0;
          if (|f_addr) begin fault <= 8'd3; ph <= P_DRAIN; end
          else if (|f_resp) begin fault <= 8'd4; ph <= P_DRAIN; end
          else if (wd_left == 32'd1 && inj != 4'd4) begin fault <= 8'd6; ph <= P_DRAIN; end
          else if (abort_q) begin fault <= 8'd10; ph <= P_DRAIN; end
          else if (fin) begin if (core_err) fault <= 8'd8; ph <= P_SNAP; end
        end
        P_DRAIN: begin
          dr <= dr + (DRAIN_LOG2+1)'(1);
          if (&g_idle) ph <= P_SNAP;
          else if (dr[DRAIN_LOG2]) begin fault <= 8'd7; ph <= P_QUAR; end
        end
        P_SNAP: begin                                       // k selects, st_q holds the counter one cycle later
          if (k != 5'd17) k <= k + 5'd1;
          if (snap_we) begin
            case (k) 5'd3: c_beats <= st_q[31:0]; 5'd4: c_plan <= st_q[31:0]; 5'd6: c_txn <= st_q[31:0]; 5'd12: c_jobs <= st_q[31:0]; default: ; endcase
          end
          if (k == 5'd17) begin
            k <= '0;
            ok_acc <= (c_beats == n_rb) && (c_txn == n_ar) && (c_jobs == 32'd1) && (c_beats == c_plan + rf_beats) &&
                      (words == (strm ? 32'd0 : {18'd0, y_end} - {16'd0, desc[5][31:16]}));
            ph <= (fault == 8'd0) ? P_VERIFY : P_CRST;
          end
        end
        P_VERIFY: if (ok_acc) ph <= P_HELD; else begin fault <= 8'd9; ph <= P_CRST; end
        P_CRST: begin
          k <= k + 5'd1;
          core_rst_n <= !(k < 5'd8) || (inj == 4'd7);
          if (k == 5'd12) reseed <= 1'b1;
          if (k == 5'd16) begin k <= '0; ph <= P_HELD; end
        end
        P_HELD: if (ack_we) ph <= P_IDLE;
        P_QUAR: ;
        default: ph <= P_QUAR;
      endcase
      // a protocol violation at any time (also a stray beat between jobs): stop, only a PL reset clears it
      if ((|f_prot) && ph != P_QUAR) begin fault <= 8'd5; ph <= P_QUAR; end
    end
  assign irq = (ph == P_HELD) || (ph == P_QUAR);

  // ---------------- AXI4-Lite read data
  logic r_sp_q, r_half; logic [31:0] csr_q; logic r_ok_q; logic [63:0] snap_q; logic r_snap;
  wire [9:0] ra = ar_a[11:2];
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin ar_v <= 1'b0; ar_q <= 1'b0; ar_a <= '0; s_rvalid <= 1'b0; s_rdata <= '0; s_rresp <= '0; end
    else begin
      if (s_arvalid && s_arready) begin ar_v <= 1'b1; ar_a <= s_araddr; end
      if (s_rvalid && s_rready) s_rvalid <= 1'b0;
      ar_q <= do_r;
      if (ar_q) begin
        ar_v <= 1'b0; s_rvalid <= 1'b1; s_rresp <= (!r_ok_q && AXIL_SLVERR != 0) ? 2'b10 : 2'b00;
        s_rdata <= !r_ok_q ? 32'd0 : r_sp_q ? sp_rd : r_snap ? (r_half ? snap_q[63:32] : snap_q[31:0]) : csr_q;
      end
    end
  always_ff @(posedge clk) if (do_r) begin
    r_sp_q <= r_sp; r_ok_q <= r_ok; r_half <= ra[0]; snap_q <= snap[ra[4:1]]; r_snap <= (ra[9:5] == 5'd2);
    csr_q <= '0;
    case (ra)
      10'h000: csr_q <= ID;
      10'h004: csr_q <= {8'd0, fault, 4'd0, seeded, rk_ok, &g_idle, irq, ph, ph == P_QUAR, irq && (fault != 8'd0), ph == P_HELD, !host_ok};
      10'h005: csr_q <= seq;
      10'h006: csr_q <= {base_pg[19:0], 12'd0};
      10'h007: csr_q <= {24'd0, base_pg[27:20]};
      10'h008: csr_q <= bytes;
      10'h009: csr_q <= wdog;
      10'h00A: csr_q <= {8'd0, 8'(~g_idle), 4'd0, 4'(f_prot), 4'(f_resp), 4'(f_addr)};
      10'h00B: csr_q <= 32'(g_peak);
      10'h00C: csr_q <= words;
      10'h00D: csr_q <= cycles;
      10'h00E: csr_q <= badacc;
      10'h00F: csr_q <= {13'd0, 1'b1, REFINE != 0, TOPK != 0, 8'(OUT), 8'(S)};   // Run 43: bit 18 = tile height hs accepted
      10'h018: csr_q <= gs_lo;
      10'h019: csr_q <= gs_hi;
      10'h01A: csr_q <= {18'd0, g_tok};
      10'h01B: csr_q <= {14'd0, g_scale};
      10'h01C: csr_q <= {27'd0, g_sh};
      10'h01D: csr_q <= rf_qbase;
      10'h01E: csr_q <= rf_scbase;
      10'h01F: csr_q <= rf_sx;
      10'h020: csr_q <= rf_invt;
      10'h024: csr_q <= xsum[31:0];
      10'h025: csr_q <= xsum[63:32];
      default: if (ra[9:3] == 7'h02) csr_q <= desc[ra[2:0]];
    endcase
  end
endmodule
