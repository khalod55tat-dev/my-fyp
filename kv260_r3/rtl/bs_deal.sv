// Deals 128-column groups to the four slices.
//   dyn = 0  R2's fixed map: group g goes to port g mod 4 (same per-port byte counts as R2)
//   dyn = 1  a slice takes the next waiting group as soon as its planner is free, which evens out the ports
// A slice's last group of a tile is marked, because it is summed into y on the way out instead of being stored.
module bs_deal(
  input  logic        clk, rstn, go, dyn, two,
  input  logic        put, input logic [4:0] pg, input logic any,      // depths being written: group, any plane needed
  input  logic [5:0]  groups, input logic all_in,                      // groups complete; all_in: pulse at the end
  input  logic [3:0]  ask, output logic [3:0] gnt,
  output logic [4:0]  g, output logic g_tile, g_last, g_empty
);
  logic [23:0] left, live, cand, own;
  logic [1:0] s; logic phase, have_all, on, tile; logic [3:0] closed;
  logic [23:0] ready;
  always_comb begin
    for (int i = 0; i < 24; i++) begin ready[i] = groups > 6'(i); own[i] = dyn || 2'(i) == s; end
  end
  logic c_all; logic [4:0] low;
  logic [23:0] pickable;                                              // registered candidates of slice s
  wire [23:0] rest = cand & (cand - 1'b1);
  always_comb begin low = '0; for (int i = 23; i >= 0; i--) if (pickable[i]) low = 5'(i); end
  assign left = live & own;
  always_ff @(posedge clk) begin
    gnt <= '0; phase <= !phase;
    if (!phase) begin cand <= left; pickable <= left & ready; c_all <= have_all; end
    g <= low; g_tile <= tile; g_last <= c_all && rest == 0; g_empty <= cand == 0;
    if (!rstn) begin on <= 0; have_all <= 0; live <= '0; closed <= '0; tile <= 0; s <= 0; phase <= 0; end
    else begin
      if (go) begin on <= 1; have_all <= 0; live <= '0; closed <= '0; tile <= 0; end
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
  logic [23:0] again;                                                 // the same groups for the second tile
  always_ff @(posedge clk) if (!rstn || go) again <= '0; else if (put && any) again[pg] <= 1'b1;
endmodule
