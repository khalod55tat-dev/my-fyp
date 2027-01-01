// Deals 128-column groups to the four slices.
//   dyn = 0  R2's fixed map: group g goes to port g mod 4 (same per-port byte counts as R2)
//   dyn = 1  a slice takes the next waiting group as soon as its planner is free, which evens out the ports
// A slice's last group of a tile is marked, because it is summed into y on the way out instead of being stored.
module bs_deal(
  input  logic        clk, rstn, go, dyn, two, weighted, input logic [6:0] word_cost,
  input  logic        put, input logic [4:0] pg, input logic any,      // depths being written: group, any plane needed
  input  logic [5:0]  groups, input logic all_in,                      // groups complete; all_in: pulse at the end
  input  logic [3:0]  ask, output logic [3:0] gnt,
  output logic [4:0]  g, output logic g_tile, g_last, g_empty
);
  logic [23:0] again;                                                 // the same groups for the second tile
  logic [23:0] left, live, cand, own;
  logic [1:0] s; logic phase, have_all, on, tile; logic [3:0] closed;
  logic [23:0] ready;
  always_comb begin
    for (int i = 0; i < 24; i++) begin ready[i] = groups > 6'(i); own[i] = dyn || 2'(i) == s; end
  end
  // Keep stream order for equal costs. Scores are only hints. A group
  // cannot issue until its last selector word has actually been written.
  logic [23:0] big,medium_size,small_size;
  logic [9:0] cost;
  logic [4:0] prev;
  logic [6:0] cost_q;
  logic [4:0] group_q;
  logic put_q;
  wire [9:0] updated = ((group_q == prev) ? cost : 10'd0) + 10'(cost_q);
  always_ff @(posedge clk) begin
    if (!rstn || go) begin
      big <= 0; medium_size <= 0; small_size <= 0;
      put_q <= 0; prev <= 31; cost <= 0;
    end else begin
      put_q <= put; group_q <= pg; cost_q <= word_cost;
      if (put_q) begin
        prev <= group_q; cost <= updated;
        big[group_q] <= updated >= 32;
        medium_size[group_q] <= updated >= 16;
        small_size[group_q] <= updated >= 8;
      end
    end
  end
  wire [23:0] available=left & ready;
  wire [23:0] ranked=|(available & big) ? available & big :
                     |(available & medium_size) ? available & medium_size :
                     |(available & small_size) ? available & small_size : available;
  logic c_all; logic [4:0] low;
  logic [23:0] pickable;                                              // registered candidates of slice s
  wire [23:0] rest = cand & (cand - 1'b1);
  always_comb begin low = '0; for (int i = 23; i >= 0; i--) if (pickable[i]) low = 5'(i); end
  assign left = live & own;
  always_ff @(posedge clk) begin
    gnt <= '0; phase <= !phase;
    if (!phase) begin cand <= left; pickable <= (weighted && dyn) ? ranked : available; c_all <= have_all; end
    g <= low; g_tile <= tile; g_last <= c_all && rest == 0; g_empty <= cand == 0;
    if (!rstn) begin on <= 0; have_all <= 0; live <= '0; closed <= '0; tile <= 0; s <= 0; phase <= 0; end
    else begin
      if (go) begin
        // Invalidate the sampled mask and completion bit across job boundaries.
        // A grant phase immediately after go must never see the old empty tile.
        on <= 1; have_all <= 0; live <= '0; closed <= '0; tile <= 0;
        c_all <= 0; cand <= '0; pickable <= '0;
      end
      else begin
        if (put && any) live[pg] <= 1'b1;
        if (all_in) have_all <= 1;
        if (phase) begin
          s <= s + 1'b1;
          if (on && ask[s] && !closed[s] && (pickable != 0 || (c_all && cand == 0))) begin
            gnt[s] <= 1;
            if (pickable != 0) live[low] <= 1'b0;
            if (c_all && rest == 0) closed[s] <= 1;
          end
          if (&closed) begin
            closed <= '0;
            if (two && !tile) begin tile <= 1; live <= again; end else on <= 0;
          end
        end
      end
    end
  end
  always_ff @(posedge clk) if (!rstn || go) again <= '0; else if (put && any) again[pg] <= 1'b1;
endmodule
