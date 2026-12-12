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
// FAULT (verification only): 1 = no 4 KB split, 2 = N1 entries use the N0 base, 3 = unit_end tag on the entry's
// first read instead of its last.
`timescale 1ns/1ps
module bs_agu #(
  parameter int SID   = 0,          // slice id
  parameter int S     = 4,
  parameter int OUT   = 16,         // outstanding reads per HP port (A3 §6.3)
  parameter int AW    = 40,
  parameter int TW    = 38,         // tag width
  parameter int FAULT = 0
) (
  input  logic           clk,
  input  logic           rst_n,
  input  logic           start,
  input  logic [1:0]     mode,
  input  logic [31:0]    n0_base, n1_base, sc_base,
  input  logic [31:0]    st_start,       // STREAM: start offset (256-B aligned)
  input  logic [31:0]    st_nreads,      // STREAM: number of 256-B reads
  input  logic           disp_done,      // dispatcher has granted every unit
  // dispatcher
  output logic           req,
  input  logic           gnt,
  input  logic [11:0]    g_first,
  input  logic [15:0]    g_tau,
  input  logic [31:0]    g_noff, g_scoff,
  // Plan RAM read port (through the arbiter)
  output logic           pr_req,
  output logic [11:0]    pr_addr,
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
  logic [11:0] cur;                       // Plan RAM address of the current entry
  logic [15:0] tau;
  logic [31:0] n0t, n1t, sct;             // tile bases of the current unit
  logic [31:0] a;                         // byte offset of the next read
  logic [21:0] ro;                        // offset inside the tile region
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
  assign pr_req  = (st == FETCH);
  assign pr_addr = cur;
  logic can_issue;
  assign can_issue = (outst < OUT) && !tq_full;
  assign arvalid = ((st == ISSUE) || (st == SISSUE)) && can_issue;
  assign araddr  = {{(AW-32){1'b0}}, a};
  assign arlen   = {3'd0, len_r} - 8'd1;
  assign tq_push = arvalid && arready;
  assign tq_tag  = {tau[11:0], (st == ISSUE) && uend_r, len_r, (st == SISSUE) ? 2'd3 : reg_, ro[21:4]};
  assign idle    = (st == IDLE || st == FIN) && (outst == 0);
  assign done    = (st == FIN) && (outst == 0);

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      st <= IDLE; bsel <= '0; eoff <= '0; len_r <= '0; last_r <= 1'b0; uend_r <= 1'b0; cur <= '0; tau <= '0; n0t <= '0; n1t <= '0; sct <= '0; a <= '0; ro <= '0; rem <= '0;
      reg_ <= '0; gend <= 1'b0; outst <= '0; sk <= '0;
    end else begin
      // outstanding reads
      outst <= outst + (tq_push ? 1'b1 : 1'b0) - (r_done ? 1'b1 : 1'b0);
      if (start) begin
        if (mode == 2'd2) begin
          sk <= SID + S; a <= st_start + (SID << 8); ro <= '0; rem <= 13'd16; len_r <= 5'd16;
          st <= (SID < st_nreads) ? SISSUE : FIN;
        end else st <= IDLE;
      end else begin
        case (st)
          IDLE: if (gnt) begin
                  cur <= g_first; tau <= g_tau;
                  n0t <= n0_base + g_noff; n1t <= ((FAULT == 2) ? n0_base : n1_base) + g_noff; sct <= sc_base + g_scoff;
                  st <= FETCH;
                end else if (disp_done && mode != 2'd2) st <= FIN;
          FETCH: if (pr_gnt) st <= WAIT;
          WAIT: if (pr_rvalid) begin
                  reg_ <= pr_data[31:30]; gend <= pr_data[7];
                  if (pr_data[31:30] == 2'd0) begin
                    bsel <= sct; eoff <= {pr_data[29:18], 10'd0};      // {g, row block (ro[9:4]), 0}
                    rem  <= 13'd64;
                  end else begin
                    bsel <= (pr_data[31:30] == 2'd1) ? n0t : n1t; eoff <= {1'b0, pr_data[29:18], 9'd0};
                    rem  <= {pr_data[17:10], 5'd0};                    // ncols * 32 beats
                  end
                  st <= LOAD;
                end
          LOAD: begin a <= bsel + {10'd0, eoff}; ro <= eoff; st <= PREP; end   // Run 20: own cycle for the 32-b add
          PREP: begin
                  len_r <= len; last_r <= last_rd;
                  uend_r <= gend && ((FAULT == 3) ? !last_rd : last_rd);
                  st <= ISSUE;
                end
          ISSUE: if (arvalid && arready) begin
                   a <= a + {23'd0, len_r, 4'd0}; ro <= ro + {13'd0, len_r, 4'd0}; rem <= rem - {8'd0, len_r};
                   if (last_r) begin
                     if (gend) st <= IDLE;
                     else begin cur <= cur + 12'd1; st <= FETCH; end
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
