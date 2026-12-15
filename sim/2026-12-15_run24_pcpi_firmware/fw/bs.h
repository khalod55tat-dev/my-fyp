// Run 24: BitSieve PCPI instructions (A3 §7.2) as inline assembly; custom-0 = opcode 0x0B, funct7 = 0.
#pragma once
#include <stdint.h>
static inline void bs_cfg(uint32_t desc_addr) {            // funct3 0: load the descriptor at desc_addr (scratchpad)
  asm volatile(".insn r 0x0B, 0, 0, x0, %0, x0" :: "r"(desc_addr) : "memory");
}
static inline uint32_t bs_run(void) {                       // funct3 1: start; returns the job id (0xFFFFFFFF if busy)
  uint32_t r; asm volatile(".insn r 0x0B, 1, 0, %0, x0, x0" : "=r"(r) :: "memory"); return r;
}
static inline uint32_t bs_wait(void) {                      // funct3 2: block until idle; status {JOBS[31:16], irq[2], err[1], done[0]}
  uint32_t r; asm volatile(".insn r 0x0B, 2, 0, %0, x0, x0" : "=r"(r) :: "memory"); return r;
}
static inline uint32_t bs_stat(uint32_t sel) {              // funct3 3: counter sel[3:0], high half if sel[4]
  uint32_t r; asm volatile(".insn r 0x0B, 3, 0, %0, %1, x0" : "=r"(r) : "r"(sel)); return r;
}
static inline uint32_t rdcycle(void) { uint32_t c; asm volatile("rdcycle %0" : "=r"(c)); return c; }
enum { CYC_BUSY = 0, CYC_FRONT = 1, BEATS_TOTAL = 2, BEATS_PLANNED = 3, BEATS_PROMO = 4, AXI_TXN = 5,
       STALL_DRAM = 6, STALL_SCALE = 7, SLICE_IDLE = 8, JOBS = 11 };
