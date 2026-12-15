// fv_agu.sv -- Run 25 (2026-12-15 PM): A-QED-style formal harness for rtl/bs_agu.sv (A3 §6.3), normal modes, PF = 0.
//
// Environment (symbolic): one or two units granted by an abstract dispatcher (free grant time, tile offsets with the
// A3 form tau*d_in*512 / tau*d_in*8), each unit = 1..2 Plan RAM entries of free content (region SC / N0 / N1 (M1 only),
// start column, 1..NCMAX columns; group_end on the unit's last entry); a Plan RAM behind a free-latency arbiter
// (grant within STALL cycles, data one cycle later); free ARREADY, tag-FIFO full and read completion (fair).
// Bases are 16-B aligned and below 2^31 (no 32-b wrap). Checked:
//   A1 every read: 1..16 beats, 16-B aligned, never crosses a 4 KB boundary;
//   A2 every entry is read exactly once and completely, in order: the reads of an entry are contiguous from
//      base(region) + tile offset + column*512 (SC: sc_base + tile SC offset + group*1024) and sum to its beats
//      (SC 64, N0/N1 ncols*32); the tag carries the entry's region and the unit's tile;
//   A3 unit_end tag on the unit's last read only;
//   A4 at most OUT reads outstanding;
//   A5 a new unit is requested only after the previous one is fully issued; each Plan RAM address read once per unit;
//   RB done (all reads issued and returned) within BOUND cycles of start, once the dispatcher is done.
`timescale 1ns/1ps
module fv_agu #(
  parameter int OUT   = 16,
  parameter int NCMAX = 2,
  parameter int STALL = 2,
  parameter int BOUND = 80,
  parameter int ABITS = 31,         // bases below 2^ABITS (31 = full; smaller = faster solver, same logic)
  parameter int FAULT = 0
) (input logic clk);
  reg [15:0] cyc = 0;
  always @(posedge clk) if (cyc != 16'hffff) cyc <= cyc + 1;
  wire rst_n = (cyc != 0);
  wire start = (cyc == 1);

  (* anyconst *) reg [1:0]  mode;
  (* anyconst *) reg [31:0] n0_base, n1_base, sc_base;
  (* anyconst *) reg [1:0]  nun;                      // units: 1..2
  (* anyconst *) reg [1:0]  ne0, ne1;                 // entries per unit: 1..2
  (* anyconst *) reg [31:0] pe0, pe1, pe2, pe3;       // Plan RAM entries 0..3 (unit 0 = 0..ne0-1, unit 1 = ne0..)
  (* anyconst *) reg [5:0]  dk;                       // d_in = 128 dk
  (* anyconst *) reg [3:0]  ta0, ta1;                 // tile of each unit
  always @(*) begin
    assume(mode != 2'd2);
    assume(n0_base[3:0] == 0 && n1_base[3:0] == 0 && sc_base[3:0] == 0);
    assume((n0_base >> ABITS) == 0 && (n1_base >> ABITS) == 0 && (sc_base >> ABITS) == 0);
    assume(nun >= 1 && nun <= 2);
    assume(ne0 >= 1 && ne0 <= 2 && ne1 >= 1 && ne1 <= 2);
    assume(dk >= 1 && dk <= 32);
    assume(ta1 >= ta0); assume(ta0 <= 3 && ta1 <= 3);
  end
  function automatic [31:0] pent(input [2:0] i);
    pent = (i == 0) ? pe0 : (i == 1) ? pe1 : (i == 2) ? pe2 : pe3;
  endfunction
  wire [2:0] ntot = (nun == 1) ? ne0 : ne0 + ne1;
  // entry well-formedness (planner output format, as proved by fv_planner): region / ncols / planes / flags
  integer i; reg [31:0] pa;
  always @(*) for (i = 0; i < 4; i = i + 1) begin
    pa = pent(i);
    assume(pa[31:30] != 2'd3);
    if (mode != 2'd1) assume(pa[31:30] != 2'd2);
    if (pa[31:30] == 2'd0) begin assume(pa[17:10] == 0); assume(pa[29:18] < {6'd0, dk}); end
    else begin
      assume(pa[17:10] >= 1 && pa[17:10] <= NCMAX);
      assume({1'b0, pa[29:18]} + {5'd0, pa[17:10]} <= {7'd0, dk, 7'd0});
    end
    assume(pa[9:8] == 2'd3 && pa[5:0] == 0);
    assume(pa[7] == ((i + 1 == ne0) || (i + 1 == ntot)));   // group_end on each unit's last entry
    assume(pa[6] == (i + 1 == ntot));
  end
  wire [31:0] d_in32 = {19'd0, dk, 7'd0};
  function automatic [31:0] tmul(input [3:0] t, input [31:0] x);   // t * x for t <= 3 (no multiplier in the model)
    tmul = (t[0] ? x : 32'd0) + (t[1] ? (x << 1) : 32'd0);
  endfunction

  // ---------------- abstract dispatcher
  (* anyseq *) wire g_go, dd_go;
  reg [1:0] ug;                       // units granted
  reg disp_done;
  wire req;
  wire [3:0]  tcur  = (ug == 0) ? ta0 : ta1;
  wire gnt = req && (ug < nun) && g_go && (cyc >= 2);
  wire [12:0] g_first = (ug == 0) ? 13'd0 : {10'd0, ne0};
  wire [15:0] g_tau = {12'd0, tcur};
  wire [31:0] g_noff  = tmul(tcur, d_in32) << 9;
  wire [31:0] g_scoff = tmul(tcur, d_in32) << 3;
  // ---------------- Plan RAM + arbiter
  (* anyseq *) wire prg_go;
  wire pr_req; wire [12:0] pr_addr;
  wire pr_gnt = pr_req && prg_go;
  reg pr_rvalid; reg [31:0] pr_data;
  // ---------------- AXI
  (* anyseq *) wire ar_go, tqf, rd_go;
  wire arvalid; wire [39:0] araddr; wire [7:0] arlen; wire tq_push; wire [37:0] tq_tag;
  reg [5:0] ho;                       // reads outstanding (harness view)
  wire r_done = (ho != 0) && rd_go;
  wire idle, done;
  bs_agu #(.SID(0), .S(4), .OUT(OUT), .AW(40), .TW(38), .PF(0), .FAULT(FAULT)) dut (
    .clk, .rst_n, .start, .mode, .n0_base, .n1_base, .sc_base, .st_start(32'd0), .st_nreads(32'd0), .disp_done,
    .req, .gnt, .g_first, .g_tau, .g_noff, .g_scoff, .pr_req, .pr_addr, .pr_gnt, .pr_rvalid, .pr_data,
    .arvalid, .arready(ar_go), .araddr, .arlen, .tq_push, .tq_tag, .tq_full(tqf), .r_done, .idle, .done);

  // fairness
  reg [3:0] lg, lp, la, lt, lr, ld;
  always @(posedge clk) begin
    lg <= (!req || ug >= nun || g_go || cyc < 2) ? 0 : lg + 1;
    lp <= (!pr_req || prg_go) ? 0 : lp + 1;
    la <= (!arvalid || ar_go) ? 0 : la + 1;
    lt <= (!tqf) ? 0 : lt + 1;
    lr <= (ho == 0 || rd_go) ? 0 : lr + 1;
    ld <= (disp_done || ug < nun || dd_go) ? 0 : ld + 1;
  end
  always @(*) begin
    if (lg >= STALL) assume(g_go);
    if (lp >= STALL) assume(prg_go);
    if (la >= STALL) assume(ar_go);
    if (lt >= STALL) assume(!tqf);
    if (lr >= STALL) assume(rd_go);
    if (ld >= STALL) assume(dd_go);
  end

  // ---------------- expected read stream
  reg [2:0]  ek;                      // current entry (global index)
  reg        eact;                    // an entry is being expected
  reg [31:0] ea;                      // expected next address
  reg [12:0] eb;                      // beats left in the entry
  reg [1:0]  dn;
  reg [3:0]  rcnt [0:3];              // Plan RAM reads per address
  reg [3:0]  utau;                    // tile of the unit in hand
  wire fire = arvalid && ar_go && !tqf;
  wire [4:0] nb = {1'b0, arlen[3:0]} + 5'd1;
  wire [31:0] cur_e = pent(ek);
  function automatic [31:0] eaddr(input [31:0] e, input [3:0] tau);
    if (e[31:30] == 2'd0) eaddr = sc_base + (tmul(tau, d_in32) << 3) + {10'd0, e[29:18], 10'd0};
    else eaddr = ((e[31:30] == 2'd1) ? n0_base : n1_base) + (tmul(tau, d_in32) << 9) + {11'd0, e[29:18], 9'd0};
  endfunction
  function automatic [12:0] ebeats(input [31:0] e);
    ebeats = (e[31:30] == 2'd0) ? 13'd64 : {e[17:10], 5'd0};
  endfunction
  wire unit_last_read = (nb == eb) && cur_e[7];
  always @(posedge clk) begin
    if (!rst_n || start) begin
      ug <= 0; disp_done <= 0; pr_rvalid <= 0; ho <= 0; ek <= 0; eact <= 0; dn <= 0;
      rcnt[0] <= 0; rcnt[1] <= 0; rcnt[2] <= 0; rcnt[3] <= 0; utau <= 0;
    end else begin
      if (gnt) begin
        ug <= ug + 1; utau <= tcur;
        ea <= eaddr(pent(g_first[2:0]), tcur); eb <= ebeats(pent(g_first[2:0])); eact <= 1;
      end
      if (ug >= nun && !disp_done && dd_go) disp_done <= 1;
      pr_rvalid <= pr_gnt;
      if (pr_gnt) begin pr_data <= pent(pr_addr[2:0]); rcnt[pr_addr[1:0]] <= rcnt[pr_addr[1:0]] + 1; end
      ho <= ho + (tq_push ? 1 : 0) - (r_done ? 1 : 0);
      if (fire) begin
        if (nb == eb) begin
          ek <= ek + 1;
          if (cur_e[7]) eact <= 0;
          else begin ea <= eaddr(pent(ek + 1), utau); eb <= ebeats(pent(ek + 1)); end
        end else begin ea <= ea + {23'd0, nb, 4'd0}; eb <= eb - {8'd0, nb}; end
      end
      if (done && dn == 0) dn <= 1;
    end
  end

  always @(posedge clk) if (rst_n && !start) begin
    assert(tq_push == fire);
    if (fire) begin
      // A1
      assert(arlen <= 8'd15);
      assert(araddr[3:0] == 0);
      assert({1'b0, araddr[11:0]} + {8'd0, nb, 4'd0} <= 13'd4096);
      assert(araddr[39:32] == 0);
      // A2
      assert(eact);
      assert(araddr[31:0] == ea);
      assert({8'd0, nb} <= eb);
      assert(tq_tag[19:18] == cur_e[31:30]);              // region
      assert(tq_tag[37:26] == {8'd0, utau});              // tile
      assert(tq_tag[24:20] == nb);                        // length
      // A3
      assert(tq_tag[25] == unit_last_read);
    end
    // A4
    assert(ho <= OUT);
    // A5
    if (gnt) assert(!eact);
    if (pr_gnt) assert(pr_addr < {10'd0, ntot});
    assert(rcnt[0] <= 1 && rcnt[1] <= 1 && rcnt[2] <= 1 && rcnt[3] <= 1);
    // done
    if (done) begin assert(ug == nun); assert(!eact); assert(ek == ntot); assert(ho == 0); end
    if (cyc >= BOUND) assert(done);
  end
endmodule
