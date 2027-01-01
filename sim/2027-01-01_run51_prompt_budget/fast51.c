/* Column choice and activation rounding of flow50.fetch (rule "sum"), same numbers, about 20 times faster than numpy.
   x: R x d floats; grp: pass of each row; bud: planes per pass; out: xh (rounded x), pl (planes per pass and column) */
#include <math.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
static const int ST[4] = {0, 3, 6, 10};
void choose(const float *x, long R, long d, const int64_t *grp, const int64_t *sh, long P, const int64_t *bud, int nb, float *xh, int8_t *pl) {
  #pragma omp parallel
  { int32_t *a = malloc(4 * d); uint8_t *bn = malloc(d);
    #pragma omp for schedule(dynamic, 8)
    for (long p = 0; p < P; p++) {
      long lo = 0, hi = R; while (lo < hi) { long m = (lo + hi) / 2; if (grp[m] < p) lo = m + 1; else hi = m; }
      memset(a, 0, 4 * d); int8_t *q = pl + p * d;
      for (long r = lo; r < R && grp[r] == p; r++) {
        const float *v = x + r * d; float *o = xh + r * d, mx = 0; for (long j = 0; j < d; j++) { float t = fabsf(v[j]); if (t > mx) mx = t; }
        float s = mx / 255; if (s == 0) s = 1e-8f; int k = sh ? sh[r] : 0;
        for (long j = 0; j < d; j++) { float t = nearbyintf(v[j] / s); if (t > 255) t = 255; if (t < -255) t = -255; o[j] = t * s; a[j] += abs((int)t) >> k; } }
      long H[64] = {0}; for (long j = 0; j < d; j++) { int v = a[j], b = 0; if (v) { int e = 31 - __builtin_clz(v); b = 2 * e + (e ? (v >> (e - 1)) & 1 : 1); if (b > nb - 1) b = nb - 1; H[b]++; } bn[j] = b; }
      long use = 0, left = bud[p]; int cut = nb; for (int c = nb - 1; c >= 1; c--) { long n = use; for (int i = 0; i < 4; i++) if (c + ST[i] < nb) n += H[c + ST[i]]; if (n > bud[p]) break; use = n; cut = c; } left -= use;
      for (long j = 0; j < d; j++) { int b = bn[j], rel = b - cut, n = 0, u = 0; for (int i = 0; i < 4; i++) { n += rel >= ST[i]; u |= rel == ST[i] - 1; } if (u && b > 0 && left > 0) { n++; left--; } q[j] = n; } }
    free(a); free(bn); } }
void mask(const float *xh, const int8_t *pl, const int64_t *grp, long R, long d, int n, float *out) {
  #pragma omp parallel for
  for (long r = 0; r < R; r++) { const int8_t *q = pl + grp[r] * d; for (long j = 0; j < d; j++) out[r * d + j] = q[j] == n ? xh[r * d + j] : 0.0f; } }
