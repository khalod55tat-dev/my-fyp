/* bitsieve.h -- host driver for the KV260 board layer (rtl/board/bs_shell.sv). C99, header only, no OS calls.
 *
 * The register access goes through two callbacks, so the same driver runs in the Verilator bench
 * (sim/2026-12-24_board_shell) and on the board (sw/bs_board.c, /dev/mem). What was tested is what runs.
 *
 *   bs_dev d = { io_ctx, rd, wr };
 *   bs_probe(&d);                                   check the ID register
 *   bs_set_image(&d, phys, bytes);                  4 KB aligned physical address of the image, size a multiple of 16
 *   bs_desc_matrix(desc, ...);  bs_write_x(&d, x_src, x, d_in);
 *   rc = bs_run(&d, desc, job, max_polls, &rep);    START, poll, report (rc = 0 or BS_E*, rep.fault = hardware code)
 *   bs_read_y(&d, y_dst, y, n_rows);                only if rc == 0
 *   bs_ack(&d, job);                                frees the shell for the next job
 */
#ifndef BITSIEVE_H
#define BITSIEVE_H
#include <stdint.h>
#include <stddef.h>
#ifdef __cplusplus
extern "C" {
#endif

typedef struct {
  void *ctx;
  uint32_t (*rd)(void *ctx, uint32_t off);
  void     (*wr)(void *ctx, uint32_t off, uint32_t val);
} bs_dev;

enum { BS_ID = 0x000, BS_START = 0x004, BS_ACK = 0x008, BS_CTRL = 0x00C, BS_STATUS = 0x010, BS_SEQ = 0x014, BS_BASE_LO = 0x018,
       BS_BASE_HI = 0x01C, BS_BYTES = 0x020, BS_WDOG = 0x024, BS_FLAGS = 0x028, BS_PEAK = 0x02C, BS_WORDS = 0x030, BS_CYCLES = 0x034,
       BS_BADACC = 0x038, BS_BUILD = 0x03C, BS_DESC = 0x040, BS_GSEED_LO = 0x060, BS_GSEED_HI = 0x064, BS_TOK = 0x068,
       BS_GSCALE = 0x06C, BS_GSH = 0x070, BS_RQ_BASE = 0x074, BS_RSC_BASE = 0x078, BS_RSX = 0x07C, BS_RINVT = 0x080,
       BS_XSUM_LO = 0x090, BS_XSUM_HI = 0x094, BS_CNT = 0x100, BS_SPAD = 0x10000 };
#define BS_ID_VALUE 0x42534B31u
#define BS_SPAD_BYTES 0x10000u
/* STATUS bits */
#define BS_ST_BUSY 0x01u
#define BS_ST_HELD 0x02u
#define BS_ST_ERROR 0x04u
#define BS_ST_QUAR 0x08u
#define BS_ST_PORTS_IDLE 0x200u
#define BS_ST_RK_OK 0x400u
#define BS_ST_FAULT(s) (((s) >> 16) & 0xFFu)
/* driver return codes */
enum { BS_OK = 0, BS_ENODEV = -1, BS_EARG = -2, BS_EBUSY = -3, BS_ETIMEOUT = -4, BS_EFAULT = -5, BS_EQUAR = -6 };
/* monitor counters (A3 §7.3) */
enum { BS_C_BUSY = 0, BS_C_FRONT, BS_C_BEATS, BS_C_PLANNED, BS_C_PROMO, BS_C_TXN, BS_C_STALL_DRAM, BS_C_STALL_SCALE, BS_C_SLICE_IDLE,
       BS_C_JOBS = 11, BS_C_TK_CAND, BS_C_TK_INS, BS_C_TK_STALL, BS_C_TK_CYC };
enum { BS_M0 = 0, BS_M1 = 1, BS_STREAM = 2, BS_M3 = 3 };

typedef struct {
  uint32_t status, fault, flags, peak, words, cycles;
  uint64_t c[16];
} bs_report;

static inline const char *bs_fault_name(uint32_t f) {
  static const char *const n[] = { "none", "bad descriptor", "DDR range", "engine read outside the image", "bus error (RRESP)",
    "AXI protocol error (quarantine)", "watchdog", "reads never returned (quarantine)", "rejected by the engine",
    "counter mismatch", "aborted by the host" };
  return f < sizeof n / sizeof n[0] ? n[f] : "unknown";
}

static inline uint32_t bs_rd(const bs_dev *d, uint32_t off) { return d->rd(d->ctx, off); }
static inline void bs_wr(const bs_dev *d, uint32_t off, uint32_t v) { d->wr(d->ctx, off, v); }

static inline int bs_probe(const bs_dev *d) { return bs_rd(d, BS_ID) == BS_ID_VALUE ? BS_OK : BS_ENODEV; }

static inline int bs_set_image(const bs_dev *d, uint64_t phys, uint32_t bytes) {
  if ((phys & 0xFFFu) || (phys >> 40) || !bytes || (bytes & 15u)) return BS_EARG;
  bs_wr(d, BS_BASE_LO, (uint32_t)phys); bs_wr(d, BS_BASE_HI, (uint32_t)(phys >> 32)); bs_wr(d, BS_BYTES, bytes);
  return BS_OK;
}

/* LM-head registers. Changing only TOK / GSCALE / GSH per token does not need a new seed. */
static inline void bs_set_seed(const bs_dev *d, uint64_t seed) {
  bs_wr(d, BS_GSEED_LO, (uint32_t)seed); bs_wr(d, BS_GSEED_HI, (uint32_t)(seed >> 32));
}
static inline void bs_set_noise(const bs_dev *d, uint32_t tok, uint32_t gscale, uint32_t gsh) {
  bs_wr(d, BS_TOK, tok); bs_wr(d, BS_GSCALE, gscale); bs_wr(d, BS_GSH, gsh);
}
static inline void bs_set_refine(const bs_dev *d, uint32_t rq_base, uint32_t rsc_base, uint32_t sx_fp32, uint32_t invt_fp32) {
  bs_wr(d, BS_RQ_BASE, rq_base); bs_wr(d, BS_RSC_BASE, rsc_base); bs_wr(d, BS_RSX, sx_fp32); bs_wr(d, BS_RINVT, invt_fp32);
}

/* Descriptors (A3 §7.1). Bases are byte offsets into the image. x_src: 32-b words, y_dst: 64-b words, multiple of 64. */
static inline void bs_desc_matrix(uint32_t w[8], uint32_t mode, uint32_t d_in, uint32_t n_tiles, uint32_t n0, uint32_t n1, uint32_t sc,
                                  uint32_t n_hi, uint32_t n_any, uint32_t theta, uint32_t x_src, uint32_t y_dst) {
  w[0] = (mode & 3u) | ((theta & 7u) << 3); w[1] = (d_in & 0xFFFFu) | (n_tiles << 16);
  w[2] = n0; w[3] = n1; w[4] = sc; w[5] = (x_src & 0xFFFFu) | (y_dst << 16); w[6] = 0;
  w[7] = (n_hi & 0x1FFFu) | ((n_any & 0x1FFFu) << 16);
}
static inline void bs_desc_head(uint32_t w[8], unsigned log2k, int gumbel, int refine, uint32_t n_pad) {   /* on top of bs_desc_matrix */
  w[0] |= (1u << 25) | ((uint32_t)log2k << 26) | (gumbel ? 1u << 30 : 0u) | (refine ? 1u << 6 : 0u);
  w[6] = n_pad << 16;
}
/* Run 43: tile height h = 1024 >> hs rows (hs 0..3) for a normal matrix descriptor (A3 §7.1 w6[27:26]): the image holds
 * n_tiles tiles of h rows (N0 / N1 512 d_in n_tiles >> hs bytes, scales 8 d_in n_tiles >> hs), y gets n_tiles * h words.
 * Needs a bitstream whose BUILD register has BS_BUILD_HS set; older ones reject the descriptor (fault 1). */
#define BS_BUILD_HS (1u << 18)
static inline void bs_desc_height(uint32_t w[8], unsigned hs) { w[6] = (w[6] & ~(3u << 26)) | ((hs & 3u) << 26); }
static inline uint32_t bs_desc_rows(const uint32_t w[8]) {                             /* result rows of a normal descriptor */
  return (1024u >> ((w[6] >> 26) & 3u)) * (w[1] >> 16);
}
static inline void bs_desc_stream(uint32_t w[8], uint32_t start, uint32_t bytes) {    /* DDR read probe, 256-B units */
  for (int i = 0; i < 8; i++) w[i] = 0;
  w[0] = BS_STREAM; w[1] = bytes / 256u; w[2] = start;
}

static inline int bs_write_x(const bs_dev *d, uint32_t x_src, const int8_t *x, uint32_t n) {
  if ((n & 3u) || 4u * x_src + n > BS_SPAD_BYTES) return BS_EARG;
  for (uint32_t i = 0; i < n; i += 4)
    bs_wr(d, BS_SPAD + 4u * x_src + i, (uint32_t)(uint8_t)x[i] | (uint32_t)(uint8_t)x[i + 1] << 8 | (uint32_t)(uint8_t)x[i + 2] << 16 | (uint32_t)(uint8_t)x[i + 3] << 24);
  return BS_OK;
}
static inline uint64_t bs_read_word(const bs_dev *d, uint32_t q) {                    /* one 64-b result word */
  uint32_t lo = bs_rd(d, BS_SPAD + 8u * q);
  return lo | (uint64_t)bs_rd(d, BS_SPAD + 8u * q + 4u) << 32;
}
static inline void bs_read_y(const bs_dev *d, uint32_t y_dst, int64_t *y, uint32_t n_rows) {
  for (uint32_t i = 0; i < n_rows; i++) y[i] = (int64_t)bs_read_word(d, y_dst + i);
}

static inline int bs_start(const bs_dev *d, const uint32_t w[8], uint32_t job) {
  uint32_t st = bs_rd(d, BS_STATUS);
  if (!job) return BS_EARG;
  if (st & BS_ST_QUAR) return BS_EQUAR;
  if (st & (BS_ST_BUSY | BS_ST_HELD)) return BS_EBUSY;
  for (uint32_t i = 0; i < 8; i++) bs_wr(d, BS_DESC + 4u * i, w[i]);
  bs_wr(d, BS_START, job);
  return BS_OK;
}
static inline void bs_ack(const bs_dev *d, uint32_t job) { bs_wr(d, BS_ACK, job); }
static inline void bs_abort(const bs_dev *d) { bs_wr(d, BS_CTRL, 1u); }

/* Poll until the job is held. Read the results before bs_ack. */
static inline int bs_wait(const bs_dev *d, uint32_t job, uint32_t max_polls, bs_report *r) {
  uint32_t st = 0, i = 0;
  for (; i < max_polls; i++) { st = bs_rd(d, BS_STATUS); if (st & (BS_ST_HELD | BS_ST_QUAR)) break; }
  if (r) {
    r->status = st; r->fault = BS_ST_FAULT(st); r->flags = bs_rd(d, BS_FLAGS); r->peak = bs_rd(d, BS_PEAK);
    r->words = bs_rd(d, BS_WORDS); r->cycles = bs_rd(d, BS_CYCLES);
    for (uint32_t k = 0; k < 16; k++) { uint32_t lo = bs_rd(d, BS_CNT + 8u * k); r->c[k] = lo | (uint64_t)bs_rd(d, BS_CNT + 8u * k + 4u) << 32; }
  }
  if (i == max_polls) return BS_ETIMEOUT;
  if (st & BS_ST_QUAR) return BS_EQUAR;
  if (bs_rd(d, BS_SEQ) != job) return BS_EFAULT;                                      /* somebody else's result */
  return (st & BS_ST_ERROR) ? BS_EFAULT : BS_OK;
}
static inline int bs_run(const bs_dev *d, const uint32_t w[8], uint32_t job, uint32_t max_polls, bs_report *r) {
  int rc = bs_start(d, w, job);
  return rc ? rc : bs_wait(d, job, max_polls, r);
}
static inline uint64_t bs_xsum(const bs_dev *d) { uint32_t lo = bs_rd(d, BS_XSUM_LO); return lo | (uint64_t)bs_rd(d, BS_XSUM_HI) << 32; }
#ifdef __cplusplus
}
#endif
#endif
