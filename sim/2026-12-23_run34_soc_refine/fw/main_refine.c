// Run 34: firmware for the one-descriptor LM head (pass 1 + pass 2, w0.refine_en) through rtl/bs_soc.sv.
// For each record of PROG (fw_data.h from gen_soc_refine.py) the firmware
//   - copies the head's x into the scratchpad (stands in for the VU) and writes the head descriptor (topk_en, log2K,
//     gumbel_en, refine_en, n_pad in w6[31:16]; irq_en on; y_dst from the record);
//   - if asked: GSEED (LO then HI = key-schedule start) + GSTAT.rk_ok poll, then TOK / GSCALE / GSH;
//   - writes the Run-32 pass-2 CSRs selected by the record's mask: RQ_BASE (0x18), RSC_BASE (0x1C), RSX (0x20), RINVT (0x24);
//   - bs.cfg / bs.run / bs.wait, reads the monitor registers, and for an accepted descriptor reads the 2K + 2 result words:
//     check word over the K tracker words, the K refine words and the token word (2K + 1 64-b words), the token row,
//     its score and z, and the pass-2 cycle count; sends a 16-word mailbox record:
//   0 0xB7000000 | record  1 job id  2 status (bs.wait)  3 BEATS_TOTAL  4 AXI_TXN  5 JOBS  6 check word  7 token row
//   8 score (fp32 bits)  9 z (fp32 bits)  10 pass-2 cycles  11 TOPK_INS  12 cycles: CSR writes (incl. rk_ok wait)
//   13 rk_ok polls  14 cycles: bs.cfg + bs.run  15 cycles: bs.run -> bs.wait return
#include "bs.h"
#include "fw_data.h"
#define SP    ((volatile uint32_t *)0x12000000)
#define MB    (*(volatile uint32_t *)0x10000000)
#define CSR   ((volatile uint32_t *)0x11000000)
enum { GSEED_LO = 0, GSEED_HI = 1, TOK = 2, GSCALE = 3, GSH = 4, GSTAT = 5, RQ_BASE = 6, RSC_BASE = 7, RSX = 8, RINVT = 9 };
enum { TOPK_INS = 13 };
enum { P_HEAD, P_SEED, P_GCSR, P_MASK, P_TOK, P_GS, P_GSH, P_RQ, P_RSC, P_RSX, P_RINVT, P_YDST, P_BAD };
static uint32_t ysum(volatile uint32_t *p, uint32_t nwords) {
  uint32_t h = 0x811C9DC5u;
  for (uint32_t i = 0; i < nwords; i++) { h = ((h << 5) | (h >> 27)) ^ p[i]; h += 0x9E3779B9u; }
  return h;
}
int main(void) {
  for (uint32_t r = 0; r < NREC; r++) {
    const uint32_t *p = PROG[r];
    uint32_t h = p[P_HEAD], ydst = p[P_YDST];
    for (uint32_t i = 0; i < XWORDS[h]; i++) SP[X_WORD + i] = XB[XOFF[h] + i];
    volatile uint32_t *d = &SP[DESC_WORD];
    for (int k = 0; k < 8; k++) d[k] = DESC[h][k];
    d[5] = (X_WORD & 0xFFFF) | (ydst << 16);
    d[0] |= 1u << 24;                                       // irq_en
    uint32_t t0 = rdcycle(), polls = 0;
    if (p[P_SEED]) {
      CSR[GSEED_LO] = SEED_LO; CSR[GSEED_HI] = SEED_HI;
      while (!(CSR[GSTAT] & 1u) && polls < 1000u) polls++;
    }
    if (p[P_GCSR]) { CSR[TOK] = p[P_TOK]; CSR[GSCALE] = p[P_GS]; CSR[GSH] = p[P_GSH]; }
    uint32_t m = p[P_MASK];
    if (m & 1u) CSR[RQ_BASE] = p[P_RQ];
    if (m & 2u) CSR[RSC_BASE] = p[P_RSC];
    if (m & 4u) CSR[RSX] = p[P_RSX];
    if (m & 8u) CSR[RINVT] = p[P_RINVT];
    uint32_t t1 = rdcycle();
    bs_cfg(0x12000000u + 4 * DESC_WORD);
    uint32_t id = bs_run();
    uint32_t t2 = rdcycle();
    uint32_t st = bs_wait();
    uint32_t t3 = rdcycle();
    uint32_t beats = bs_stat(BEATS_TOTAL), txn = bs_stat(AXI_TXN), jobs = bs_stat(JOBS), ins = bs_stat(TOPK_INS);
    uint32_t chk = 0, row = 0, score = 0, z = 0, p2c = 0;
    if (!p[P_BAD]) {
      uint32_t K = 1u << ((DESC[h][0] >> 26) & 15);
      volatile uint32_t *y = &SP[2 * ydst];                 // 64-b word q = 32-b words 2q (low), 2q + 1 (high)
      chk = ysum(y, 4 * K + 2);                             // K tracker words, K refine words, the token word
      score = y[4 * K]; row = y[4 * K + 1] & 0x3FFFFu;
      z = y[4 * K + 2]; p2c = y[4 * K + 3];
    }
    uint32_t rec[16] = {0xB7000000u | r, id, st, beats, txn, jobs, chk, row, score, z, p2c, ins,
                        t1 - t0, polls, t2 - t1, t3 - t2};
    for (int k = 0; k < 16; k++) MB = rec[k];
  }
  return 0;
}
