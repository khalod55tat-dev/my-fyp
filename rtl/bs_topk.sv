// bs_topk.sv -- BitSieve A3.1 LM-head top-K tracker (A3 §6.6), RTL block 9 (Run 27, 2026-12-16).
//
// Sits on the reduce output (y_valid / y_ready / y_tau / y_row / y_data: 4 rows per beat, rows 1024*tau + y_row + 16k)
// when the descriptor sets topk_en. Keeps the K = 2^log2k largest rows (K <= 2^LK, default LK = 9 -> K <= 512) and
// writes them to the scratchpad sorted by key, descending (o_addr = o_base + i, i = 0 is the largest).
//
// Key (Run 12 rule, uniform-S head): ok = y_int + 2^35 (36 b, = y with the sign bit flipped); compared value
// {ok, ~row[17:0]} (54 b), so equal y go to the lower row. Rows >= n_rows (padding of the last tile) are ignored.
//
// Structure (A3 §6.6 Run 12, as built):
//   * beat register: one reduce beat; in the run phase each lane is pre-filtered against the threshold register
//     (= heap minimum = root) when the beat is accepted; only candidates are kept. The threshold only rises, so a
//     stale threshold only lets extra candidates through; every candidate is compared again with the live root
//     when it leaves the FIFO.
//   * insert FIFO of 8 keys (up to 4 pushes per cycle, all lanes of a beat at once; a beat waits while they do
//     not fit -> y_ready low = reduce stall).
//   * min-heap of K nodes: node 1 (the root) in a register, nodes 2p / 2p+1 as one sibling pair at address p-1 of a
//     simple dual-port RAM (one read port, one write port with a half-word enable each; 2^(LK-1) x 2 x 54 b).
//     Sift-down: read the children's pair, compare, write the parent, read the next pair: one level per cycle.
//   * fill: the first K valid rows are written straight into the heap, one per cycle (the spec said 4 per cycle;
//     1 per cycle needs one write port and is hidden inside the first tile, see the Run-27 report), then Floyd's
//     heapify (nodes K/2 .. 1).
//   * insert: pop the FIFO head; if it beats the live root, replace the root and sift down (heapreplace).
//   * output: K extract-min steps (min to o_base + K - 1, ..., max to o_base), so the scratchpad holds the
//     golden order (topk_reference: descending {ok, ~row}).
// Output word (64 b, = the Run-12 topk.hex format): [57:40] row, [39:0] ok (zero-extended).
// Precondition (descriptor check, firmware): K <= n_rows, n_rows <= 1024 * n_tiles, 1 <= log2k <= LK.
// FAULT (verification only): 1 tie-break ignores the row, 2 FIFO pop inserts without re-comparing with the root,
//   3 sift ignores the right child, 4 heapify skips node K/2, 5 output written in ascending address order,
//   6 rows >= n_rows not masked, 7 FIFO admits one key too many (overwrites the oldest).
`timescale 1ns/1ps
module bs_topk #(
  parameter int LK    = 9,
  parameter int FAULT = 0
) (
  input  logic              clk,
  input  logic              rst_n,
  input  logic              start,
  input  logic [3:0]        log2k,
  input  logic [17:0]       n_rows,
  input  logic [15:0]       n_tiles,
  input  logic [15:0]       o_base,
  // reduce output stream
  input  logic              y_valid,
  output logic              y_ready,
  input  logic [15:0]       y_tau,
  input  logic [9:0]        y_row,
  input  logic [4*36-1:0]   y_data,
  // result stream (scratchpad port B)
  output logic              o_valid,
  input  logic              o_ready,
  output logic [15:0]       o_addr,
  output logic [63:0]       o_data,
  output logic              busy,
  output logic              done,
  // monitor
  output logic [31:0]       st_cand,      // keys pushed into the FIFO
  output logic [31:0]       st_ins,       // heap inserts (root replaced)
  output logic [31:0]       st_stall,     // cycles with y_valid && !y_ready while busy
  output logic [31:0]       st_cyc        // cycles from start to done
);
  localparam int KW = 54, NW = LK + 1, PD = 1 << (LK - 1);

  function automatic logic gt(input logic [KW-1:0] a, input logic [KW-1:0] b);
    if (FAULT == 1) gt = (a >> 18) > (b >> 18);
    else            gt = a > b;
  endfunction

  // ---------------- heap storage ----------------
  logic [KW-1:0] mlo [0:PD-1];               // node 2p   at address p-1
  logic [KW-1:0] mhi [0:PD-1];               // node 2p+1 at address p-1
  logic [KW-1:0] rd_lo, rd_hi, root;
  logic          re, we;  logic [LK-2:0] ra, wa;  logic whi;  logic [KW-1:0] wd;
  // ra has no reset so that synthesis can use it as the block RAM's address register (Yosys: 2 RAMB36E2 instead of
  // 64 RAM64M8 + read muxes); it is always written before the first read.
  // write and read controls are registered by the FSM below: a write requested in cycle t lands at the end of
  // cycle t+1; a read requested in cycle t (address register ra) gives its data in cycle t+1 (= a block RAM whose
  // address register is ra). A read sees every write requested in an earlier cycle; the FSM never reads and writes
  // the same pair in one cycle (sift writes pair ni/2 and reads pair ci = 2ni or 2ni+1).
  always_ff @(posedge clk) begin
    if (we && !whi) mlo[wa] <= wd;
    if (we &&  whi) mhi[wa] <= wd;
  end
  assign rd_lo = mlo[ra];
  assign rd_hi = mhi[ra];

  // ---------------- phases / engine ----------------
  typedef enum logic [1:0] {PH_IDLE, PH_FILL, PH_HEAP, PH_RUN} ph_t;
  typedef enum logic [3:0] {E_IDLE, E_HRD, E_HLD, E_SIFT, E_FIN, E_XOUT, E_XLD, E_DONE} es_t;
  ph_t ph; es_t es;
  logic [NW-1:0] K, hs, f, ih, ni;           // K, heap size, fill count, heapify node, sift node
  logic [KW-1:0] v;                          // value being sifted
  logic          in_done, xmode;
  logic [31:0]   beats, nbeats;
  always_comb K = (NW)'(1) << log2k;

  // ---------------- beat register + pre-filter ----------------
  logic [KW-1:0] bk [0:3]; logic [3:0] bv;   // pending lanes (fill: rows; run: candidates)
  logic [KW-1:0] ik [0:3]; logic [3:0] iv, ic;
  always_comb begin
    for (int k = 0; k < 4; k++) begin
      logic [17:0] row; logic [35:0] y;
      row   = {y_tau[7:0], y_row + 10'(16 * k)};
      y     = y_data[36*k +: 36];
      ik[k] = {~y[35], y[34:0], ~row};
      iv[k] = (FAULT == 6) ? 1'b1 : (row < n_rows);
      ic[k] = iv[k] && gt(ik[k], root);
    end
  end
  // FIFO
  logic [KW-1:0] fq [0:7]; logic [2:0] fh; logic [3:0] fc;
  logic [2:0] npend; always_comb npend = 3'(bv[0]) + 3'(bv[1]) + 3'(bv[2]) + 3'(bv[3]);
  wire  fpush = (ph == PH_RUN) && (bv != 0) && ((FAULT == 7) ? (fc + npend <= 9) : (fc + npend <= 8));
  wire  fpop  = (es == E_IDLE) && (ph == PH_RUN) && (fc != 0);
  // fill consumes the lowest pending lane each cycle
  logic [1:0] fl; always_comb begin fl = 0; for (int k = 3; k >= 0; k--) if (bv[k]) fl = 2'(k); end
  wire  fcons = (ph == PH_FILL) && (bv != 0) && (f < K);
  wire  bclr  = fpush || (fcons && ((bv & (bv - 4'd1)) == 0));
  assign y_ready = busy && !in_done && ((ph == PH_FILL || ph == PH_HEAP || ph == PH_RUN)) && ((bv == 0) || bclr);
  wire  yacc = y_valid && y_ready;

  // ---------------- sift helpers ----------------
  // children of node ni are nodes 2ni (rd_lo) and 2ni+1 (rd_hi) at address ni-1
  logic c1ok, sel1, mlt; logic [KW-1:0] m; logic [NW-1:0] ci;
  always_comb begin
    // three compares in parallel (not min-child then compare: one 54-b compare level instead of two, Yosys depth)
    c1ok = ({ni, 1'b1} <= {1'b0, hs});
    sel1 = (FAULT == 3) ? 1'b0 : (c1ok && gt(rd_lo, rd_hi));
    m    = sel1 ? rd_hi : rd_lo;
    ci   = NW'({ni, sel1});
    mlt  = sel1 ? gt(v, rd_hi) : gt(v, rd_lo);
  end
  function automatic logic haskids(input logic [NW-1:0] n, input logic [NW-1:0] sz);
    haskids = ({n, 1'b0} <= {1'b0, sz});
  endfunction

  wire [NW-1:0] heap0 = (FAULT == 4) ? (K >> 1) - 1 : (K >> 1);
  logic [63:0] owd; always_comb owd = {6'd0, ~root[17:0], 4'd0, root[KW-1:18]};

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      ph <= PH_IDLE; es <= E_IDLE; busy <= 0; done <= 0; bv <= 0; fh <= 0; fc <= 0; f <= 0; hs <= 0; ih <= 0; ni <= 0;
      v <= '0; root <= '0; in_done <= 0; beats <= 0; nbeats <= 0; xmode <= 0; re <= 0; we <= 0; wa <= 0;   // ra: no reset (BRAM address register)
      whi <= 0; wd <= '0; o_valid <= 0; o_addr <= 0; o_data <= 0;
      st_cand <= 0; st_ins <= 0; st_stall <= 0; st_cyc <= 0;
    end else if (start) begin
      ph <= PH_FILL; es <= E_IDLE; busy <= 1; done <= 0; bv <= 0; fh <= 0; fc <= 0; f <= 0; hs <= K; xmode <= 0;
      in_done <= 0; beats <= 0; nbeats <= {8'd0, n_tiles, 8'd0}; re <= 0; we <= 0; o_valid <= 0;
      st_cand <= 0; st_ins <= 0; st_stall <= 0; st_cyc <= 0;
    end else begin
      re <= 0; we <= 0;
      if (busy) st_cyc <= st_cyc + 1;
      if (y_valid && !y_ready && busy && !in_done) st_stall <= st_stall + 1;
      // ---- input side ----
      if (yacc) begin
        beats <= beats + 1;
        if (beats + 1 == nbeats) in_done <= 1;
        for (int k = 0; k < 4; k++) bk[k] <= ik[k];
        bv <= (ph == PH_RUN) ? ic : iv;
      end else if (bclr) bv <= 0;
      if (fcons) begin                                       // fill: node f+1 <- lane fl
        if (!yacc && !bclr) bv[fl] <= 1'b0;
        if (f == 0) root <= bk[fl];
        else begin we <= 1; wa <= (LK-1)'(((32'(f) + 1) >> 1) - 1); whi <= f[0] ? 1'b0 : 1'b1; wd <= bk[fl]; end
        // node f+1: even -> lo (f odd), odd -> hi (f even)
        f <= f + 1;
        if (f + 1 == K) begin ph <= PH_HEAP; ih <= heap0; es <= E_HRD; end
      end
      // (fill ending inside a beat: the leftover lanes stay pending and enter the FIFO unfiltered in the run phase)
      // FIFO push / pop
      begin
        logic [2:0] wp; logic [3:0] fcn; logic [2:0] fhn;
        wp = fh + fc[2:0]; fcn = fc; fhn = fh;
        if (fpop) begin fhn = fh + 1; fcn = fcn - 1; end
        if (fpush) begin
          for (int k = 0; k < 4; k++) if (bv[k]) begin fq[wp] <= bk[k]; wp = wp + 1; end
          fcn = fcn + 4'(npend); st_cand <= st_cand + 32'(npend);
          if (FAULT == 7 && fcn > 8) begin fhn = fhn + 3'(fcn - 8); fcn = 8; end
        end
        fc <= fcn; fh <= fhn;
      end
      if (in_done && ph == PH_RUN && es == E_IDLE && fc == 0 && bv == 0 && !yacc && !xmode) begin
        xmode <= 1; es <= E_XOUT;
      end
      // ---- heap engine ----
      case (es)
        E_IDLE: if (fpop) begin
          if ((FAULT == 2) || gt(fq[fh], root)) begin
            st_ins <= st_ins + 1; v <= fq[fh]; ni <= 1;
            re <= 1; ra <= '0; es <= E_SIFT;                 // K >= 2: the root always has a child pair
          end
        end
        E_HRD: begin                                         // read node ih (its pair), or take the root
          if (ih == 1) begin v <= root; ni <= 1; re <= 1; ra <= '0; es <= E_SIFT; end
          else begin re <= 1; ra <= (LK-1)'((32'(ih) >> 1) - 1); es <= E_HLD; end
        end
        E_HLD: begin
          v <= ih[0] ? rd_hi : rd_lo; ni <= ih;
          if (haskids(ih, hs)) begin re <= 1; ra <= (LK-1)'(ih - 1); es <= E_SIFT; end
          else es <= E_FIN;                                 // (not reached in heapify: ih <= K/2 has a child)
        end
        E_SIFT: begin
          if (mlt) begin                                     // a child is smaller: move it up
            if (ni == 1) root <= m; else begin we <= 1; wa <= (LK-1)'((32'(ni) >> 1) - 1); whi <= ni[0]; wd <= m; end
            ni <= ci;
            if (haskids(ci, hs)) begin re <= 1; ra <= (LK-1)'(ci - 1); end
            else es <= E_FIN;
          end else begin
            if (ni == 1) root <= v; else begin we <= 1; wa <= (LK-1)'((32'(ni) >> 1) - 1); whi <= ni[0]; wd <= v; end
            es <= E_IDLE;
          end
        end
        E_FIN: begin
          if (ni == 1) root <= v; else begin we <= 1; wa <= (LK-1)'((32'(ni) >> 1) - 1); whi <= ni[0]; wd <= v; end
          es <= E_IDLE;
        end
        E_XOUT: begin                                        // emit the root, fetch the last node
          if (!o_valid) begin
            o_valid <= 1; o_data <= owd;
            o_addr  <= (FAULT == 5) ? o_base + 16'(K - hs) : o_base + 16'(hs - 1);
          end else if (o_ready) begin
            o_valid <= 0;
            if (hs == 1) es <= E_DONE;
            else begin re <= 1; ra <= (LK-1)'((32'(hs) >> 1) - 1); hs <= hs - 1; es <= E_XLD; end
          end
        end
        E_XLD: begin                                         // v <- old last node (index hs + 1 now)
          v <= (hs[0] == 1'b0) ? rd_hi : rd_lo; ni <= 1;
          if (hs == 1) begin root <= (hs[0] == 1'b0) ? rd_hi : rd_lo; es <= E_XOUT; end
          else begin re <= 1; ra <= '0; es <= E_SIFT; end
        end
        E_DONE: begin busy <= 0; done <= 1; ph <= PH_IDLE; es <= E_IDLE; end
        default: es <= E_IDLE;
      endcase
      // heapify sequencing: when the engine returns to idle in the heap phase, take the next node
      if (ph == PH_HEAP && (es == E_SIFT && !mlt || es == E_FIN)) begin
        if (ih == 1) begin ph <= PH_RUN; es <= E_IDLE; end
        else begin ih <= ih - 1; es <= E_HRD; end
      end
      if (xmode && (es == E_SIFT && !mlt || es == E_FIN)) es <= E_XOUT;
    end
  end
endmodule
