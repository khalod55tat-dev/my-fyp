// bs_agu.sv -- BitSieve A3.1 replay AGU + 4 KB splitter + AXI4 read-address master, one per slice
// (A3 §5, §6.3, §6.4 STREAM), RTL block 3 (Run 20, 2026-12-12).
//
// Normal modes (M0 / M1 / M3): the slice asks the dispatcher for a unit when it has no unit to issue (look-ahead claim:
// the request goes up in the cycle after the unit's last read address was accepted). For each entry of the unit it reads
// the Plan RAM (shared port, round-robin arbiter, 1-cycle latency), forms the byte offset and the length
//   SC     : SC_base + tau*n_groups*1024 + g*1024,              1024 B  (64 beats)
//   N0 / N1: N0_base / N1_base + tau*d_in*512 + start_col*512,  ncols*512 B
// and cuts it into AXI INCR reads of len = min(16 beats, beats left, beats to the next 4 KB boundary) (agu16(), Run 9 rule).
// Every read gets a tag for the stream router: {tau, unit_end, len, region, ro[21:4]}, where ro is the offset inside the
// tile's region (column*512 + plane*256 + beat*16 for N0/N1; row block for SC). At most OUT reads are outstanding.
// STREAM (mode 2): read k (k = 0 .. n_reads-1, 256 B at start + 256k) is issued by slice k mod S (Run-12 contract).
// The tile offsets come from the dispatcher (no multiplier here); entry address = tile base register + (col << 9).
// Run 41 (2026-12-26): input hs (tile height h = 1024 >> hs): SC entry g*h, h B; N0/N1 entry col*h/2, ncols*h/2 B (shifts).
// Run 45 (2026-12-28): tau cleared at start, so STREAM read tags (which never load tau) no longer carry the last
// matrix's tile index (found by the two-copy "nothing survives a start" check; no cycle or result change).
// SF (29 Dec 2026, shared-fetch engine rtl/sf): 1 = planes stored region by region, plan field [9:8] = plane of the region (1 / 2):
// a run is ncols * (h/4) B at (tile base) + ((plane 2 ? d_in : 0) + col) * h/4; the tag offset carries {plane, col, beat}. 0 = unchanged.
// FAULT (verification only): 1 = no 4 KB split, 2 = N1 entries use the N0 base, 3 = unit_end tag on the entry's
// first read instead of its last.
// Run 23 (Astra port 1): Plan RAM addresses 13 b (cur, pr_addr, g_first; depth 4 128).
// PF (Run 22, 2026-12-14): 0 = Run-20 entry pipeline (FETCH -> WAIT -> LOAD -> PREP -> ISSUE for every entry);
// 1 = next-entry prefetch: while the current entry issues, the next entry of the same unit is read from the Plan RAM
// into a 32-b prefetch register, so the entry change goes ISSUE -> LOAD -> PREP -> ISSUE (no FETCH / WAIT, no arbiter
// wait); 2 = prefetch + preload: the next entry's address / length are also formed in the background (ISSUE -> PREP).
`timescale 1ns/1ps
module bs_agu #(
  parameter int SID   = 0,          // slice id
  parameter int S     = 4,
  parameter int OUT   = 16,         // outstanding reads per HP port (A3 §6.3)
  parameter int AW    = 40,
  parameter int TW    = 38,         // tag width
  parameter int PF    = 0,          // Run 22: next-entry prefetch (0 off = adopted, 1 prefetch, 2 prefetch + preload)
  parameter int SF    = 0,          // 1 = one plane per run (rtl/sf)
  parameter int FAULT = 0
) (
  input  logic           clk,
  input  logic           rst_n,
  input  logic           start,
  input  logic [1:0]     mode,
  input  logic [1:0]     hs = 2'd0,     // Run 41: tile height h = 1024 >> hs
  input  logic [12:0]    d_in = 13'd0,  // SF = 1 only: columns per plane region
  input  logic [31:0]    n0_base, n1_base, sc_base,
  input  logic [31:0]    st_start,       // STREAM: start offset (256-B aligned)
  input  logic [31:0]    st_nreads,      // STREAM: number of 256-B reads
  input  logic           disp_done,      // dispatcher has granted every unit
  // dispatcher
  output logic           req,
  input  logic           gnt,
  input  logic [12:0]    g_first,
  input  logic [15:0]    g_tau,
  input  logic [31:0]    g_noff, g_scoff,
  // Plan RAM read port (through the arbiter)
  output logic           pr_req,
  output logic [12:0]    pr_addr,
  input  logic           pr_gnt,
  input  logic           pr_rvalid,
  input  logic [31:0]    pr_data,
  // AXI read address channel
  output logic           arvalid,
  input  logic           arready,
  output logic [AW-1:0]  araddr,
  output logic [7:0]     arlen,
  // tag to the router (pushed with every accepted read address)
  output logic           tq_push,
  output logic [TW-1:0]  tq_tag,
  input  logic           tq_full,
  input  logic           r_done,         // router: one read completed (RLAST accepted)
  output logic           idle,           // no unit in hand, nothing outstanding
  output logic           done            // level: this slice has issued and received everything for the matrix / stream
);
  typedef enum logic [3:0] {IDLE, FETCH, WAIT, LOAD, PREP, ISSUE, SISSUE, FIN} st_t;
  st_t st;
  logic [12:0] cur;                       // Plan RAM address of the current entry
  logic [15:0] tau;
  logic [31:0] n0t, n1t, sct;             // tile bases of the current unit
  logic [31:0] a;                         // byte offset of the next read
  logic [21:0] ro;                        // offset inside the tile region
  logic [21:0] eadr;                      // SF: byte offset of the run (eoff without SF)
  logic [31:0] bsel; logic [21:0] eoff;   // LOAD stage: selected tile base and entry offset
  logic [12:0] rem;                       // beats left in the entry
  logic [1:0]  reg_;
  logic        gend;
  logic [$clog2(OUT+1)-1:0] outst;
  logic [31:0] sk;                        // STREAM: index of the read after the next one of this slice (k + S)

  // ---- 4 KB splitter: len = min(16, rem, beats to the 4 KB boundary)
  logic [8:0]  to4k;
  logic [4:0]  len;
  assign to4k = 9'd256 - {1'b0, a[11:4]};
  always_comb begin
    len  = 5'd16;
    if (rem < 13'd16) len = rem[4:0];
    if (FAULT != 1 && to4k < {4'd0, len}) len = to4k[4:0];
  end
  logic last_rd;                          // this read finishes the entry
  assign last_rd = ({8'd0, len} == rem);
  // Run 20 timing fix: len / last are computed in PREP and registered, so the issue cycle only adds a registered
  // length (an address read every 2nd cycle is 8x what a 16-beat read stream needs)
  logic [4:0] len_r; logic last_r, uend_r;

  assign req     = (st == IDLE) && (mode != 2'd2) && !disp_done;
  // ---- Run 22: next-entry prefetch (PF >= 1). The next entry of the unit is complete in the Plan RAM: the dispatcher
  // grants a unit only after its group_end entry was written.
  logic        pf_pend, pf_have;          // prefetch read granted (data next cycle) / prefetch register valid
  logic [31:0] pf_d;
  logic        pf_want, src_v;
  logic [31:0] src_d;
  assign pf_want = (PF != 0) && ((st == PREP) || (st == ISSUE)) && !gend && !pf_pend && !pf_have;
  assign src_v   = pf_have || (pf_pend && pr_rvalid);   // pr_rvalid always follows a grant by exactly one cycle
  assign src_d   = pf_have ? pf_d : pr_data;
  // entry decode (shared by WAIT and the prefetch path)
  logic [31:0] dec_in, dec_bsel; logic [21:0] dec_eoff, dec_adr; logic [12:0] dec_rem;
  assign dec_in = (st == WAIT) ? pr_data : src_d;
  always_comb begin
    if (dec_in[31:30] == 2'd0) begin      // Run 41: SC block h B = 64 >> hs beats at g*h
      dec_bsel = sct; dec_eoff = {dec_in[29:18], 10'd0} >> hs; dec_rem = 13'd64 >> hs;
    end else begin                        // Run 41: column h/2 B, ncols * (32 >> hs) beats
      dec_bsel = (dec_in[31:30] == 2'd1) ? n0t : n1t; dec_eoff = {1'b0, dec_in[29:18], 9'd0} >> hs; dec_rem = {dec_in[17:10], 5'd0} >> hs;
    end
    dec_adr = dec_eoff;
    if (SF != 0 && dec_in[31:30] != 2'd0) begin        // one plane: column h/4 B, ncols * (16 >> hs) beats
      dec_eoff = ({2'd0, dec_in[29:18], 8'd0} >> hs) | {1'b0, dec_in[9], 20'd0};
      dec_adr  = {1'b0, (dec_in[9] ? d_in : 13'd0) + {1'b0, dec_in[29:18]}, 8'd0} >> hs;
      dec_rem  = {1'b0, dec_in[17:10], 4'd0} >> hs;
    end
  end
  // PF = 2: preload registers (next entry's byte offset, region offset, beats, region, group_end), formed from pf_d
  logic        pl_have; logic [31:0] pl_a; logic [21:0] pl_ro; logic [12:0] pl_rem; logic [1:0] pl_reg; logic pl_gend;
  assign pr_req  = (st == FETCH) || pf_want;
  assign pr_addr = (st == FETCH) ? cur : cur + 13'd1;
  logic can_issue;
  assign can_issue = (outst < $bits(outst)'(OUT)) && !tq_full;
  assign arvalid = ((st == ISSUE) || (st == SISSUE)) && can_issue;
  assign araddr  = {{(AW-32){1'b0}}, a};
  assign arlen   = {3'd0, len_r} - 8'd1;
  assign tq_push = arvalid && arready;
  assign tq_tag  = {tau[11:0], (st == ISSUE) && uend_r, len_r, (st == SISSUE) ? 2'd3 : reg_, ro[21:4]};
  assign idle    = (st == IDLE || st == FIN) && (outst == 0);
  assign done    = (st == FIN) && (outst == 0);

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      st <= IDLE; bsel <= '0; eoff <= '0; eadr <= '0; len_r <= '0; last_r <= 1'b0; uend_r <= 1'b0; cur <= '0; tau <= '0; n0t <= '0; n1t <= '0; sct <= '0; a <= '0; ro <= '0; rem <= '0;
      reg_ <= '0; gend <= 1'b0; outst <= '0; sk <= '0;
      pf_pend <= 1'b0; pf_have <= 1'b0; pf_d <= '0;
      pl_have <= 1'b0; pl_a <= '0; pl_ro <= '0; pl_rem <= '0; pl_reg <= '0; pl_gend <= 1'b0;
    end else begin
      // Run 22 prefetch bookkeeping (overridden below when the entry changes)
      if (pf_want && pr_gnt) pf_pend <= 1'b1;
      if (pf_pend && pr_rvalid) begin pf_pend <= 1'b0; pf_have <= 1'b1; pf_d <= pr_data; end
      if (PF == 2 && pf_have && !pl_have && st != WAIT) begin
        pl_a <= dec_bsel + {10'd0, dec_adr}; pl_ro <= dec_eoff; pl_rem <= dec_rem;
        pl_reg <= pf_d[31:30]; pl_gend <= pf_d[7]; pl_have <= 1'b1;
      end
      // outstanding reads
      outst <= outst + $bits(outst)'(tq_push) - $bits(outst)'(r_done);
      if (start) begin
        tau <= '0;                                // Run 45: STREAM tags carried the previous matrix's tile (formal check)
        if (mode == 2'd2) begin
          sk <= SID + S; a <= st_start + (SID << 8); ro <= '0; rem <= 13'd16; len_r <= 5'd16;
          st <= (SID < st_nreads) ? SISSUE : FIN;
        end else st <= IDLE;
      end else begin
        case (st)
          IDLE: if (gnt) begin
                  cur <= g_first; tau <= g_tau; pf_pend <= 1'b0; pf_have <= 1'b0; pl_have <= 1'b0;
                  n0t <= n0_base + g_noff; n1t <= ((FAULT == 2) ? n0_base : n1_base) + g_noff; sct <= sc_base + g_scoff;
                  st <= FETCH;
                end else if (disp_done && mode != 2'd2) st <= FIN;
          FETCH: if (pr_gnt) st <= WAIT;
          WAIT: if (pr_rvalid) begin
                  // SC: eoff = {g, row block (ro[9:4]), 0}, 64 beats; N0 / N1: eoff = col*512, ncols * 32 beats
                  reg_ <= pr_data[31:30]; gend <= pr_data[7]; bsel <= dec_bsel; eoff <= dec_eoff; eadr <= dec_adr; rem <= dec_rem;
                  pf_pend <= 1'b0; pf_have <= 1'b0;
                  st <= LOAD;
                end
          LOAD: begin a <= bsel + {10'd0, eadr}; ro <= eoff; st <= PREP; end   // Run 20: own cycle for the 32-b add
          PREP: begin
                  len_r <= len; last_r <= last_rd;
                  uend_r <= gend && ((FAULT == 3) ? !last_rd : last_rd);
                  st <= ISSUE;
                end
          ISSUE: if (arvalid && arready) begin
                   a <= a + {23'd0, len_r, 4'd0}; ro <= ro + {13'd0, len_r, 4'd0}; rem <= rem - {8'd0, len_r};
                   if (last_r) begin
                     if (gend) st <= IDLE;
                     else begin
                       cur <= cur + 13'd1;
                       if (PF == 2 && pl_have) begin                    // preloaded: straight to PREP
                         a <= pl_a; ro <= pl_ro; rem <= pl_rem; reg_ <= pl_reg; gend <= pl_gend;
                         pl_have <= 1'b0; pf_have <= 1'b0; pf_pend <= 1'b0; st <= PREP;
                       end else if (PF != 0 && src_v) begin             // prefetched: skip FETCH / WAIT
                         reg_ <= src_d[31:30]; gend <= src_d[7]; bsel <= dec_bsel; eoff <= dec_eoff; eadr <= dec_adr; rem <= dec_rem;
                         pl_have <= 1'b0; pf_have <= 1'b0; pf_pend <= 1'b0; st <= LOAD;
                       end else if (PF != 0 && pf_want && pr_gnt) begin // prefetch granted this cycle: data next cycle
                         pf_pend <= 1'b0; st <= WAIT;
                       end else st <= FETCH;
                     end
                   end else st <= PREP;
                 end
          SISSUE: if (arvalid && arready) begin
                    a <= a + (S << 8); sk <= sk + S;
                    if (sk >= st_nreads) st <= FIN;   // compare only (Run 20: sk + S >= n was the deepest path)
                  end
          FIN: if (start) st <= IDLE;
          default: st <= IDLE;
        endcase
      end
    end
  end
endmodule
