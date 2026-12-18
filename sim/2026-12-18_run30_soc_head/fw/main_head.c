// Run 30: firmware LM-head pass 1 through rtl/bs_soc.sv (PicoRV32 + PCPI + Gumbel CSRs at 0x1100_0000 + bs_core).
// For each record of PROG (fw_data.h from gen_head_soc.py) the firmware
//   - copies the head's x into the scratchpad (stands in for the VU) and writes the head descriptor (topk_en, log2K,
//     gumbel_en, n_pad in w6[31:16]; irq_en on; y_dst = Y_DST);
//   - if asked: writes GSEED (LO then HI = starts the 21-cycle round-key FSM) and polls GSTAT.rk_ok, then TOK / GSCALE / GSH;
//   - bs.cfg / bs.run / bs.wait, reads monitor registers 2, 5, 11, 12-15, computes the check word over the K result words
//     and sends a 16-word mailbox record:
//   0 0xB6000000 | record   1 job id   2 status (bs.wait)   3 BEATS_TOTAL   4 AXI_TXN   5 JOBS   6 check word of the K words
//   7 top row (word 0 [57:40])   8 TOPK_CAND  9 TOPK_INS  10 TOPK_STALL  11 TOPK_CYC
//   12 cycles: CSR writes (incl. the rk_ok wait)   13 rk_ok polls   14 cycles: bs.cfg + bs.run   15 cycles: bs.run -> bs.wait return
#include "bs.h"
#include "fw_data.h"
#define SP    ((volatile uint32_t *)0x12000000)
#define MB    (*(volatile uint32_t *)0x10000000)
#define CSR   ((volatile uint32_t *)0x11000000)
enum { GSEED_LO = 0, GSEED_HI = 1, TOK = 2, GSCALE = 3, GSH = 4, GSTAT = 5 };
enum { TOPK_CAND = 12, TOPK_INS = 13, TOPK_STALL = 14, TOPK_CYC = 15 };
#define DESC_WORD 0x3C00u
static uint32_t ysum(volatile uint32_t *p, uint32_t nwords) {
  uint32_t h = 0x811C9DC5u;
  for (uint32_t i = 0; i < nwords; i++) { h = ((h << 5) | (h >> 27)) ^ p[i]; h += 0x9E3779B9u; }
  return h;
}
int main(void) {
  for (uint32_t r = 0; r < NREC; r++) {
    uint32_t h = PROG[r][0];
    for (uint32_t i = 0; i < XWORDS[h]; i++) SP[X_WORD + i] = XB[XOFF[h] + i];
    volatile uint32_t *d = &SP[DESC_WORD];
    for (int k = 0; k < 8; k++) d[k] = DESC[h][k];
    d[5] = (X_WORD & 0xFFFF) | (Y_DST << 16);
    d[0] |= 1u << 24;                                       // irq_en
    uint32_t t0 = rdcycle(), polls = 0;
    if (PROG[r][2]) {                                       // new seed: LO, then HI (starts the key schedule)
      CSR[GSEED_LO] = SEED_LO; CSR[GSEED_HI] = SEED_HI;
      while (!(CSR[GSTAT] & 1u) && polls < 1000u) polls++;  // rk_ok (bs_ctrl would also wait in START); give up after 1000 polls
    }
    if (PROG[r][3]) { CSR[TOK] = PROG[r][4]; CSR[GSCALE] = PROG[r][5]; CSR[GSH] = PROG[r][6]; }
    uint32_t t1 = rdcycle();
    bs_cfg(0x12000000u + 4 * DESC_WORD);
    uint32_t id = bs_run();
    uint32_t t2 = rdcycle();
    uint32_t st = bs_wait();
    uint32_t t3 = rdcycle();
    uint32_t beats = bs_stat(BEATS_TOTAL), txn = bs_stat(AXI_TXN), jobs = bs_stat(JOBS);
    uint32_t cand = bs_stat(TOPK_CAND), ins = bs_stat(TOPK_INS), stall = bs_stat(TOPK_STALL), tcyc = bs_stat(TOPK_CYC);
    uint32_t chk = 0, top = 0;
    if (!PROG[r][7]) {
      uint32_t K = 1u << ((DESC[h][0] >> 26) & 15);
      chk = ysum(&SP[2 * Y_DST], 2 * K);
      top = (SP[2 * Y_DST + 1] >> 8) & 0x3FFFF;             // word 0 bits [57:40]
    }
    uint32_t rec[16] = {0xB6000000u | r, id, st, beats, txn, jobs, chk, top, cand, ins, stall, tcyc,
                        t1 - t0, polls, t2 - t1, t3 - t2};
    for (int k = 0; k < 16; k++) MB = rec[k];
  }
  return 0;
}
