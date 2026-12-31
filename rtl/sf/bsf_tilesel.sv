// bsf_tilesel.sv -- tile choice of the word-cluster LM head (Run 48, 30 Dec 2026). Golden: tile_bins() and tile_cut() in model/golden/bitsieve_sf.py.
//
// collect : the outputs of the probe matrix (one row per tile, K tokens, 4 rows per beat, in the order of bs_reduce) go into a RAM; the best value of every token is kept.
// bins    : distance of a tile = least over the used tokens of (best_k - y_k) * w_k (w_k makes the x scales of the tokens equal), as a 6-bit bin:
//           bin = (min(gap >> sh, 2^24 - 1) * w) >> 19, everything from 32 on counts as far away. 4 tiles per cycle; histogram of bins 0 .. 31.
// flags   : (Run 49) two bits per tile: fm = "a word of this tile occurs in the text so far", fp = "a word of this tile often follows a word of this pass" (f_next).
//           A flagged tile gets f_bon bins off its distance (not below 0); f_bon = 0: as before. f_we sets one bit; write the flags of a pass before its start.
//           f_clr (new text) empties both; fp is emptied by itself once the list is made. Each takes 2^AB cycles with f_busy high: no f_we then.
// scan    : one cut, like the column choice: bins are added from 0 up to bmax while the number of tiles stays within p_max (bin 0 always).
// list    : the tiles below the cut, one per cycle, at most p_max. n_list is the final number of tiles once l_done is high.
// FAULT (verification only): 1 = first token's best value never updated after the first beat, 2 = unused tokens take part, 3 = weights ignored, 4 = scan compares with < instead of <=,
// 5 = bonus wraps below 0, 6 = f_clr leaves the old flags, 7 = flags of the wrong tile in a beat, 8 = fp is not emptied after the pass
`timescale 1ns/1ps
module bsf_tilesel #(parameter int K = 4, parameter int AB = 9, parameter int FAULT = 0) (   // AB: log2 of the beats (4 tiles each)
  input  logic               clk, rst_n, start,
  input  logic [AB:0]        n_beats,             // beats of the probe job = its rows / 4
  input  logic [11:0]        n_cl,                // tiles (rows above are padding)
  input  logic [K-1:0]       used,
  input  logic [8*K-1:0]     w,
  input  logic [3:0]         sh,
  input  logic [4:0]         bmax,
  input  logic [11:0]        p_max,
  input  logic               f_clr, f_we, f_next,
  input  logic [AB+1:0]      f_tile,
  input  logic [5:0]         f_bon,
  output logic               f_busy,
  input  logic               y_valid,             // always taken
  input  logic [K*144-1:0]   y_data,
  output logic               l_valid,
  output logic [11:0]        l_tile,
  output logic [11:0]        n_list,
  output logic               l_done
);
  function automatic logic [17:0] row0(input logic [AB-1:0] b); row0 = {{(16-AB){1'b0}}, b[AB-1:4], 2'b00, b[3:0]}; endfunction
  function automatic logic signed [35:0] smax(input logic signed [35:0] a, input logic signed [35:0] b); smax = (a > b) ? a : b; endfunction
  localparam logic signed [35:0] LOW = {1'b1, 35'd0};
  typedef enum logic [2:0] {COLLECT, SETTLE, BINS, FLUSH, SCAN, LIST, FIN} st_t;
  st_t st; logic [3:0] wt; logic [AB:0] wb, rb;
  // ---------------- collect
  (* ram_style = "block" *) logic [K*144-1:0] mem [0:(1<<AB)-1];
  logic v1, v2, fst; logic signed [35:0] m1 [K][4], m2 [K][2], best [K];
  wire take = y_valid && (st == COLLECT) && (wb != n_beats);
  always_ff @(posedge clk) if (take) mem[wb[AB-1:0]] <= y_data;
  always_ff @(posedge clk) for (int k = 0; k < K; k++) begin
    for (int m = 0; m < 4; m++) m1[k][m] <= (row0(wb[AB-1:0]) + 18'(16 * m) < {6'd0, n_cl}) ? y_data[144*k + 36*m +: 36] : LOW;
    m2[k][0] <= smax(m1[k][0], m1[k][1]); m2[k][1] <= smax(m1[k][2], m1[k][3]);
    if (start) best[k] <= LOW;
    else if (v2 && !(FAULT == 1 && k == 0 && !fst)) best[k] <= smax(best[k], smax(m2[k][0], m2[k][1]));
  end
  // ---------------- flags, 4 tiles per word: fm = words of the text, fp = words expected in this pass
  logic [AB:0] fc; logic fall; logic [3:0] fq, f6; logic fend;
  (* ram_style = "distributed" *) logic [3:0] fm [0:(1<<AB)-1];
  (* ram_style = "distributed" *) logic [3:0] fp [0:(1<<AB)-1];
  assign f_busy = !fc[AB]; wire [AB-1:0] fa = f_busy ? fc[AB-1:0] : {f_tile[AB+1:6], f_tile[3:0]};
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin fc <= '0; fall <= 1'b1; end
    else if (f_clr) begin fc <= '0; fall <= 1'b1; end
    else if (fend && fc[AB] && FAULT != 8) begin fc <= '0; fall <= 1'b0; end      // the list is made: empty fp for the next pass
    else if (f_busy) fc <= fc + 1'b1;
  always_ff @(posedge clk) begin
    for (int m = 0; m < 4; m++) begin
      if ((f_busy && fall && FAULT != 6) || (f_we && !f_busy && !f_next && f_tile[5:4] == 2'(m))) fm[fa][m] <= !f_busy;
      if (f_busy || (f_we && f_next && f_tile[5:4] == 2'(m))) fp[fa][m] <= !f_busy;
    end
    fq <= fm[pb[4]] | fp[pb[4]];
  end
  // ---------------- bins: 1 RAM read | 2 gap | 3 shift, limit | 4, 5 multiply | 6 least of the tokens | 7 flags | 8 bin RAM, match counts | 9 histogram
  logic [7:1] pv; logic [AB-1:0] pb [1:7]; logic [K*144-1:0] rd; logic [36:0] g2 [K][4]; logic [23:0] g3 [K][4]; logic [31:0] p4 [K][4], p5 [K][4]; logic [3:0] in6, ok7; logic [12:0] b6 [4]; logic [4:0] b7 [4];
  logic [23:0] bram [0:(1<<AB)-1]; logic [2:0] inc [32]; logic [11:0] H [32];
  always_ff @(posedge clk) begin
    rd <= mem[rb[AB-1:0]]; pb[1] <= rb[AB-1:0]; for (int i = 2; i <= 7; i++) pb[i] <= pb[i-1];
    for (int k = 0; k < K; k++) for (int m = 0; m < 4; m++) begin
      logic [36:0] s; s = g2[k][m] >> sh;
      g2[k][m] <= 37'(best[k]) - 37'($signed(rd[144*k + 36*m +: 36])); g3[k][m] <= (s[36:24] != '0) ? 24'hFF_FFFF : s[23:0];
      p4[k][m] <= 32'(g3[k][m]) * 32'((FAULT == 3) ? 8'd255 : w[8*k +: 8]); p5[k][m] <= p4[k][m];
    end
    f6 <= (FAULT == 7) ? {fq[2:0], fq[3]} : fq;
    for (int m = 0; m < 4; m++) begin logic [12:0] b; b = 13'h1FFF;
      for (int k = 0; k < K; k++) if ((used[k] || FAULT == 2) && p5[k][m][31:19] < b) b = p5[k][m][31:19];
      b6[m] <= b; in6[m] <= (row0(pb[5]) + 18'(16 * m) < {6'd0, n_cl});
    end
    for (int m = 0; m < 4; m++) begin logic [13:0] b; b = {1'b0, b6[m]} - (f6[m] ? 14'(f_bon) : 14'd0);
      if (b[13] && FAULT != 5) b = '0;
      ok7[m] <= in6[m] && (b[12:5] == '0); b7[m] <= b[4:0];
    end
    if (pv[7]) bram[pb[7]] <= {ok7[3], b7[3], ok7[2], b7[2], ok7[1], b7[1], ok7[0], b7[0]};
    for (int b = 0; b < 32; b++) begin logic [2:0] n; n = '0; for (int m = 0; m < 4; m++) n = n + 3'(ok7[m] && b7[m] == 5'(b)); inc[b] <= pv[7] ? n : 3'd0; H[b] <= (st == COLLECT) ? 12'd0 : H[b] + 12'(inc[b]); end
  end
  // ---------------- scan and list
  logic [5:0] cut; logic [12:0] sum; logic [12:0] sum_n; assign sum_n = sum + 13'(H[cut[4:0]]);
  wire fits = (FAULT == 4) ? (sum_n < {1'b0, p_max}) : (sum_n <= {1'b0, p_max});
  logic [23:0] lq; logic lv; logic [AB-1:0] lb; logic [3:0] hit, left; logic [1:0] pick;
  always_comb begin
    for (int m = 0; m < 4; m++) hit[m] = lq[6*m + 5] && ({1'b0, lq[6*m +: 5]} < cut) && left[m];
    pick = hit[0] ? 2'd0 : hit[1] ? 2'd1 : hit[2] ? 2'd2 : 2'd3;
  end
  wire [3:0] rest = hit & (hit - 4'd1);
  wire       next = !lv || (rest == 4'd0);                 // this beat has at most one tile left
  wire       emit = (st == LIST) && lv && (hit != 4'd0) && (n_list != p_max);
  always_ff @(posedge clk) if (st == LIST && next) lq <= bram[rb[AB-1:0]];
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin st <= FIN; fend <= 1'b0; wt <= '0; wb <= '0; rb <= '0; v1 <= 1'b0; v2 <= 1'b0; fst <= 1'b1; pv <= '0; cut <= '0; sum <= '0; lv <= 1'b0; lb <= '0; left <= '0; l_valid <= 1'b0; l_tile <= '0; n_list <= '0; l_done <= 1'b0; end
    else if (start) begin st <= COLLECT; fend <= 1'b0; wt <= '0; wb <= '0; rb <= '0; v1 <= 1'b0; v2 <= 1'b0; fst <= 1'b1; pv <= '0; cut <= '0; sum <= '0; lv <= 1'b0; l_valid <= 1'b0; n_list <= '0; l_done <= 1'b0; end
    else begin
      v1 <= take; v2 <= v1; if (v2) fst <= 1'b0;
      if (take) wb <= wb + 1'b1;
      pv <= {pv[6:1], (st == BINS)}; l_valid <= 1'b0; fend <= 1'b0; wt <= (st == SETTLE || st == FLUSH) ? wt + 4'd1 : 4'd0;
      case (st)
        COLLECT: if (wb == n_beats) st <= SETTLE;
        SETTLE:  if (wt == 4'd2) st <= BINS;               // the best values are complete
        BINS:    begin rb <= rb + 1'b1; if (rb + 1'b1 == n_beats) st <= FLUSH; end
        FLUSH:   if (wt == 4'd8) st <= SCAN;
        SCAN:    if (cut == 6'd0 || (fits && cut <= {1'b0, bmax})) begin sum <= sum_n; cut <= cut + 6'd1; end else begin st <= LIST; rb <= '0; end
        LIST:    begin
                   if (emit) begin l_valid <= 1'b1; l_tile <= 12'(row0(lb)) + {6'd0, pick, 4'd0}; n_list <= n_list + 12'd1; end
                   if (next) begin
                     lv <= (rb != n_beats); lb <= rb[AB-1:0]; left <= 4'hF; if (rb != n_beats) rb <= rb + 1'b1;
                     if (rb == n_beats) begin st <= FIN; fend <= 1'b1; end
                   end else left[pick] <= 1'b0;
                 end
        FIN:     l_done <= (wb != '0);
        default: st <= FIN;
      endcase
    end
  end
endmodule
