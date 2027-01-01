// Host path for BitSieve on the KV260: int16 x in, int64 y out, the same interface as the ARM kernel in bs37_cpu.py.
// Works with the R2 and the R3 bitstream (same registers). Built on the board:
//   gcc -O3 -mcpu=native -shared -fPIC -o libbs_r3.so bs_r3.c
//
// Memory rules (PYNQ 3.0.1 + zocl):
//  - pynq.allocate(..., cacheable=0), the default, is mapped write-combined: the ARM never caches it, so it needs no
//    flush and no invalidate, only a barrier before the launch. Writes are fast, reads are slow (one 16-byte load at a time).
//  - so x and the weights stay in such a buffer, and y goes to a small cacheable buffer that is invalidated line by line.
#include <stddef.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
#ifdef SIM                                    // register access through the Verilator model
extern uint32_t (*sim_rd)(uint32_t); extern void (*sim_wr)(uint32_t, uint32_t);
#define RD(o) sim_rd(o)
#define WR(o, v) sim_wr(o, v)
#else
#define RD(o) (regs[(o) >> 2])
#define WR(o, v) (regs[(o) >> 2] = (v))
#endif
#ifdef __aarch64__
#define BARRIER() __asm__ volatile("dsb sy" ::: "memory")
static void drop_lines(const void *p, size_t n) {          // clean + invalidate, allowed from user space on arm64 Linux
    for (uintptr_t a = (uintptr_t)p & ~63UL; a < (uintptr_t)p + n; a += 64) __asm__ volatile("dc civac, %0" ::"r"(a) : "memory");
    BARRIER();
}
#else
#define BARRIER() __sync_synchronize()
static void drop_lines(const void *p, size_t n) { (void)p; (void)n; }
#endif
static uint64_t now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC_RAW, &t); return t.tv_sec * 1000000000ULL + t.tv_nsec; }

void bs_barrier(void) { BARRIER(); }
// Weights of format 0 hold m + 8 with m = -7..7, so a 4-bit code of 0 is damage. R2 checks this while it reads; R3 reads the two
// halves at different times, so the image is checked once, when it is loaded. Returns the number of bad weights.
long bs_check_d4(const uint8_t *im, int d, int rows) {
    long bad = 0; size_t P = (size_t)d * 256;
    for (int t = 0; t < rows / 1024; t++) for (size_t i = 0; i < P; i++) {
        unsigned v = im[2 * t * P + i] | im[(2 * t + 1) * P + i]; v |= v >> 1; bad += 4 - __builtin_popcount(v & 0x55);
    }
    return bad;
}
// n (multiple of 8) signed 9-bit values, lowest bit first: 8 values -> 9 bytes
void bs_pack9(void *restrict out, const int16_t *restrict x, int n) {
    uint8_t *p = out;
    for (int i = 0; i < n; i += 8, x += 8, p += 9) {
#define V(j) ((uint64_t)(x[j] & 511) << (9 * (j)))
        uint64_t w = V(0) | V(1) | V(2) | V(3) | V(4) | V(5) | V(6) | V(7);
#undef V
        memcpy(p, &w, 8); p[8] = (uint8_t)((x[7] & 511) >> 1);
    }
}
// signed 37-bit values in the engine's order -> int64 rows of token k out of K
void bs_unpack37(int64_t *restrict y, const uint64_t *restrict in, int tiles, int K, int k) {
    for (int t = 0; t < tiles; t++) for (int b = 0; b < 16; b++) for (int m = 0; m < 16; m++) for (int j = 0; j < 4; j++) {
        size_t bit = 37UL * ((((size_t)(t * 16 + b) * 16 + m) * K + k) * 4 + j), w = bit >> 6, s = bit & 63;
        uint64_t v = in[w] >> s; if (s > 27) v |= in[w + 1] << (64 - s);
        y[t * 1024 + 64 * b + m + 16 * j] = (int64_t)(v << 27) >> 27;
    }
}
static uint32_t crc32z(const uint32_t *w, int n) {
    static uint32_t T[256]; if (!T[1]) for (uint32_t i = 0; i < 256; i++) { uint32_t c = i; for (int b = 0; b < 8; b++) c = c >> 1 ^ (c & 1 ? 0xedb88320u : 0); T[i] = c; }
    const uint8_t *p = (const uint8_t *)w; uint32_t c = ~0u; for (int i = 0; i < 4 * n; i++) c = c >> 8 ^ T[(c ^ p[i]) & 255]; return ~c;
}
// One job on a resident image whose descriptor and addresses are already in the registers.
//   cmd[8]  descriptor (cmd[1] = new job number is set here together with the CRC)
//   xbuf    x area in the write-combined buffer, xtmp: 27/8 KiB * K scratch in normal memory
//   ybuf    y area in the cacheable buffer (ycached = 1) or in the write-combined one (0)
//   t[5]    ns: prepare, launch, wait, fetch + unpack, total
// Returns 0, the engine's error code, or -1 on a host timeout (then the DMA may still be running: reset the board).
int64_t bs_run(volatile uint32_t *regs, uint32_t *cmd, uint32_t job, const int16_t *x, int nx, void *xbuf, void *xtmp,
               const void *ybuf, void *ytmp, int64_t *y, int tiles, int K, int ycached, uint64_t *t) {
    (void)regs; uint64_t a = now();
    size_t xb = (size_t)nx * 9 / 8, yb = (size_t)tiles * 4736 * K;
    bs_pack9(xtmp, x, nx); memcpy(xbuf, xtmp, xb);
    cmd[1] = job; cmd[7] = crc32z(cmd, 7);
    BARRIER(); uint64_t b = now();
    WR(36, cmd[1]); WR(60, cmd[7]); BARRIER(); WR(4, 2);
    uint64_t c = now(); uint32_t s; unsigned spin = 0;
    for (;;) { s = RD(8); if ((s & 15) == 10) break; if (s & 4) return RD(12); if ((++spin & 1023) == 0 && now() - c > 2000000000ULL) return -1; }
    BARRIER(); uint64_t d = now();
    if (ycached) { drop_lines(ybuf, yb); for (int k = 0; k < K; k++) bs_unpack37(y + (size_t)k * tiles * 1024, ybuf, tiles, K, k); }
    else { memcpy(ytmp, ybuf, yb); for (int k = 0; k < K; k++) bs_unpack37(y + (size_t)k * tiles * 1024, ytmp, tiles, K, k); }
    uint64_t e = now(); t[0] = b - a; t[1] = c - b; t[2] = d - c; t[3] = e - d; t[4] = e - a; return 0;
}
