/* bs_case.h -- load a golden-vector case (the .hex folders under sim/) and run it through bitsieve.h. Used by the Verilator
 * bench and by the board program, so a case that passes in simulation can be repeated on the KV260 with the same code.
 *   normal matrix: desc.hex x.hex ddr.hex y.hex (sim/2026-12-06_run8_golden_vectors/vectors/<case>; tile height h from
 *                  w6[27:26], e.g. sim/2026-12-26_run41_tile_height/vectors/syn/<case>)
 *   LM head:       desc.hex x.hex ddr.hex topk.hex csr.hex rf.hex exp.hex tok.hex rfd.hex (Run-32 cases)              */
#ifndef BS_CASE_H
#define BS_CASE_H
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <ctype.h>
#include "bitsieve.h"
#ifdef __cplusplus
extern "C" {
#endif
typedef struct { void *ctx; void (*put)(void *ctx, uint64_t off, const uint8_t b[16]); } bs_img;  /* writes 16 B at an image offset */
typedef struct {
  char name[96]; int head, gumbel; uint32_t desc[8], d_in, n_rows, k; uint32_t csr[5], rf[4], tok[3]; uint32_t img_bytes;
  int8_t x[4096]; uint64_t *ref; uint32_t n_ref;      /* y rows, or topk K words + refine K words */
} bs_case;

/* $readmemh subset: // comments, @address, one value per line. Returns the number of values, -1 if the file is missing. */
static inline long bs_hex(const char *dir, const char *f, uint64_t *v, long max) {
  char p[512], l[256]; long n = 0; snprintf(p, sizeof p, "%s/%s", dir, f); FILE *h = fopen(p, "r"); if (!h) return -1;
  while (fgets(l, sizeof l, h)) { if (!isxdigit((unsigned char)l[0])) continue; if (n < max) v[n] = strtoull(l, 0, 16); n++; }
  fclose(h); return n;
}
static inline long bs_hex_img(const char *path, const bs_img *m, uint32_t *top) {
  char l[256]; FILE *h = fopen(path, "r"); uint64_t a = 0; long n = 0; if (!h) return -1;
  while (fgets(l, sizeof l, h)) {
    if (l[0] == '@') { a = strtoull(l + 1, 0, 16) * 16; continue; }
    if (!isxdigit((unsigned char)l[0])) continue;
    uint8_t b[16]; for (int i = 0; i < 16; i++) { char t[3] = { l[30 - 2 * i], l[31 - 2 * i], 0 }; b[i] = (uint8_t)strtoul(t, 0, 16); }
    m->put(m->ctx, a, b); a += 16; n++; if (a > *top) *top = (uint32_t)a;
  }
  fclose(h); return n;
}
static inline int bs_case_load(bs_case *c, const char *dir, const char *ddr, const bs_img *m) {
  static uint64_t t[70000]; char p[512]; const char *s = strrchr(dir, '/');
  memset(c, 0, sizeof *c); snprintf(c->name, sizeof c->name, "%s", s ? s + 1 : dir);
  if (bs_hex(dir, "desc.hex", t, 8) != 8) { fprintf(stderr, "no case in %s\n", dir); return -1; }
  for (int i = 0; i < 8; i++) c->desc[i] = (uint32_t)t[i];
  c->head = (c->desc[0] >> 25) & 1; c->gumbel = (c->desc[0] >> 30) & 1; c->d_in = c->desc[1] & 0xFFFF; c->k = 1u << ((c->desc[0] >> 26) & 15);
  if (c->head) c->n_rows = 1024 * (c->desc[1] >> 16) - (c->desc[6] >> 16);
  else c->n_rows = bs_desc_rows(c->desc);                                              /* Run 43: n_tiles * h (Run-41 cases) */
  if (bs_hex(dir, "x.hex", t, 4096) != (long)c->d_in) return -2;
  for (uint32_t i = 0; i < c->d_in; i++) c->x[i] = (int8_t)t[i];
  if (ddr) snprintf(p, sizeof p, "%s", ddr); else snprintf(p, sizeof p, "%s/ddr.hex", dir);
  if (m && bs_hex_img(p, m, &c->img_bytes) < 0) return -3;
  c->n_ref = c->head ? 2 * c->k : c->n_rows; c->ref = (uint64_t *)malloc(8 * (size_t)c->n_ref);
  if (!c->head) {
    if (bs_hex(dir, "y.hex", c->ref, c->n_ref) != (long)c->n_ref) return -4;
    for (uint32_t i = 0; i < c->n_ref; i++) c->ref[i] = (uint64_t)((int64_t)(c->ref[i] << 16) >> 16);   /* 48-b signed */
  } else {
    if (bs_hex(dir, "topk.hex", c->ref, c->k) != (long)c->k || bs_hex(dir, "exp.hex", c->ref + c->k, c->k) != (long)c->k) return -5;
    if (bs_hex(dir, "csr.hex", t, 5) != 5) return -6;
    for (int i = 0; i < 5; i++) c->csr[i] = (uint32_t)t[i];
    if (bs_hex(dir, "rf.hex", t, 4) != 4) return -7;
    for (int i = 0; i < 4; i++) c->rf[i] = (uint32_t)t[i];
    if (bs_hex(dir, "tok.hex", t, 3) != 3) return -8;
    for (int i = 0; i < 3; i++) c->tok[i] = (uint32_t)t[i];
    snprintf(p, sizeof p, "%s/rfd.hex", dir); if (m && bs_hex_img(p, m, &c->img_bytes) < 0) return -9;
    /* the image holds only the K rows pass 2 reads; its window must cover the whole Q and scale regions */
    if (c->img_bytes < c->rf[0] + 1024 * c->n_rows) c->img_bytes = c->rf[0] + 1024 * c->n_rows;
    if (c->img_bytes < c->rf[1] + 16 * c->n_rows) c->img_bytes = c->rf[1] + 16 * c->n_rows;
  }
  c->img_bytes = (c->img_bytes + 4095u) & ~4095u;
  return 0;
}
/* Program everything the case needs except the image address. new_seed = 0 skips the key schedule (seed unchanged). */
static inline void bs_case_setup(const bs_dev *d, bs_case *c, uint32_t x_src, uint32_t y_dst, int new_seed) {
  c->desc[5] = x_src | y_dst << 16;
  bs_write_x(d, x_src, c->x, c->d_in);
  if (c->head) {
    if (c->gumbel) { if (new_seed) bs_set_seed(d, (uint64_t)c->csr[1] << 32 | c->csr[0]); bs_set_noise(d, c->csr[2], c->csr[3], c->csr[4]); }
    bs_set_refine(d, c->rf[0], c->rf[1], c->rf[2], c->rf[3]);
  }
}
/* Number of wrong result words (0 = bit-exact). Leaves the job held. */
static inline int bs_case_check(const bs_dev *d, const bs_case *c, int verbose) {
  uint32_t y = c->desc[5] >> 16; int bad = 0;
  for (uint32_t i = 0; i < c->n_ref; i++) {
    uint64_t v = bs_read_word(d, y + i);
    if (v != c->ref[i]) { if (verbose && bad < 4) printf("  %s word %u = %016llx, expected %016llx\n", c->name, i, (unsigned long long)v, (unsigned long long)c->ref[i]); bad++; }
  }
  if (c->head) {
    if (bs_read_word(d, y + 2 * c->k) != ((uint64_t)c->tok[0] << 32 | c->tok[1])) bad++;
    if ((uint32_t)bs_read_word(d, y + 2 * c->k + 1) != c->tok[2]) bad++;
  }
  return bad;
}
#ifdef __cplusplus
}
#endif
#endif
