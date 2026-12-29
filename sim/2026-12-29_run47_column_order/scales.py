"""Read-aware scales. Today a (row, 128-column group) scale is max|w| / 128, so nothing is ever clipped. But the ladder reads most columns at 2 to 6 bits, where
a smaller step helps more than a few clipped weights hurt. For every (row, group) pick the clip factor a in ALPHA with the least expected output error
  sum_j sum_p m[p][j] (w_ij - w_ij decoded from p planes with step a * max / 128)^2,   m = read mix from readmix.py (calibration text).
Same bytes, same bit planes, same s8 x S_i format, same hardware: only the numbers stored offline change."""
from common47 import *
ALPHA = (1.0, .92, .85, .78, .71, .64, .57, .5)
_m = {}
def mix(k, K):
    if not _m: z = np.load(f"{W47}/readmix.npz"); _m.update({q: z[q] for q in z.files})
    return _m[f"{k}|{K}"]
def hwstep(s):
    """target steps (ng, 1, dout) -> steps in the A3 scale format s8 (8 b per row and group) x S_i (fp16 per row)"""
    s = s[:, 0].astype(np.float64); m = s.max(0); m[m == 0] = 1e-8; S = (m / 255).astype(np.float16); S[S == 0] = np.float16(6e-8)
    return (S.astype(np.float64)[None] * np.clip(np.round(s / S.astype(np.float64)[None]), 1, 255)).astype(F)[:, None]
def code(w, st):
    din, dout = w.shape; return np.clip(np.floor(w.reshape(din // G, G, dout) / st), -128, 127).astype(np.int8).reshape(din, dout), st
def base_step(w):
    s = np.abs(w.reshape(w.shape[0] // G, G, w.shape[1])).max(1, keepdims=True) / 128; s[s == 0] = 1e-8; return s
def fixed(w, a): return code(w, hwstep(base_step(w) * a))
def readaware(w, m, ret=False):
    din, dout = w.shape; ng = din // G; wg = w.reshape(ng, G, dout); s0 = base_step(w); M = m.reshape(4, ng, G, 1).astype(F); best = np.full((ng, dout), np.inf, F); ba = np.ones((ng, dout), F)
    for a in ALPHA:
        s = s0 * F(a); r = wg / s; q = np.clip(np.floor(r), -128, 127); e = 0
        for p in range(4): k = 2.0 ** (6 - 2 * p); d = r - (np.floor(q / F(k)) + F(.5)) * F(k); e = e + (d * d * M[p]).sum(1)
        e = e * s[:, 0] ** 2; u = e < best; best[u] = e[u]; ba[u] = a
    o = code(w, hwstep(s0 * ba[:, None])); return (*o, ba) if ret else o
