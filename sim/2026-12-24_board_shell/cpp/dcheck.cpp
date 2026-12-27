// bs_dcheck against an independent reference written from the A3 §7.1 rules with plain 64-b arithmetic.
// Run 43: normal descriptors carry the tile height hs = w6[27:26] (h = 1024 >> hs): sizes >> hs, y = n_tiles * h words.
// Random descriptors are built around legal ones (regions placed back to back or a few bytes off, sizes at the limits), so
// that accept and reject cases are both frequent.  usage: dcheck [tests] [seed]
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <memory>
#include "Vdcheck_top.h"
#include "verilated.h"
typedef uint64_t u64; typedef uint32_t u32;
static u64 rs = 88172645463325252ull;
static u32 rnd() { rs ^= rs << 13; rs ^= rs >> 7; rs ^= rs << 17; return (u32)(rs >> 13); }
static bool one_in(int n) { return rnd() % n == 0; }
static int ref(const u32 w[8], u32 rq, u32 rsc, u32 win, bool ok) {
  u32 mode = w[0] & 3; bool st = mode == 2, tk = (w[0] >> 25) & 1, gu = (w[0] >> 30) & 1, rf = (w[0] >> 6) & 1; u64 k = 1ull << ((w[0] >> 26) & 15);
  u64 din = w[1] & 0xFFFF, nt = w[1] >> 16, xs = w[5] & 0xFFFF, y = w[5] >> 16; int hs = (!st && !tk) ? (w[6] >> 26) & 3 : 0;
  if ((w[0] >> 31) || ((w[0] >> 7) & 1) || (w[6] & 0xFFFF) || !ok) return 1;
  struct R { u64 b, n, al; } r[5]; int n = 0;
  if (st) { if (!w[1] || (w[1] >> 24) || rf || tk || gu) return 1; r[n++] = {w[2], 256ull * w[1], 256}; }
  else {
    if (!din || din > 4096 || din % 128 || !nt || nt > 256 || (tk && (w[6] >> 26))) return 1;
    u64 yw = tk ? (rf ? 2 * k + 2 : k) : (1024 >> hs) * nt;
    if (!tk && (y % 64 || (w[6] >> 28) || ((w[6] >> 16) & 0x3FF) || rf || gu)) return 1;
    if (y + yw > 8192 || xs + din / 4 > 16384) return 1;
    if (xs < 2 * (y + yw) && 2 * y < xs + din / 4) return 1;
    u64 rows = 1024 * nt - (w[6] >> 16);
    r[n++] = {w[2], (512 * din * nt) >> hs, 16}; if (mode == 1) r[n++] = {w[3], (512 * din * nt) >> hs, 16}; r[n++] = {w[4], (8 * din * nt) >> hs, 16};
    if (tk && rf) { r[n++] = {rq, 1024 * rows, 1024}; r[n++] = {rsc, 16 * rows, 16}; }
  }
  for (int i = 0; i < n; i++) {
    if (r[i].b % r[i].al || r[i].b + r[i].n > win) return 2;
    for (int j = 0; j < i; j++) if (r[i].b < r[j].b + r[j].n && r[j].b < r[i].b + r[i].n) return 2;
  }
  return 0;
}
int main(int c, char **v) {
  long N = c > 1 ? atol(v[1]) : 1000000; if (c > 2) rs ^= strtoull(v[2], 0, 0) * 0x9E3779B97F4A7C15ull;
  std::unique_ptr<Vdcheck_top> t(new Vdcheck_top); auto tick = [&] { t->clk = 0; t->eval(); t->clk = 1; t->eval(); };
  int nohs = getenv("NOHS") ? 1 : 0;                                              // Run 43 negative check: hs ignored -> must FAIL
  t->rst_n = 0; t->go = 0; t->nohs = 0; tick(); tick(); t->rst_n = 1; tick(); long cnt[3] = {0, 0, 0}, bad = 0, maxc = 0, fine_hs = 0;
  for (long i = 0; i < N; i++) {
    u32 w[8] = {0}, rq, rsc, win; u32 mode = rnd() & 3; bool tk = one_in(3), rf = tk && one_in(2); u32 hs = (tk || one_in(3)) ? 0 : rnd() % 4;
    u32 din = 128 * (1 + rnd() % 32), nt = tk ? 1 + rnd() % 256 : 1 + rnd() % (8u << hs);
    if (one_in(3)) { din = 128u << (rnd() % 6); nt = one_in(2) ? (tk ? 256 : (8u << hs) + (one_in(2) ? 1 : 0)) : 1 + rnd() % 3; }
    u32 lk = 1 + rnd() % 9, pad = tk ? rnd() % 1024 : 0;
    w[0] = mode | (tk ? 1u << 25 | lk << 26 : 0) | (rf ? 1u << 6 : 0) | (tk && one_in(2) ? 1u << 30 : 0); w[1] = din | nt << 16; w[6] = pad << 16 | hs << 26;
    u64 sz[5] = {(512ull * din * nt) >> hs, (512ull * din * nt) >> hs, (8ull * din * nt) >> hs, 1024ull * (1024 * nt - pad), 16ull * (1024 * nt - pad)}, a[5]; int o[5] = {0, 1, 2, 3, 4};
    if (mode == 2) { w[0] = 2; w[1] = 1 + (rnd() % (one_in(2) ? 64 : 1 << 24)); w[6] = 0; sz[0] = 256ull * w[1]; }
    for (int j = 4; j > 0; j--) std::swap(o[j], o[rnd() % (j + 1)]);
    u64 p = one_in(2) ? 0 : 16 * (rnd() % 4096);                                   // place the regions in random order, back to back
    for (int j = 0; j < 5; j++) { int q = o[j]; if ((q == 1 && mode != 1) || (q >= 3 && !(tk && rf && mode != 2)) || (q == 2 && mode == 2)) { a[q] = rnd(); continue; }
      u64 al = q == 3 ? 1024 : (mode == 2 ? 256 : 16); p = (p + al - 1) / al * al; a[q] = p; p += sz[q]; if (one_in(4)) p += 16 * (rnd() % 100); }
    win = p > 0xFFFFFFF0ull ? 0xFFFFFFF0u : (u32)p; if (one_in(4)) win += 4096; if (one_in(8)) win -= 16; if (one_in(16)) win = rnd() & ~15u;
    u32 y = 64 * (rnd() % 128), x = rnd() % 16384; if (one_in(2)) { y = 0; x = 2 * 1024 * (tk ? 1 : nt) >> hs; if (one_in(4)) x -= 1; }
    if (!tk && one_in(4)) y = 8192 - 64 * (rnd() % 4) - (1024u >> hs) * nt;                        // results end near the last word if (one_in(4)) x = 16384 - din / 4 + (one_in(4) ? 1 : 0);
    w[2] = (u32)a[0]; w[3] = (u32)a[1]; w[4] = (u32)a[2]; w[5] = (x & 0xFFFF) | y << 16; rq = (u32)a[3]; rsc = (u32)a[4]; w[7] = rnd();
    if (one_in(6)) { int q = rnd() % 5; u32 dl = one_in(2) ? 16u : (u32)-16; (q == 0 ? w[2] : q == 1 ? w[3] : q == 2 ? w[4] : q == 3 ? rq : rsc) += dl; }
    if (one_in(12)) w[rnd() % 7] ^= 1u << (rnd() % 32);
    bool ok = !one_in(50); int e = ref(w, rq, rsc, win, ok);
    for (int j = 0; j < 8; j++) t->desc[j] = w[j]; t->rq_base = rq; t->rsc_base = rsc; t->win_bytes = win; t->win_ok = ok; t->nohs = nohs; t->go = 1; tick(); t->go = 0;
    long k = 1; while (!t->done && k < 100) { tick(); k++; } if (k > maxc) maxc = k;
    cnt[e]++; if (e == 0 && !tk && mode != 2 && hs) fine_hs++; if (!t->done || t->code != e) { if (++bad < 6) { printf("test %ld: rtl %d ref %d ok %d win %08x rq %08x rsc %08x w", i, t->done ? (int)t->code : -1, e, ok, win, rq, rsc); for (int j = 0; j < 8; j++) printf(" %08x", w[j]); printf("\n"); } }
  }
  printf("dcheck: %ld descriptors (%ld fine, %ld of them h < 1024; %ld bad descriptor, %ld bad range), %ld wrong, at most %ld cycles -> %s\n", N, cnt[0], fine_hs, cnt[1], cnt[2], bad, maxc, bad ? "FAIL" : "PASS");
  return bad != 0;
}
