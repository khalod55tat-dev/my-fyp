// The ARM kernel of bs37_cpu.py for any matrix shape: same selection, same exact integer result, GCC auto-vectorised.
//   gcc -O3 -mcpu=native -fopenmp -shared -fPIC -o libbs_arm.so bs_arm.c
// w: one byte per weight, column after column (N x M). scale: M bytes per group of 128 columns. y: int64.
#include <omp.h>
#include <stdint.h>
#include <string.h>
#include <time.h>
static uint64_t now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC_RAW, &t); return t.tv_sec * 1000000000ULL + t.tv_nsec; }
static void choose(const int16_t *x, int N, int q, uint8_t *depth) {
    static const int gap[4] = {0, 3, 6, 10};
    int hist[16] = {0}, left = N * q / 20; int8_t score[8192];
    if (q == 4) { for (int i = 0; i < N; i++) depth[i] = x[i] ? 2 : 0; return; }
    for (int i = 0; i < N; i++) {
        unsigned a = x[i] < 0 ? -x[i] : x[i]; if (!a) { score[i] = -1; continue; }
        int e = 31 - __builtin_clz(a), b = 2 * e + (e ? (a >> (e - 1)) & 1 : 1); score[i] = b;
        for (int p = 0; p < 4 && gap[p] <= b; p++) hist[b - gap[p]]++;
    }
    int cut = 15; while (cut >= 0 && left >= hist[cut]) left -= hist[cut--];
    for (int i = 0; i < N; i++) {
        int d = 0;
        for (int p = 0; p < 4 && score[i] >= gap[p]; p++) { int s = score[i] - gap[p]; if (s > cut) d++; else if (s == cut && left > 0) { d++; left--; } }
        depth[i] = d;
    }
}
static void rows(const uint8_t *restrict w, const uint8_t *restrict sc, const int16_t *restrict x, const uint8_t *restrict depth, int N, int M, int q,
                 int64_t *restrict y, int lo, int hi) {
    int32_t acc[2048];
    for (int r = lo; r < hi; r++) y[r] = 0;
    for (int g = 0; g < N / 128; g++) {
        memset(acc + lo, 0, (hi - lo) * sizeof *acc);
        for (int j = g * 128; j < (g + 1) * 128; j++) {
            int a = x[j], d = depth[j]; if (!a || !d) continue;
            const uint8_t *v = w + (size_t)j * M;
            if (q == 4) { int t = a * 16;
#pragma omp simd
                for (int r = lo; r < hi; r++) acc[r] += ((int)v[r] - 8) * t;
            } else { int step = 1 << (8 - 2 * d), mask = 256 - step;
#pragma omp simd
                for (int r = lo; r < hi; r++) acc[r] += (2 * (v[r] & mask) + step - 256) * a;
            }
        }
#pragma omp simd
        for (int r = lo; r < hi; r++) y[r] += (int64_t)acc[r] * sc[g * M + r];
    }
}
uint64_t bs_arm(const uint8_t *w, const uint8_t *sc, const int16_t *x, int N, int M, int q, int threads, int64_t *y, uint8_t *depth) {
    uint64_t t = now(); choose(x, N, q, depth);
    if (threads == 1) rows(w, sc, x, depth, N, M, q, y, 0, M);
    else {
#pragma omp parallel for schedule(static) num_threads(threads)
        for (int c = 0; c < threads; c++) rows(w, sc, x, depth, N, M, q, y, c * M / threads, (c + 1) * M / threads);
    }
    return now() - t;
}
