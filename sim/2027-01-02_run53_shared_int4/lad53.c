/* Column choice for K tokens per pass with a free ladder, same rules as fast51.c (bins, one cut, left-over planes to the columns just below a step).
   step[i], inc[i]: a column whose bin is at least cut + step[i] gets inc[i] more 2-bit planes.  A5: steps 0 3 6 10, inc 1 1 1 1.  Hybrid: 4 bits first, inc 2 1 1. */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
void choose(const float *x, long R, long d, const int64_t *start, long P, const int64_t *bud, int ns, const int *step, const int *inc, float *xh, int8_t *pl) {
  const int nb = 24;
  #pragma omp parallel
  { int32_t *a = malloc(4 * d); uint8_t *bn = malloc(d);
    #pragma omp for schedule(dynamic, 8)
    for (long p = 0; p < P; p++) {
      memset(a, 0, 4 * d); int8_t *q = pl + p * d;
      for (long r = start[p]; r < start[p + 1]; r++) {
        const float *v = x + r * d; float *o = xh + r * d, mx = 0; for (long j = 0; j < d; j++) { float t = fabsf(v[j]); if (t > mx) mx = t; }
        float s = mx / 255; if (s == 0) s = 1e-8f;
        for (long j = 0; j < d; j++) { float t = nearbyintf(v[j] / s); if (t > 255) t = 255; if (t < -255) t = -255; o[j] = t * s; a[j] += abs((int)t); } }
      long H[64] = {0}; for (long j = 0; j < d; j++) { int v = a[j], b = 0; if (v) { int e = 31 - __builtin_clz(v); b = 2 * e + (e ? (v >> (e - 1)) & 1 : 1); if (b > nb - 1) b = nb - 1; H[b]++; } bn[j] = b; }
      long use = 0; int cut = nb; for (int c = nb - 1; c >= 1; c--) { long n = use; for (int i = 0; i < ns; i++) if (c + step[i] < nb) n += inc[i] * H[c + step[i]]; if (n > bud[p]) break; use = n; cut = c; }
      long left = bud[p] - use;
      for (long j = 0; j < d; j++) { int b = bn[j], rel = b - cut, n = 0, u = 0; for (int i = 0; i < ns; i++) { if (rel >= step[i]) n += inc[i]; if (rel == step[i] - 1) u = inc[i]; } if (u && b > 0 && left >= u) { n += u; left -= u; } q[j] = n; } }
    free(a); free(bn); } }
