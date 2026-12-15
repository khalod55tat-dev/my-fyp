// bs_pcpi.sv -- BitSieve A3.1 PCPI decoder for the PicoRV32 (A3 §7.2), RTL block 8 (Run 24, 2026-12-15).
//
// custom-0 (opcode 0001011), funct7 = 0, R-type. Other funct7 / funct3 values are not answered, so the PicoRV32
// traps them as illegal instructions (CATCH_ILLINSN, 16-cycle PCPI timeout).
//   funct3 000  bs.cfg  rs1      : rs1 = CPU address of the 32-B descriptor in the scratchpad window; bits [15:2]
//                                  are the scratchpad word address (cmd_addr). Clears err and the counters (bs_ctrl).
//                                  Ignored (no effect, rd not written) while the engine is busy.
//   funct3 001  bs.run  rd       : starts the descriptor chain; rd = job id (1, 2, ... since reset).
//                                  If the engine is busy, nothing starts and rd = 0xFFFF_FFFF (no command queue in v1).
//   funct3 010  bs.wait rd       : holds the CPU (pcpi_wait) until the engine is idle; rd = status:
//                                  [0] done (always 1), [1] err (sticky, bs_ctrl), [2] irq seen since the last bs.run,
//                                  [31:16] JOBS[15:0] (descriptors completed since the last bs.cfg).
//   funct3 011  bs.stat rd, rs1  : rd = monitor counter rs1[3:0] (A3 §7.3), low half if rs1[4] = 0, high half if 1.
// Every command answers in 2 cycles (pcpi_ready one cycle after pcpi_valid, registered); bs.wait raises pcpi_wait
// in the cycle after pcpi_valid and answers 1 cycle after the engine is idle.
`timescale 1ns/1ps
module bs_pcpi #(
  parameter int FAULT = 0   // verification only: 1 bs.wait does not wait, 2 bs.cfg address one word off, 3 job id not counted
) (
  input  logic        clk,
  input  logic        rst_n,
  // PicoRV32 PCPI
  input  logic        pcpi_valid,
  input  logic [31:0] pcpi_insn,
  input  logic [31:0] pcpi_rs1,
  input  logic [31:0] pcpi_rs2,
  output logic        pcpi_wr,
  output logic [31:0] pcpi_rd,
  output logic        pcpi_wait,
  output logic        pcpi_ready,
  // bs_core / bs_ctrl
  output logic        cmd_cfg,
  output logic [15:0] cmd_addr,
  output logic        cmd_run,
  input  logic        busy,
  input  logic        irq,
  input  logic        err,
  output logic [3:0]  stat_sel,
  input  logic [63:0] stat_data,
  output logic [31:0] job_id
);
  localparam logic [1:0] P_IDLE = 2'd0, P_WAIT = 2'd1, P_GAP = 2'd2;
  logic [1:0] st;
  logic       hit, pend, irq_seen;
  logic [2:0] f3;
  assign f3  = pcpi_insn[14:12];
  assign hit = pcpi_valid && (pcpi_insn[6:0] == 7'b0001011) && (pcpi_insn[31:25] == 7'd0) && !f3[2];
  // bs.stat selects the requested counter, otherwise JOBS (11) for the bs.wait status
  assign stat_sel  = (hit && f3 == 3'b011) ? pcpi_rs1[3:0] : 4'd11;
  assign pcpi_wait = (st == P_WAIT);

  always_ff @(posedge clk or negedge rst_n)
    if (!rst_n) begin
      st <= P_IDLE; pcpi_ready <= 1'b0; pcpi_wr <= 1'b0; pcpi_rd <= '0; cmd_cfg <= 1'b0; cmd_run <= 1'b0;
      cmd_addr <= '0; job_id <= '0; pend <= 1'b0; irq_seen <= 1'b0;
    end else begin
      pcpi_ready <= 1'b0; pcpi_wr <= 1'b0; cmd_cfg <= 1'b0; cmd_run <= 1'b0;
      if (busy) pend <= 1'b0;               // the start has been taken
      if (irq) irq_seen <= 1'b1;
      case (st)
        P_IDLE: if (hit) begin
          case (f3[1:0])
            2'b00: begin                       // bs.cfg
              if (!busy && !pend) begin cmd_cfg <= 1'b1; cmd_addr <= {2'b00, pcpi_rs1[15:2]} + ((FAULT == 2) ? 16'd1 : 16'd0); end
              pcpi_ready <= 1'b1; st <= P_GAP;
            end
            2'b01: begin                       // bs.run
              pcpi_wr <= 1'b1; pcpi_ready <= 1'b1; st <= P_GAP;
              if (busy || pend) pcpi_rd <= 32'hFFFF_FFFF;
              else begin cmd_run <= 1'b1; pend <= 1'b1; irq_seen <= 1'b0; if (FAULT != 3) job_id <= job_id + 32'd1; pcpi_rd <= job_id + 32'd1; end
            end
            2'b10: st <= P_WAIT;               // bs.wait
            default: begin                     // bs.stat
              pcpi_wr <= 1'b1; pcpi_ready <= 1'b1; st <= P_GAP;
              pcpi_rd <= pcpi_rs1[4] ? stat_data[63:32] : stat_data[31:0];
            end
          endcase
        end
        P_WAIT: if ((!busy && !pend) || FAULT == 1) begin
          pcpi_wr <= 1'b1; pcpi_ready <= 1'b1; st <= P_GAP;
          pcpi_rd <= {stat_data[15:0], 13'd0, irq_seen || irq, err, 1'b1};
        end
        default: st <= P_IDLE;                 // P_GAP: pcpi_valid drops the cycle after pcpi_ready
      endcase
    end
endmodule
