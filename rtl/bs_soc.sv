// bs_soc.sv -- BitSieve A3.1 PL control subsystem: PicoRV32 + bs_pcpi + firmware BRAM + scratchpad + mailbox +
// bs_core (Run 24, 2026-12-15); Run 30 (2026-12-18): Gumbel CSRs CPU-mapped at 0x1100_0000; Run 34 (2026-12-23): FAULT_CSR 5..8 for the pass-2 CSRs. The PS, the VU and the DDR window are not part of this top: the 4 HP read ports and
// the STREAM VU port are brought out, the mailbox is a write-only register (the PS side in A3 §3).
//
// PicoRV32 view (A3 §3 address map):
//   0x0000_0000 - 0x0000_FFFF  firmware BRAM, 16 K x 32, byte enables, 1-cycle read (init from FW_HEX)
//   0x1000_0000                mailbox (write: mb_we / mb_wdata to the PS; read 0)
//   0x1100_0000 - 0x1100_00FF  Run 30: Gumbel CSRs (A3 §3, §7.1); word offsets
//                                0x00 GSEED_LO  RW   GSEED[31:0]
//                                0x04 GSEED_HI  RW   GSEED[63:32]; a write starts the round-key FSM one cycle later
//                                                    (g_seed_load pulse with {GSEED_HI, GSEED_LO}; rk_ok <= 22 cycles)
//                                0x08 TOK       RW   [13:0]
//                                0x0C GSCALE    RW   [17:0]
//                                0x10 GSH       RW   [4:0]
//                                0x14 GSTAT     RO   {busy[3], err[2], seeded[1], rk_ok[0]}
//                                Run 32 (LM-head pass 2 in bs_core, refine_en descriptors):
//                                0x18 RQ_BASE   RW   byte offset of the row-major Q region (1 KB aligned)
//                                0x1C RSC_BASE  RW   byte offset of the scale region (16-B aligned)
//                                0x20 RSX       RW   fp32 s_x of the token (x = q8(h_final))
//                                0x24 RINVT     RW   fp32 1/T (Gumbel mode)
//                              CSR writes wait (mem_ready low) while the engine is busy: TOK / GSCALE / GSH / GSEED are
//                              static while a head descriptor runs (A3 §6.6). Reads never wait.
//   0x1200_0000 - 0x1200_FFFF  scratchpad 64 KB (shared with bs_core)
// Scratchpad = 4 banks x 2 048 x 64 b. 64-b word q (byte address [15:3]) lives in bank q[5:4] at index {q[12:6], q[3:0]},
// so the 4 y rows r + 16k that bs_core writes in one cycle land in 4 different banks (A3 §6.7). y row r is the 64-b
// word q = r (sign-extended 36-b y_int), so y_dst is a 64-b word offset; x_src and the descriptor address are 32-b
// word offsets (bs_core port A reads 32-b words).
// Sharing: bs_core owns port A (descriptor / x reads) and port B (y writes) while it is busy; a CPU access to the
// scratchpad waits (mem_ready low) until the engine is idle. Firmware normally sits in bs.wait meanwhile.
`timescale 1ns/1ps
module bs_soc #(
  parameter int    S      = 4,
  parameter int    AW     = 40,
  parameter        FW_HEX = "fw.hex",
  parameter int    FAULT_PCPI = 0,     // verification only, passed to bs_pcpi (1 bs.wait does not wait, 2 bs.cfg address +1 word, 3 job id not counted)
  parameter int    FAULT_CSR  = 0      // Run 30, verification only: 1 GSEED_HI write does not start the key schedule,
                                       // 2 TOK writes ignored (TOK stays 0), 3 GSEED halves swapped, 4 GSH write lands in GSCALE;
                                       // Run 34 (pass-2 CSRs): 5 RQ_BASE writes ignored, 6 RSC_BASE write lands in RQ_BASE,
                                       // 7 RSX writes ignored, 8 RINVT writes ignored
) (
  input  logic              clk,
  input  logic              rst_n,
  output logic              mb_we,
  output logic [31:0]       mb_wdata,
  output logic              trap,
  output logic              irq,
  output logic              err,
  // HP0..3 read ports (to the PS S_AXI_HP*_FPD)
  output logic [S-1:0]      arvalid,
  input  logic [S-1:0]      arready,
  output logic [S*AW-1:0]   araddr,
  output logic [S*8-1:0]    arlen,
  input  logic [S-1:0]      rvalid,
  output logic [S-1:0]      rready,
  input  logic [S*128-1:0]  rdata,
  input  logic [S-1:0]      rlast,
  input  logic [S*2-1:0]    rresp,
  output logic              v_valid,
  input  logic              v_ready,
  output logic [511:0]      v_data
);
  // ---------------- CPU
  logic        mem_valid, mem_instr, mem_ready; logic [31:0] mem_addr, mem_wdata, mem_rdata; logic [3:0] mem_wstrb;
  logic        pcpi_valid, pcpi_wr, pcpi_wait, pcpi_ready, pcpi_wait_c, pcpi_ready_c; logic [31:0] pcpi_insn, pcpi_rs1, pcpi_rs2, pcpi_rd;
  picorv32 #(
    .ENABLE_COUNTERS(1), .ENABLE_COUNTERS64(1), .ENABLE_REGS_16_31(1), .ENABLE_REGS_DUALPORT(1),
    .COMPRESSED_ISA(0), .ENABLE_PCPI(1), .ENABLE_MUL(0), .ENABLE_DIV(0), .ENABLE_IRQ(0),
    .CATCH_ILLINSN(1), .CATCH_MISALIGN(1), .PROGADDR_RESET(32'h0), .STACKADDR(32'h0001_0000)
  ) u_cpu (
    .clk(clk), .resetn(rst_n), .trap(trap),
    .mem_valid(mem_valid), .mem_instr(mem_instr), .mem_ready(mem_ready), .mem_addr(mem_addr), .mem_wdata(mem_wdata),
    .mem_wstrb(mem_wstrb), .mem_rdata(mem_rdata),
    .mem_la_read(), .mem_la_write(), .mem_la_addr(), .mem_la_wdata(), .mem_la_wstrb(),
    .pcpi_valid(pcpi_valid), .pcpi_insn(pcpi_insn), .pcpi_rs1(pcpi_rs1), .pcpi_rs2(pcpi_rs2),
    .pcpi_wr(pcpi_wr), .pcpi_rd(pcpi_rd), .pcpi_wait(pcpi_wait), .pcpi_ready(pcpi_ready),
    .irq(32'd0), .eoi(),
    .trace_valid(), .trace_data()
  );

  // ---------------- PCPI decoder + engine
  logic cmd_cfg, cmd_run, busy, job_done; logic [15:0] cmd_addr; logic [3:0] stat_sel; logic [63:0] stat_data;
  logic [31:0] job_id;
  bs_pcpi #(.FAULT(FAULT_PCPI)) u_pcpi (
    .clk, .rst_n, .pcpi_valid, .pcpi_insn, .pcpi_rs1, .pcpi_rs2, .pcpi_wr, .pcpi_rd, .pcpi_wait, .pcpi_ready,
    .cmd_cfg, .cmd_addr, .cmd_run, .busy, .irq, .err, .stat_sel, .stat_data, .job_id);

  logic sa_re, sb_we; logic [15:0] sa_addr, sb_addr; logic [31:0] sa_rdata; logic [4*36-1:0] sb_wdata;
  logic sk_we; logic [15:0] sk_addr; logic [63:0] sk_wdata;     // Run 29: LM-head result words (topk_en descriptors)
  logic [31:0] gs_lo, gs_hi; logic [63:0] g_seed; logic g_seed_load, g_rk_ok, g_seeded; // Run 30: Gumbel CSRs
  logic [13:0] g_tok; logic [17:0] g_scale; logic [4:0] g_sh;
  logic [31:0] rf_qbase, rf_scbase, rf_sx, rf_invt;              // Run 32: pass-2 CSRs
  bs_core #(.S(S), .AW(AW), .SPY(8192), .SPX(16384)) u_core (   // Run 33: SPY / SPX = scratchpad bounds (4 x 2048 x 64 b)
    .clk, .rst_n, .cmd_cfg, .cmd_addr, .cmd_run, .busy, .irq, .job_done, .stat_sel, .stat_data,
    .sa_re, .sa_addr, .sa_rdata, .sb_we, .sb_addr, .sb_wdata, .sb_ready(1'b1),
    .sk_we, .sk_addr, .sk_wdata,
    // Run 30: Gumbel CSRs mapped at 0x1100_0000 (Run 29 tied them off)
    .g_seed(g_seed), .g_seed_load(g_seed_load), .g_rk_ok(g_rk_ok), .g_tok(g_tok), .g_scale(g_scale), .g_sh(g_sh),
    .rf_qbase, .rf_scbase, .rf_sx, .rf_invt,
    .arvalid, .arready, .araddr, .arlen, .rvalid, .rready, .rdata, .rlast, .rresp,
    .v_valid, .v_ready, .v_data, .err);

  // ---------------- address decode (CPU)
  logic is_fw, is_sp, is_mb, is_cs, acc, ack_q, sel_sp_q, sel_fw_q, sel_cs_q, cs_we; logic [31:0] cs_q;
  assign is_fw = (mem_addr[31:16] == 16'h0000);
  assign is_sp = (mem_addr[31:16] == 16'h1200);
  assign is_mb = (mem_addr[31:16] == 16'h1000);
  assign is_cs = (mem_addr[31:8]  == 24'h110000);
  // a scratchpad access (Run 30: and a CSR write) waits while the engine owns the scratchpad / runs
  assign acc   = mem_valid && !ack_q && !(is_sp && busy) && !(is_cs && (mem_wstrb != 4'd0) && busy);
  assign cs_we = acc && is_cs && (mem_wstrb != 4'd0);
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin ack_q <= 1'b0; sel_sp_q <= 1'b0; sel_fw_q <= 1'b0; sel_cs_q <= 1'b0; mb_we <= 1'b0; mb_wdata <= '0; end
    else begin
      ack_q <= acc; sel_sp_q <= is_sp; sel_fw_q <= is_fw; sel_cs_q <= is_cs; mb_we <= acc && is_mb && (mem_wstrb != 4'd0);
      if (acc && is_mb && (mem_wstrb != 4'd0)) mb_wdata <= mem_wdata;
    end
  assign mem_ready = ack_q;

  // ---------------- Run 30: Gumbel CSRs (full-word writes; byte enables ignored)
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      gs_lo <= '0; gs_hi <= '0; g_tok <= '0; g_scale <= '0; g_sh <= '0; g_seed_load <= 1'b0; g_seeded <= 1'b0; cs_q <= '0;
      rf_qbase <= '0; rf_scbase <= '0; rf_sx <= '0; rf_invt <= '0;
    end else begin
      g_seed_load <= 1'b0;
      if (cs_we) case (mem_addr[7:2])
        6'd0: gs_lo <= mem_wdata;
        6'd1: begin gs_hi <= mem_wdata; if (FAULT_CSR != 1) begin g_seed_load <= 1'b1; g_seeded <= 1'b1; end end
        6'd2: if (FAULT_CSR != 2) g_tok <= mem_wdata[13:0];
        6'd3: g_scale <= mem_wdata[17:0];
        6'd4: if (FAULT_CSR == 4) g_scale <= {13'd0, mem_wdata[4:0]}; else g_sh <= mem_wdata[4:0];
        6'd6: if (FAULT_CSR != 5) rf_qbase <= mem_wdata;
        6'd7: if (FAULT_CSR == 6) rf_qbase <= mem_wdata; else rf_scbase <= mem_wdata;
        6'd8: if (FAULT_CSR != 7) rf_sx    <= mem_wdata;
        6'd9: if (FAULT_CSR != 8) rf_invt  <= mem_wdata;
        default: ;
      endcase
      if (acc && is_cs) case (mem_addr[7:2])
        6'd0: cs_q <= gs_lo;
        6'd1: cs_q <= gs_hi;
        6'd2: cs_q <= {18'd0, g_tok};
        6'd3: cs_q <= {14'd0, g_scale};
        6'd4: cs_q <= {27'd0, g_sh};
        6'd5: cs_q <= {28'd0, busy, err, g_seeded, g_rk_ok};
        6'd6: cs_q <= rf_qbase;
        6'd7: cs_q <= rf_scbase;
        6'd8: cs_q <= rf_sx;
        6'd9: cs_q <= rf_invt;
        default: cs_q <= '0;
      endcase
    end
  assign g_seed = (FAULT_CSR == 3) ? {gs_lo, gs_hi} : {gs_hi, gs_lo};

  // ---------------- firmware BRAM
  logic [31:0] fw [0:16383]; logic [31:0] fw_q;
  initial $readmemh(FW_HEX, fw);
  always_ff @(posedge clk) begin
    if (acc && is_fw) begin
      for (int b = 0; b < 4; b++) if (mem_wstrb[b]) fw[mem_addr[15:2]][8*b +: 8] <= mem_wdata[8*b +: 8];
      fw_q <= fw[mem_addr[15:2]];
    end
  end

  // ---------------- scratchpad: 4 banks x 2048 x 64 b
  // port A (read, 32 b): bs_core when it reads, else the CPU
  logic        a_cpu; logic [13:0] a_w;      // 32-b word address
  assign a_cpu = !sa_re;
  assign a_w   = sa_re ? sa_addr[13:0] : mem_addr[15:2];
  logic [10:0] a_idx; logic [1:0] a_bank_q; logic a_half_q;
  assign a_idx = {a_w[13:7], a_w[4:1]};
  logic [63:0] rd_q [0:3];
  // port B (write): bs_core's 4 rows (one per bank), else a CPU write (one bank, byte enables)
  logic [10:0] w_idx [0:3]; logic [63:0] w_dat [0:3]; logic [7:0] w_be [0:3];
  logic [12:0] yr [0:3]; logic [12:0] cq;
  assign yr[0] = sb_addr[12:0]; assign yr[1] = sb_addr[12:0] + 13'd16;
  assign yr[2] = sb_addr[12:0] + 13'd32; assign yr[3] = sb_addr[12:0] + 13'd48;
  assign cq = mem_addr[15:3];
  always_comb begin
    for (int b = 0; b < 4; b++) begin w_idx[b] = '0; w_dat[b] = '0; w_be[b] = '0; end
    if (sb_we) begin
      for (int k = 0; k < 4; k++) begin
        w_idx[yr[k][5:4]] = {yr[k][12:6], yr[k][3:0]};
        w_dat[yr[k][5:4]] = {{28{sb_wdata[36*k + 35]}}, sb_wdata[36*k +: 36]};
        w_be[yr[k][5:4]]  = 8'hFF;
      end
    end else if (sk_we) begin                     // Run 29: one 64-b result word (row, key) at sk_addr
      w_idx[sk_addr[5:4]] = {sk_addr[12:6], sk_addr[3:0]};
      w_dat[sk_addr[5:4]] = sk_wdata;
      w_be[sk_addr[5:4]]  = 8'hFF;
    end else if (acc && is_sp && (mem_wstrb != 4'd0)) begin
      w_idx[cq[5:4]] = {cq[12:6], cq[3:0]};
      w_dat[cq[5:4]] = {mem_wdata, mem_wdata};
      w_be[cq[5:4]]  = mem_addr[2] ? {mem_wstrb, 4'd0} : {4'd0, mem_wstrb};
    end
  end
  genvar gb;
  generate for (gb = 0; gb < 4; gb++) begin : g_bank
    logic [63:0] ram [0:2047];
    always_ff @(posedge clk) begin
      for (int i = 0; i < 8; i++) if (w_be[gb][i]) ram[w_idx[gb]][8*i +: 8] <= w_dat[gb][8*i +: 8];
      rd_q[gb] <= ram[a_idx];
    end
  end endgenerate
  always_ff @(posedge clk) begin a_bank_q <= a_w[6:5]; a_half_q <= a_w[0]; end
  logic [63:0] a_word;
  assign a_word   = rd_q[a_bank_q];
  assign sa_rdata = a_half_q ? a_word[63:32] : a_word[31:0];
  assign mem_rdata = sel_sp_q ? sa_rdata : (sel_fw_q ? fw_q : (sel_cs_q ? cs_q : 32'd0));
endmodule
