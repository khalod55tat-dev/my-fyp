// Run 24: firmware test for rtl/bs_soc.sv. Runs one real Qwen3-0.6B layer (qkv, o, gate;up, down; fw_data.h from
// gen_layer.py) through bs_core with the PCPI instructions and reports each run to the mailbox (17 words):
//   0 0xB5000000 | record   1 job id (bs.run)   2 status (bs.wait)   3 BEATS_TOTAL   4 AXI_TXN   5 JOBS
//   6 CYC_BUSY   7 CYC_FRONT   8 STALL_DRAM   9 SLICE_IDLE
//   10 cycles: x copy + descriptor write (stands in for the VU, which writes x in the real system)
//   11 cycles: bs.cfg + bs.run           12 cycles: after bs.run until bs.wait returns
//   13 cycles: 8 bs.stat reads           14-16 ysum() check word of each descriptor's y region (64-b rows)
#include "bs.h"
#include "fw_data.h"
#define SP   ((volatile uint32_t *)0x12000000)
#define MB   (*(volatile uint32_t *)0x10000000)
#define DESC_WORD 0x3C00u                                    // descriptors at scratchpad byte 0xF000
// y check word per region: h = rotl(h, 5) ^ w, h += 0x9E3779B9 over every 32-b word of the region (low then high
// word of each 64-b row). Cheap on RV32I (no multiply, no table): Run 24 first used a byte-wise CRC-32, which took
// ~1 M CPU cycles per 32 KB in simulation and dominated the run time; the testbench checks every y row anyway.
static uint32_t ysum(volatile uint32_t *p, uint32_t nwords) {
  uint32_t h = 0x811C9DC5u;
  for (uint32_t i = 0; i < nwords; i++) { h = ((h << 5) | (h >> 27)) ^ p[i]; h += 0x9E3779B9u; }
  return h;
}
int main(void) {
  for (int r = 0; r < NRUN; r++) {
    uint32_t t0 = rdcycle(), n = 0;
    for (int j = 0; j < 3 && RUN[r][j][0] >= 0; j++) n = j + 1;
    for (uint32_t j = 0; j < n; j++) {
      int g = RUN[r][j][0]; uint32_t xw = RUN[r][j][1], yd = RUN[r][j][2];
      for (uint32_t i = 0; i < XWORDS[g]; i++) SP[xw + i] = XB[XOFF[g] + i];
      volatile uint32_t *d = &SP[DESC_WORD + 8 * j];
      for (int k = 0; k < 8; k++) d[k] = DESC[g][k];
      d[5] = (xw & 0xFFFF) | (yd << 16);
      d[6] = (j + 1 < n) ? DESC_WORD + 8 * (j + 1) : 0;      // w6: next descriptor (scratchpad word address)
      if (j + 1 == n) d[0] |= 1u << 24;                      // irq_en on the last descriptor
      if (RUNBAD[r] && j == 0) d[1] &= 0xFFFF0000u;          // invalid: d_in = 0
    }
    uint32_t t1 = rdcycle();
    bs_cfg(0x12000000u + 4 * DESC_WORD);
    uint32_t id = bs_run();
    uint32_t t2 = rdcycle();
    uint32_t st = bs_wait();
    uint32_t t3 = rdcycle();
    uint32_t beats = bs_stat(BEATS_TOTAL), txn = bs_stat(AXI_TXN), jobs = bs_stat(JOBS), busy = bs_stat(CYC_BUSY);
    uint32_t front = bs_stat(CYC_FRONT), sdram = bs_stat(STALL_DRAM), sidle = bs_stat(SLICE_IDLE), bhi = bs_stat(BEATS_TOTAL | 16);
    uint32_t t4 = rdcycle();
    uint32_t crc[3] = {0, 0, 0};
    if (!RUNBAD[r]) for (uint32_t j = 0; j < n; j++) crc[j] = ysum(&SP[2 * RUN[r][j][2]], 2 * ROWS[RUN[r][j][0]]);
    uint32_t rec[17] = {0xB5000000u | r, id, st, beats, txn, jobs, busy, front, sdram, sidle,
                        t1 - t0, t2 - t1, t3 - t2, t4 - t3, crc[0], crc[1], crc[2]};
    if (bhi != 0) rec[3] = 0xFFFFFFFFu;                      // > 2^32 beats cannot happen here
    for (int k = 0; k < 17; k++) MB = rec[k];
  }
  return 0;
}
