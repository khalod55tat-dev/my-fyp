// bs_dcheck.sv -- checks one descriptor against the DDR window and the scratchpad before anything runs (KV260 board
// layer, 24 Dec 2026). bs_ctrl already rejects bad shapes, budgets and scratchpad overruns; it cannot know which DDR
// bytes belong to the image. This block adds:
//   code 1 (descriptor): block refine, chaining, reserved bits, shape out of range, x / result regions overlapping or
//                        outside the scratchpad, y_dst not 64-word aligned for a normal descriptor
//   code 2 (DDR range):  a region of the job (N0, N1, scales, LM-head Q copy, its scales, or the STREAM block) that is
//                        misaligned, ends beyond win_bytes or overlaps another region
// Sizes: N0 / N1 = 512 d_in n_tiles, scales = 8 d_in n_tiles, Q copy = 1024 n_rows, its scales = 16 n_rows,
// STREAM = 256 n_reads.
// One region per cycle, then one pair per cycle (<= 22 cycles, 0.09 us at 250 MHz), so no path is longer than a 33-b
// add or compare. (The single-cycle validator in BitSieve-FPGA-LLM-Decoding chains a multiply, adds and compares.)
// Run 43 (2026-12-27): tile height h = 1024 >> hs (hs = w6[27:26] of a normal descriptor, A3 §7.1 since Run 41). N0 / N1
// and scales shrink with h (512 d_in n_tiles >> hs, 8 d_in n_tiles >> hs), the result region is n_tiles * h words, the
// tile count is bounded only by that region (n_tiles <= 256, n_tiles * h + y_dst <= 8 192; was n_tiles <= 8). w6[31:28]
// and w6[25:16] must stay 0 in a normal descriptor (n_pad is a head field); head and STREAM descriptors keep w6[31:26] = 0.
// The shifted sizes are registered in D_SIZE, so the region table sees no variable shifter. nohs (simulation only, the
// shell's planted fault 10) checks every descriptor as if h were 1 024.
`timescale 1ns/1ps
module bs_dcheck (
  input  logic          clk,
  input  logic          rst_n,
  input  logic          go,
  input  logic [255:0]  desc,
  input  logic [31:0]   rq_base, rsc_base,     // LM-head pass-2 regions (CSRs)
  input  logic [32:0]   win_bytes,             // image size (all bases are byte offsets into the image)
  input  logic          win_ok,                // window itself is sane, watchdog not 0
  input  logic          nohs,                  // planted fault (Run 43): ignore hs (0 in bs_kv260)
  output logic          done,                  // pulse
  output logic [1:0]    code,                  // 0 fine, 1 descriptor, 2 DDR range (valid with done)
  output logic [13:0]   y_end                  // end of the result region (64-b words), for the shell
);
  wire [31:0] w0 = desc[31:0], w1 = desc[63:32], w5 = desc[191:160], w6 = desc[223:192];
  wire [1:0]  mode   = w0[1:0];
  wire        strm   = (mode == 2'd2);
  wire        topk   = w0[25] && !strm;
  wire        refi   = w0[6] && topk;
  wire [15:0] d_in   = w1[15:0], nt = w1[31:16];
  wire [15:0] x_src  = w5[15:0], y_dst = w5[31:16];
  wire [1:0]  hs     = (strm || topk || nohs) ? 2'd0 : w6[27:26];   // Run 43: tile height h = 1024 >> hs

  typedef enum logic [2:0] {D_IDLE, D_SIZE, D_FIELD, D_REG, D_PAIR, D_END} st_t;
  st_t st;
  logic [14:0] gt;                             // d_in/128 * n_tiles
  logic [18:0] nrows;
  logic [18:0] ye;                             // end of the results in 64-b words (n_tiles * 1 024 needs 19 b)
  logic [17:0] xe, ys;                         // region ends: x in 32-b words, y start in 32-b words
  logic [32:0] nsz, ssz;                       // Run 43: N0 / N1 and scale region sizes, already shifted by hs
  logic        bad1, bad2;
  // region table
  logic [2:0]  i, j;
  logic [4:0]  used;
  logic [32:0] lo [0:4], hi [0:4];
  logic [32:0] b_sel, z_sel; logic al;
  always_comb begin
    b_sel = '0; z_sel = '0; al = 1'b1;
    case (i)
      3'd0: begin b_sel = {1'b0, desc[95:64]};   z_sel = strm ? {1'b0, w1[23:0], 8'd0} : nsz; al = strm ? (b_sel[7:0] == 8'd0) : (b_sel[3:0] == 4'd0); end
      3'd1: begin b_sel = {1'b0, desc[127:96]};  z_sel = nsz;                    al = (b_sel[3:0] == 4'd0); end
      3'd2: begin b_sel = {1'b0, desc[159:128]}; z_sel = ssz;                    al = (b_sel[3:0] == 4'd0); end
      3'd3: begin b_sel = {1'b0, rq_base};       z_sel = {4'd0, nrows, 10'd0};   al = (b_sel[9:0] == 10'd0); end
      default: begin b_sel = {1'b0, rsc_base};   z_sel = {10'd0, nrows, 4'd0};   al = (b_sel[3:0] == 4'd0); end
    endcase
  end
  assign code  = bad1 ? 2'd1 : bad2 ? 2'd2 : 2'd0;
  assign y_end = ye[13:0];
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      st <= D_IDLE; done <= 1'b0; bad1 <= 1'b0; bad2 <= 1'b0; i <= '0; j <= '0; used <= '0;
      gt <= '0; nrows <= '0; ye <= '0; xe <= '0; ys <= '0; nsz <= '0; ssz <= '0;
      for (int k = 0; k < 5; k++) begin lo[k] <= '0; hi[k] <= '0; end
    end else begin
      done <= 1'b0;
      case (st)
        D_IDLE: if (go) begin
          bad1 <= 1'b0; bad2 <= 1'b0; i <= '0;
          gt    <= 15'(d_in[12:7] * nt[8:0]);
          nrows <= {nt[8:0], 10'd0} - {9'd0, w6[25:16]};
          used  <= {refi, refi, !strm, mode == 2'd1, 1'b1};
          st    <= D_SIZE;
        end
        D_SIZE: begin
          ye <= {3'd0, y_dst} + (strm ? 19'd0 : refi ? ((19'd2 << w0[29:26]) + 19'd2) : topk ? (19'd1 << w0[29:26]) : ({nt[8:0], 10'd0} >> hs));
          nsz <= {2'd0, gt, 16'd0} >> hs;
          ssz <= {8'd0, gt, 10'd0} >> hs;
          ys <= {1'b0, y_dst, 1'b0};
          xe <= {2'd0, x_src} + {5'd0, d_in[14:2]};
          st <= D_FIELD;
        end
        D_FIELD: begin
          bad1 <= w0[31] || w0[7] || (w6[15:0] != 16'd0) || !win_ok ||
                  (strm ? (w1 == 32'd0 || w1[31:24] != 8'd0 || w0[6] || w0[25] || w0[30])
                        : (d_in == 16'd0 || d_in > 16'd4096 || d_in[6:0] != 7'd0 || nt == 16'd0 || nt > 16'd256 ||
                           (!topk && (y_dst[5:0] != 6'd0 || w6[31:28] != 4'd0 || w6[25:16] != 10'd0 || w0[6] || w0[30])) ||
                           (topk && w6[31:26] != 6'd0) || ye > 19'd8192 || xe > 18'd16384 ||
                           ({3'd0, x_src} < {ye[17:0], 1'b0} && ys < xe)));      // x and results overlap (32-b words)
          st <= D_REG;
        end
        D_REG: begin
          lo[i] <= b_sel; hi[i] <= b_sel + z_sel;
          if (used[i] && !al) bad2 <= 1'b1;
          if (i == 3'd4) begin i <= 3'd0; j <= 3'd0; st <= D_PAIR; end else i <= i + 3'd1;
        end
        D_PAIR: begin                          // j = i: end of region i against the window; j < i: regions i and j overlap
          if (i == j) begin if (used[i] && hi[i] > win_bytes) bad2 <= 1'b1; end
          else if (used[i] && used[j] && lo[i] < hi[j] && lo[j] < hi[i]) bad2 <= 1'b1;
          if (j == i) begin j <= 3'd0; if (i == 3'd4) st <= D_END; else i <= i + 3'd1; end
          else j <= j + 3'd1;
        end
        D_END: begin done <= 1'b1; st <= D_IDLE; end
        default: st <= D_IDLE;
      endcase
    end
endmodule
