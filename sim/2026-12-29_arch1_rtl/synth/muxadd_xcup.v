// bsf_muxadd as FPGA cells: per bit one LUT5 (w1, w3, digit, old) drives S of the carry chain, old drives DI. Used only for the size estimate,
// because Yosys 0.33 sorts the adder operands and then spends a second LUT per bit. Checked against the behavioural module (muxadd_check.sh).
module bsf_muxadd #(parameter W = 24) (input [W-1:0] old, w1, w3, input [1:0] c, output [W-1:0] s);
  wire [W-1:0] S; wire [W/4*4+3:0] C; genvar i;
  generate for (i = 0; i < W; i = i + 1) begin : b
    LUT5 #(.INIT(32'h53CAAC35)) l (.I0(w3[i]), .I1(w1[i]), .I2(c[0]), .I3(c[1]), .I4(old[i]), .O(S[i]));
  end
  for (i = 0; i < W/4; i = i + 1) begin : q
    if (i == 0) CARRY4 u (.CYINIT(!c[1]), .CI(1'b0), .DI(old[3:0]), .S(S[3:0]), .O(s[3:0]), .CO(C[3:0]));
    else        CARRY4 u (.CYINIT(1'b0), .CI(C[4*i-1]), .DI(old[4*i +: 4]), .S(S[4*i +: 4]), .O(s[4*i +: 4]), .CO(C[4*i +: 4]));
  end endgenerate
endmodule
