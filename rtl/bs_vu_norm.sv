// ---------------------------------------------------------------------------------------------------------------------
// bs_vu_norm: first vector-unit (VU) block, RMSNorm on E = 16 fp32 lanes (A3 §3.1, §7.5). Run 37, 2026-12-24 PM.
//
// One job normalises n_vec vectors (1..8) of d = 16·nbeat elements (nbeat 1..64) with one gain vector g:
//   ss = vsum(h·h);  a = ss·inv_d + eps;  r = rsqrt(a);  y = (h·r)·g          (golden: model/golden/vu_a3.py rmsnorm)
// vsum is the A3 §7.5 lane order: lane l adds elements l, l+16, l+32, ... left to right, then the halving tree 8, 4, 2, 1.
// rsqrt is the §7.5 SFU: r0 = ROM[odd·128 + frac[22:16]]·2^-((e-odd)/2), r = r0·(1.5 - (0.5·a)·(r0·r0)).
// Every operation is a bs_fp_mul (3 cycles) or bs_fp_add (7 cycles) from bs_refine.sv (RNE, FTZ, no FMA).
//
// Phases (one job at a time):
//   SQ    lane l: acc[s][l] += h·h for beat k of vector s. Issue slots repeat every 8 cycles (s = slot), because a lane's
//         next add of the same vector needs the previous sum (fmul 3 + fadd 7 cycles after the read). With n_vec = 8 the
//         lanes take one beat per cycle; a single vector takes one beat per 8 cycles (the spec's strict lane order).
//   TREE  four levels (h = 8, 4, 2, 1): lane i < h adds acc[s][i] + acc[s][i+h], one vector per cycle.
//   SCAL  a scalar pipeline (2 fmul + 1 fadd + ROM), seven steps, all vectors of the job per step.
//   OUT   y = (h·r_s)·g, one beat per cycle; g is read 3 cycles after h, so it meets the first product.
// Accumulators: 16 LUT RAMs of 8 x 32 b (one per lane, all read at the same address), written without reset.
// Vector memory: two read ports and one write port of 512-b beats, read latency 1, always ready (VU scratchpad).
// FAULT (verification only, 0 in a real build): 1 tree levels in the order 1, 2, 4, 8 | 2 no Newton step (r = r0) |
//   3 eps not added | 4 the first beat of a vector is added to the stale accumulator | 5 ROM index without the odd bit
// ---------------------------------------------------------------------------------------------------------------------
`timescale 1ns/1ps
module bs_vu_norm #(
  parameter int AW    = 12,
  parameter int FAULT = 0
) (
  input  logic          clk,
  input  logic          rst_n,
  input  logic          start,                 // one-cycle pulse while !busy; the job fields are taken in that cycle
  input  logic [3:0]    n_vec,                 // 1..8
  input  logic [6:0]    nbeat,                 // 1..64
  input  logic [AW-1:0] h_base, h_stride,      // beat addresses: vector s at h_base + s·h_stride
  input  logic [AW-1:0] g_base,
  input  logic [AW-1:0] y_base, y_stride,
  input  logic [31:0]   inv_d,                 // fp32 1/d (exact for d = 128 or 1 024)
  input  logic [31:0]   eps,                   // fp32 epsilon (Qwen3: 1e-6)
  output logic          busy,
  output logic          done,                  // one-cycle pulse after the last y beat is written
  output logic          ra_en,  output logic [AW-1:0] ra_addr, input logic [511:0] ra_data,
  output logic          rb_en,  output logic [AW-1:0] rb_addr, input logic [511:0] rb_data,
  output logic          w_en,   output logic [AW-1:0] w_addr,  output logic [511:0] w_data
);
  localparam logic [31:0] HALF = 32'h3F000000, THREE_HALVES = 32'h3FC00000;
  typedef enum logic [2:0] {IDLE, SQ, SQW, TREE, SCAL, OUT, OUTW} st_t;
  st_t st;

  // ------------------------------------------------------------------ job fields
  logic [3:0] nv; logic [6:0] nb; logic [AW-1:0] hb, hs, gb, yb, ys; logic [31:0] invd, ep;
  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin nv <= 4'd1; nb <= 7'd1; hb <= '0; hs <= '0; gb <= '0; yb <= '0; ys <= '0; invd <= '0; ep <= '0; end
    else if (start && st == IDLE) begin
      nv <= n_vec; nb <= nbeat; hb <= h_base; hs <= h_stride; gb <= g_base; yb <= y_base; ys <= y_stride; invd <= inv_d; ep <= eps;
    end

  // ------------------------------------------------------------------ lanes: fmul A, fmul B, fadd per lane
  logic [31:0] ma_a [16], ma_b [16], ma_y [16], mb_b [16], mb_y [16], ad_a [16], ad_b [16], ad_y [16];
  logic [31:0] acc_rd [16];                                // acc[rd_s][l], combinational read
  for (genvar l = 0; l < 16; l++) begin : g_lane
    bs_fp_mul u_ma (.clk, .a(ma_a[l]), .b(ma_b[l]), .y(ma_y[l]));
    bs_fp_mul u_mb (.clk, .a(ma_y[l]), .b(mb_b[l]), .y(mb_y[l]));
    bs_fp_add u_ad (.clk, .a(ad_a[l]), .b(ad_b[l]), .y(ad_y[l]));
  end

  // ------------------------------------------------------------------ issue counters
  logic [6:0] k;  logic [2:0] s;  logic [AW-1:0] rowp, p;  // SQ: beat k, slot s, rowp = hb + k, p = rowp + s·hs
  logic [1:0] lv; logic [3:0] tc;                          // TREE: level, issue / wait counter
  logic [2:0] stp; logic [4:0] sc;                         // SCAL: step, counter
  logic [3:0] ov; logic [AW-1:0] hp, yp, gp;               // OUT: vector, pointers
  logic [3:0] wcnt;                                        // drain counters (SQW, OUTW)
  wire  [AW-1:0] ov1 = {{(AW-4){1'b0}}, ov + 4'd1};         // next vector of OUT

  // tags: index i is valid in cycle t+1+i for an issue in cycle t
  // SQ: data t+1 (fmul A input), fadd input t+4 (index 3), write back t+11 (index 10)
  logic       sq_v [11]; logic [2:0] sq_s [11]; logic sq_f [11];
  // TREE tags: fadd input at u, write back u+7
  logic       tr_v [8];  logic [2:0] tr_s [8];  logic [15:0] tr_m [8];   // tr_m: lanes that write (i < h)
  // OUT: fmul A input t+1 (index 0), g read t+3 (index 2), fmul B input t+4, write t+7 (index 6)
  logic       o_v [8];   logic [2:0] o_s [8];   logic [AW-1:0] o_ga [8], o_ya [8];

  wire        sq_issue  = (st == SQ) && ({1'b0, s} < nv);
  wire  [3:0] tree_h    = (FAULT == 1) ? (4'd1 << lv) : (4'd8 >> lv);
  wire [15:0] tree_m    = (16'd1 << tree_h) - 16'd1;
  wire        tr_issue  = (st == TREE) && (tc < nv);
  wire        out_issue = (st == OUT);

  // accumulator read address: SQ uses the slot at the fadd input, TREE the issued vector, SCAL the step counter
  logic [2:0] rd_s;
  always_comb begin
    if (st == TREE)      rd_s = tc[2:0];
    else if (st == SCAL) rd_s = sc[2:0];
    else                 rd_s = sq_s[3];
  end

  // one 8 x 32 LUT RAM per lane, one write port (SQ and TREE write-backs never overlap), one read port
  wire  [2:0] acc_wa = sq_v[10] ? sq_s[10] : tr_s[7];
  for (genvar l = 0; l < 16; l++) begin : g_acc
    logic [31:0] am [8];
    wire we = sq_v[10] || (tr_v[7] && tr_m[7][l]);
    always_ff @(posedge clk) if (we) am[acc_wa] <= ad_y[l];    // no reset
    assign acc_rd[l] = am[rd_s];
  end

  // ------------------------------------------------------------------ scalar unit (rsqrt etc.)
  logic [31:0] sm1_a, sm1_b, sm1_y, sm2_a, sm2_b, sm2_y, sa_a, sa_b, sa_y;
  bs_fp_mul u_sm1 (.clk, .a(sm1_a), .b(sm1_b), .y(sm1_y));
  bs_fp_mul u_sm2 (.clk, .a(sm2_a), .b(sm2_b), .y(sm2_y));
  bs_fp_add u_sa  (.clk, .a(sa_a),  .b(sa_b),  .y(sa_y));
  logic [31:0] rT [8], rA [8], rR0 [8], rU [8], rW [8], rV [8], rZ [8], rR [8];
  // step: 0 t = ss·inv_d | 1 a = t + eps | 2 r0 = ROM | 3 u = r0·r0, w = a·0.5 | 4 v = w·u | 5 z = 1.5 - v | 6 r = r0·z
  function automatic logic [4:0] step_lat(input logic [2:0] x);
    case (x) 3'd1, 3'd5: step_lat = 5'd7; 3'd2: step_lat = 5'd1; default: step_lat = 5'd3; endcase
  endfunction
  wire        sc_issue = (st == SCAL) && (sc < {1'b0, nv});
  wire  [4:0] sc_end   = {1'b0, nv} + step_lat(stp);        // results of the step are all written when sc reaches this
  logic [2:0] q_s [8]; logic q_v [8];                        // result tags (slot), depth = latency of the step
  wire  [2:0] ci = sc[2:0];

  function automatic logic [31:0] rsq_rom(input logic [7:0] i);
    case (i)
      // ROM BEGIN (generated by sim/2026-12-24_run37_vu_rmsnorm/gen_rom.py from vu_a3.ROM_RSQRT)
      8'd0: rsq_rom = 32'h3f7f8060;
      8'd1: rsq_rom = 32'h3f7e8358;
      8'd2: rsq_rom = 32'h3f7d893a;
      8'd3: rsq_rom = 32'h3f7c91f7;
      8'd4: rsq_rom = 32'h3f7b9d83;
      8'd5: rsq_rom = 32'h3f7aabcf;
      8'd6: rsq_rom = 32'h3f79bccf;
      8'd7: rsq_rom = 32'h3f78d075;
      8'd8: rsq_rom = 32'h3f77e6b5;
      8'd9: rsq_rom = 32'h3f76ff83;
      8'd10: rsq_rom = 32'h3f761ad3;
      8'd11: rsq_rom = 32'h3f75389a;
      8'd12: rsq_rom = 32'h3f7458cd;
      8'd13: rsq_rom = 32'h3f737b60;
      8'd14: rsq_rom = 32'h3f72a048;
      8'd15: rsq_rom = 32'h3f71c77c;
      8'd16: rsq_rom = 32'h3f70f0f1;
      8'd17: rsq_rom = 32'h3f701c9d;
      8'd18: rsq_rom = 32'h3f6f4a77;
      8'd19: rsq_rom = 32'h3f6e7a74;
      8'd20: rsq_rom = 32'h3f6dac8d;
      8'd21: rsq_rom = 32'h3f6ce0b7;
      8'd22: rsq_rom = 32'h3f6c16ea;
      8'd23: rsq_rom = 32'h3f6b4f1e;
      8'd24: rsq_rom = 32'h3f6a8949;
      8'd25: rsq_rom = 32'h3f69c565;
      8'd26: rsq_rom = 32'h3f690368;
      8'd27: rsq_rom = 32'h3f68434a;
      8'd28: rsq_rom = 32'h3f678505;
      8'd29: rsq_rom = 32'h3f66c891;
      8'd30: rsq_rom = 32'h3f660de5;
      8'd31: rsq_rom = 32'h3f6554fc;
      8'd32: rsq_rom = 32'h3f649dce;
      8'd33: rsq_rom = 32'h3f63e854;
      8'd34: rsq_rom = 32'h3f633488;
      8'd35: rsq_rom = 32'h3f628263;
      8'd36: rsq_rom = 32'h3f61d1de;
      8'd37: rsq_rom = 32'h3f6122f3;
      8'd38: rsq_rom = 32'h3f60759c;
      8'd39: rsq_rom = 32'h3f5fc9d4;
      8'd40: rsq_rom = 32'h3f5f1f93;
      8'd41: rsq_rom = 32'h3f5e76d5;
      8'd42: rsq_rom = 32'h3f5dcf93;
      8'd43: rsq_rom = 32'h3f5d29c8;
      8'd44: rsq_rom = 32'h3f5c856f;
      8'd45: rsq_rom = 32'h3f5be282;
      8'd46: rsq_rom = 32'h3f5b40fd;
      8'd47: rsq_rom = 32'h3f5aa0d9;
      8'd48: rsq_rom = 32'h3f5a0212;
      8'd49: rsq_rom = 32'h3f5964a3;
      8'd50: rsq_rom = 32'h3f58c887;
      8'd51: rsq_rom = 32'h3f582dba;
      8'd52: rsq_rom = 32'h3f579436;
      8'd53: rsq_rom = 32'h3f56fbf8;
      8'd54: rsq_rom = 32'h3f5664fa;
      8'd55: rsq_rom = 32'h3f55cf39;
      8'd56: rsq_rom = 32'h3f553ab0;
      8'd57: rsq_rom = 32'h3f54a75a;
      8'd58: rsq_rom = 32'h3f541535;
      8'd59: rsq_rom = 32'h3f53843b;
      8'd60: rsq_rom = 32'h3f52f469;
      8'd61: rsq_rom = 32'h3f5265bb;
      8'd62: rsq_rom = 32'h3f51d82d;
      8'd63: rsq_rom = 32'h3f514bbb;
      8'd64: rsq_rom = 32'h3f50c062;
      8'd65: rsq_rom = 32'h3f50361d;
      8'd66: rsq_rom = 32'h3f4facea;
      8'd67: rsq_rom = 32'h3f4f24c5;
      8'd68: rsq_rom = 32'h3f4e9daa;
      8'd69: rsq_rom = 32'h3f4e1796;
      8'd70: rsq_rom = 32'h3f4d9285;
      8'd71: rsq_rom = 32'h3f4d0e76;
      8'd72: rsq_rom = 32'h3f4c8b63;
      8'd73: rsq_rom = 32'h3f4c094b;
      8'd74: rsq_rom = 32'h3f4b8829;
      8'd75: rsq_rom = 32'h3f4b07fc;
      8'd76: rsq_rom = 32'h3f4a88bf;
      8'd77: rsq_rom = 32'h3f4a0a71;
      8'd78: rsq_rom = 32'h3f498d0d;
      8'd79: rsq_rom = 32'h3f491092;
      8'd80: rsq_rom = 32'h3f4894fd;
      8'd81: rsq_rom = 32'h3f481a4a;
      8'd82: rsq_rom = 32'h3f47a078;
      8'd83: rsq_rom = 32'h3f472783;
      8'd84: rsq_rom = 32'h3f46af68;
      8'd85: rsq_rom = 32'h3f463826;
      8'd86: rsq_rom = 32'h3f45c1ba;
      8'd87: rsq_rom = 32'h3f454c21;
      8'd88: rsq_rom = 32'h3f44d759;
      8'd89: rsq_rom = 32'h3f44635f;
      8'd90: rsq_rom = 32'h3f43f031;
      8'd91: rsq_rom = 32'h3f437dcd;
      8'd92: rsq_rom = 32'h3f430c31;
      8'd93: rsq_rom = 32'h3f429b59;
      8'd94: rsq_rom = 32'h3f422b45;
      8'd95: rsq_rom = 32'h3f41bbf1;
      8'd96: rsq_rom = 32'h3f414d5c;
      8'd97: rsq_rom = 32'h3f40df84;
      8'd98: rsq_rom = 32'h3f407266;
      8'd99: rsq_rom = 32'h3f400600;
      8'd100: rsq_rom = 32'h3f3f9a51;
      8'd101: rsq_rom = 32'h3f3f2f56;
      8'd102: rsq_rom = 32'h3f3ec50e;
      8'd103: rsq_rom = 32'h3f3e5b76;
      8'd104: rsq_rom = 32'h3f3df28c;
      8'd105: rsq_rom = 32'h3f3d8a4f;
      8'd106: rsq_rom = 32'h3f3d22be;
      8'd107: rsq_rom = 32'h3f3cbbd5;
      8'd108: rsq_rom = 32'h3f3c5593;
      8'd109: rsq_rom = 32'h3f3beff7;
      8'd110: rsq_rom = 32'h3f3b8aff;
      8'd111: rsq_rom = 32'h3f3b26a9;
      8'd112: rsq_rom = 32'h3f3ac2f3;
      8'd113: rsq_rom = 32'h3f3a5fdc;
      8'd114: rsq_rom = 32'h3f39fd62;
      8'd115: rsq_rom = 32'h3f399b84;
      8'd116: rsq_rom = 32'h3f393a3f;
      8'd117: rsq_rom = 32'h3f38d993;
      8'd118: rsq_rom = 32'h3f38797d;
      8'd119: rsq_rom = 32'h3f3819fd;
      8'd120: rsq_rom = 32'h3f37bb10;
      8'd121: rsq_rom = 32'h3f375cb5;
      8'd122: rsq_rom = 32'h3f36feec;
      8'd123: rsq_rom = 32'h3f36a1b1;
      8'd124: rsq_rom = 32'h3f364505;
      8'd125: rsq_rom = 32'h3f35e8e5;
      8'd126: rsq_rom = 32'h3f358d50;
      8'd127: rsq_rom = 32'h3f353245;
      8'd128: rsq_rom = 32'h3f34aab4;
      8'd129: rsq_rom = 32'h3f33f7c9;
      8'd130: rsq_rom = 32'h3f3346ed;
      8'd131: rsq_rom = 32'h3f329816;
      8'd132: rsq_rom = 32'h3f31eb3b;
      8'd133: rsq_rom = 32'h3f314052;
      8'd134: rsq_rom = 32'h3f309752;
      8'd135: rsq_rom = 32'h3f2ff032;
      8'd136: rsq_rom = 32'h3f2f4ae9;
      8'd137: rsq_rom = 32'h3f2ea76e;
      8'd138: rsq_rom = 32'h3f2e05ba;
      8'd139: rsq_rom = 32'h3f2d65c3;
      8'd140: rsq_rom = 32'h3f2cc782;
      8'd141: rsq_rom = 32'h3f2c2af0;
      8'd142: rsq_rom = 32'h3f2b9004;
      8'd143: rsq_rom = 32'h3f2af6b7;
      8'd144: rsq_rom = 32'h3f2a5f03;
      8'd145: rsq_rom = 32'h3f29c8e0;
      8'd146: rsq_rom = 32'h3f293446;
      8'd147: rsq_rom = 32'h3f28a131;
      8'd148: rsq_rom = 32'h3f280f98;
      8'd149: rsq_rom = 32'h3f277f76;
      8'd150: rsq_rom = 32'h3f26f0c4;
      8'd151: rsq_rom = 32'h3f26637d;
      8'd152: rsq_rom = 32'h3f25d79a;
      8'd153: rsq_rom = 32'h3f254d15;
      8'd154: rsq_rom = 32'h3f24c3ea;
      8'd155: rsq_rom = 32'h3f243c11;
      8'd156: rsq_rom = 32'h3f23b587;
      8'd157: rsq_rom = 32'h3f233045;
      8'd158: rsq_rom = 32'h3f22ac46;
      8'd159: rsq_rom = 32'h3f222985;
      8'd160: rsq_rom = 32'h3f21a7fe;
      8'd161: rsq_rom = 32'h3f2127ac;
      8'd162: rsq_rom = 32'h3f20a889;
      8'd163: rsq_rom = 32'h3f202a91;
      8'd164: rsq_rom = 32'h3f1fadc0;
      8'd165: rsq_rom = 32'h3f1f3210;
      8'd166: rsq_rom = 32'h3f1eb77f;
      8'd167: rsq_rom = 32'h3f1e3e06;
      8'd168: rsq_rom = 32'h3f1dc5a3;
      8'd169: rsq_rom = 32'h3f1d4e52;
      8'd170: rsq_rom = 32'h3f1cd80d;
      8'd171: rsq_rom = 32'h3f1c62d1;
      8'd172: rsq_rom = 32'h3f1bee9b;
      8'd173: rsq_rom = 32'h3f1b7b67;
      8'd174: rsq_rom = 32'h3f1b0930;
      8'd175: rsq_rom = 32'h3f1a97f3;
      8'd176: rsq_rom = 32'h3f1a27ae;
      8'd177: rsq_rom = 32'h3f19b85b;
      8'd178: rsq_rom = 32'h3f1949f8;
      8'd179: rsq_rom = 32'h3f18dc82;
      8'd180: rsq_rom = 32'h3f186ff5;
      8'd181: rsq_rom = 32'h3f18044e;
      8'd182: rsq_rom = 32'h3f17998a;
      8'd183: rsq_rom = 32'h3f172fa5;
      8'd184: rsq_rom = 32'h3f16c69e;
      8'd185: rsq_rom = 32'h3f165e70;
      8'd186: rsq_rom = 32'h3f15f718;
      8'd187: rsq_rom = 32'h3f159095;
      8'd188: rsq_rom = 32'h3f152ae3;
      8'd189: rsq_rom = 32'h3f14c5ff;
      8'd190: rsq_rom = 32'h3f1461e7;
      8'd191: rsq_rom = 32'h3f13fe97;
      8'd192: rsq_rom = 32'h3f139c0e;
      8'd193: rsq_rom = 32'h3f133a49;
      8'd194: rsq_rom = 32'h3f12d945;
      8'd195: rsq_rom = 32'h3f127900;
      8'd196: rsq_rom = 32'h3f121978;
      8'd197: rsq_rom = 32'h3f11baa9;
      8'd198: rsq_rom = 32'h3f115c92;
      8'd199: rsq_rom = 32'h3f10ff30;
      8'd200: rsq_rom = 32'h3f10a281;
      8'd201: rsq_rom = 32'h3f104684;
      8'd202: rsq_rom = 32'h3f0feb35;
      8'd203: rsq_rom = 32'h3f0f9092;
      8'd204: rsq_rom = 32'h3f0f369a;
      8'd205: rsq_rom = 32'h3f0edd4a;
      8'd206: rsq_rom = 32'h3f0e84a0;
      8'd207: rsq_rom = 32'h3f0e2c9b;
      8'd208: rsq_rom = 32'h3f0dd538;
      8'd209: rsq_rom = 32'h3f0d7e75;
      8'd210: rsq_rom = 32'h3f0d2851;
      8'd211: rsq_rom = 32'h3f0cd2c9;
      8'd212: rsq_rom = 32'h3f0c7ddc;
      8'd213: rsq_rom = 32'h3f0c2988;
      8'd214: rsq_rom = 32'h3f0bd5cb;
      8'd215: rsq_rom = 32'h3f0b82a4;
      8'd216: rsq_rom = 32'h3f0b3010;
      8'd217: rsq_rom = 32'h3f0ade0e;
      8'd218: rsq_rom = 32'h3f0a8c9d;
      8'd219: rsq_rom = 32'h3f0a3bba;
      8'd220: rsq_rom = 32'h3f09eb64;
      8'd221: rsq_rom = 32'h3f099b9a;
      8'd222: rsq_rom = 32'h3f094c59;
      8'd223: rsq_rom = 32'h3f08fda1;
      8'd224: rsq_rom = 32'h3f08af6f;
      8'd225: rsq_rom = 32'h3f0861c3;
      8'd226: rsq_rom = 32'h3f08149b;
      8'd227: rsq_rom = 32'h3f07c7f5;
      8'd228: rsq_rom = 32'h3f077bd0;
      8'd229: rsq_rom = 32'h3f07302a;
      8'd230: rsq_rom = 32'h3f06e503;
      8'd231: rsq_rom = 32'h3f069a58;
      8'd232: rsq_rom = 32'h3f065029;
      8'd233: rsq_rom = 32'h3f060674;
      8'd234: rsq_rom = 32'h3f05bd38;
      8'd235: rsq_rom = 32'h3f057474;
      8'd236: rsq_rom = 32'h3f052c25;
      8'd237: rsq_rom = 32'h3f04e44c;
      8'd238: rsq_rom = 32'h3f049ce7;
      8'd239: rsq_rom = 32'h3f0455f4;
      8'd240: rsq_rom = 32'h3f040f72;
      8'd241: rsq_rom = 32'h3f03c961;
      8'd242: rsq_rom = 32'h3f0383bf;
      8'd243: rsq_rom = 32'h3f033e8b;
      8'd244: rsq_rom = 32'h3f02f9c3;
      8'd245: rsq_rom = 32'h3f02b568;
      8'd246: rsq_rom = 32'h3f027176;
      8'd247: rsq_rom = 32'h3f022def;
      8'd248: rsq_rom = 32'h3f01ead0;
      8'd249: rsq_rom = 32'h3f01a818;
      8'd250: rsq_rom = 32'h3f0165c6;
      8'd251: rsq_rom = 32'h3f0123da;
      8'd252: rsq_rom = 32'h3f00e253;
      8'd253: rsq_rom = 32'h3f00a12e;
      8'd254: rsq_rom = 32'h3f00606d;
      8'd255: rsq_rom = 32'h3f00200c;
      // ROM END
      default: rsq_rom = 32'h0;
    endcase
  endfunction
  // r0 = ROM[odd·128 + frac[22:16]] · 2^-((e - odd)/2), e = unbiased exponent of a (a > 0, normal)
  function automatic logic [31:0] rsq_r0(input logic [31:0] a);
    logic signed [9:0] e, kk, eo; logic odd; logic [31:0] w;
    e   = $signed({2'b0, a[30:23]}) - 10'sd127;
    odd = e[0];
    w   = rsq_rom({(FAULT == 5) ? 1'b0 : odd, a[22:16]});
    kk  = (e - $signed({9'd0, odd})) >>> 1;
    eo  = $signed({2'b0, w[30:23]}) - kk;
    if (eo <= 10'sd0)        rsq_r0 = 32'd0;
    else if (eo >= 10'sd255) rsq_r0 = {1'b0, 8'hFF, 23'd0};
    else                     rsq_r0 = {1'b0, eo[7:0], w[22:0]};
  endfunction

  always_comb begin
    sm1_a = '0; sm1_b = '0; sm2_a = '0; sm2_b = '0; sa_a = '0; sa_b = '0;
    case (stp)
      3'd0: begin sm1_a = acc_rd[0]; sm1_b = invd; end
      3'd1: begin sa_a = rT[ci]; sa_b = (FAULT == 3) ? 32'd0 : ep; end
      3'd3: begin sm1_a = rR0[ci]; sm1_b = rR0[ci]; sm2_a = rA[ci]; sm2_b = HALF; end
      3'd4: begin sm1_a = rW[ci]; sm1_b = rU[ci]; end
      3'd5: begin sa_a = THREE_HALVES; sa_b = {~rV[ci][31], rV[ci][30:0]}; end
      3'd6: begin sm1_a = rR0[ci]; sm1_b = rZ[ci]; end
      default: ;
    endcase
  end

  // ------------------------------------------------------------------ lane operand muxes
  always_comb begin
    for (int l = 0; l < 16; l++) begin
      ma_a[l] = ra_data[32*l +: 32];
      ma_b[l] = o_v[0] ? rR[o_s[0]] : ra_data[32*l +: 32];             // OUT: h·r_s, SQ: h·h
      mb_b[l] = rb_data[32*l +: 32];                                      // OUT: (h·r)·g
      if (tr_issue) begin
        ad_a[l] = acc_rd[l];
        case (tree_h)                                                     // only 4 values: a 4:1 mux
          4'd8: ad_b[l] = acc_rd[(l + 8) % 16];  4'd4: ad_b[l] = acc_rd[(l + 4) % 16];
          4'd2: ad_b[l] = acc_rd[(l + 2) % 16];  default: ad_b[l] = acc_rd[(l + 1) % 16];
        endcase
      end else begin
        ad_a[l] = (sq_f[3] && FAULT != 4) ? 32'd0 : acc_rd[l];         // first beat: 0 + h·h = h·h
        ad_b[l] = ma_y[l];
      end
    end
  end

  // ------------------------------------------------------------------ memory ports
  always_comb begin
    ra_en = sq_issue || out_issue;
    ra_addr = (st == OUT) ? hp : p;
    rb_en = o_v[2]; rb_addr = o_ga[2];
    w_en = o_v[6]; w_addr = o_ya[6];
    for (int l = 0; l < 16; l++) w_data[32*l +: 32] = mb_y[l];
  end

  // ------------------------------------------------------------------ control
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      st <= IDLE; busy <= 1'b0; done <= 1'b0;
      k <= '0; s <= '0; rowp <= '0; p <= '0; lv <= '0; tc <= '0; stp <= '0; sc <= '0; ov <= '0; hp <= '0; yp <= '0; gp <= '0; wcnt <= '0;
      for (int i = 0; i < 11; i++) begin sq_v[i] <= 1'b0; sq_s[i] <= '0; sq_f[i] <= 1'b0; end
      for (int i = 0; i < 8; i++) begin tr_v[i] <= 1'b0; tr_s[i] <= '0; tr_m[i] <= '0; o_v[i] <= 1'b0; o_s[i] <= '0; o_ga[i] <= '0; o_ya[i] <= '0;
                                        q_v[i] <= 1'b0; q_s[i] <= '0; end
    end else begin
      done <= 1'b0;
      // tag pipelines
      sq_v[0] <= sq_issue; sq_s[0] <= s; sq_f[0] <= (k == 7'd0);
      for (int i = 1; i < 11; i++) begin sq_v[i] <= sq_v[i-1]; sq_s[i] <= sq_s[i-1]; sq_f[i] <= sq_f[i-1]; end
      tr_v[1] <= tr_issue; tr_s[1] <= tc[2:0]; tr_m[1] <= tree_m;
      for (int i = 2; i < 8; i++) begin tr_v[i] <= tr_v[i-1]; tr_s[i] <= tr_s[i-1]; tr_m[i] <= tr_m[i-1]; end
      o_v[0] <= out_issue; o_s[0] <= ov[2:0]; o_ga[0] <= gp; o_ya[0] <= yp;
      for (int i = 1; i < 8; i++) begin o_v[i] <= o_v[i-1]; o_s[i] <= o_s[i-1]; o_ga[i] <= o_ga[i-1]; o_ya[i] <= o_ya[i-1]; end
      q_v[0] <= sc_issue; q_s[0] <= ci;
      for (int i = 1; i < 8; i++) begin q_v[i] <= q_v[i-1]; q_s[i] <= q_s[i-1]; end
      // scalar results (tag depth = step latency; the ROM step registers directly)
      case (stp)
        3'd0: if (q_v[2]) rT[q_s[2]] <= sm1_y;
        3'd1: if (q_v[6]) rA[q_s[6]] <= sa_y;
        3'd2: if (sc_issue) rR0[ci] <= rsq_r0(rA[ci]);
        3'd3: if (q_v[2]) begin rU[q_s[2]] <= sm1_y; rW[q_s[2]] <= sm2_y; end
        3'd4: if (q_v[2]) rV[q_s[2]] <= sm1_y;
        3'd5: if (q_v[6]) rZ[q_s[6]] <= sa_y;
        3'd6: if (q_v[2]) rR[q_s[2]] <= (FAULT == 2) ? rR0[q_s[2]] : sm1_y;
        default: ;
      endcase

      case (st)
        IDLE: if (start) begin
          st <= SQ; busy <= 1'b1; k <= '0; s <= '0; rowp <= h_base; p <= h_base;
        end
        SQ: begin
          s <= s + 3'd1; p <= p + hs;
          if (s == 3'd7) begin
            p <= rowp + 1'b1; rowp <= rowp + 1'b1; k <= k + 7'd1;
            if (k == nb - 7'd1) begin st <= SQW; wcnt <= '0; end
          end
        end
        SQW: begin wcnt <= wcnt + 4'd1; if (wcnt == 4'd12) begin st <= TREE; lv <= '0; tc <= '0; end end
        TREE: begin
          tc <= tc + 4'd1;
          if (tc == nv + 4'd7) begin
            tc <= '0; lv <= lv + 2'd1;
            if (lv == 2'd3) begin st <= SCAL; stp <= '0; sc <= '0; end
          end
        end
        SCAL: begin
          sc <= sc + 5'd1;
          if (sc == sc_end) begin
            sc <= '0; stp <= stp + 3'd1;
            if (stp == 3'd6) begin st <= OUT; ov <= '0; k <= '0; hp <= hb; yp <= yb; gp <= gb; end
          end
        end
        OUT: begin
          k <= k + 7'd1; hp <= hp + 1'b1; yp <= yp + 1'b1; gp <= gp + 1'b1;
          if (k == nb - 7'd1) begin
            k <= '0; ov <= ov + 4'd1; gp <= gb;
            hp <= hb + ov1 * hs;  yp <= yb + ov1 * ys;
            if (ov == nv - 4'd1) begin st <= OUTW; wcnt <= '0; end
          end
        end
        OUTW: begin wcnt <= wcnt + 4'd1; if (wcnt == 4'd8) begin st <= IDLE; busy <= 1'b0; done <= 1'b1; end end
        default: st <= IDLE;
      endcase
    end
  end
endmodule
