"""Run 14 E2c: exact TV of the LUT Gumbel-max sampler over the FULL 151 936-row vocabulary (no Monte-Carlo).
tv_exact.py is exact but only on the top-64 rows (it cannot see the many tail rows, where the LUT's capped range matters).
Here the logits z/T of a real position are put on the LUT grid (step 2^-11; the LUT values g_a are multiples of 2^-11), so
  S(t) = sum_j log F(t - z_j)   (F = P(g < d) + 1/2 P(g = d): random tie-break, discrete LUT noise)
is ONE convolution (FFT) of the z histogram with log F, and every row's win probability is
  P(i) = 2^-ubits * sum_a exp(S(z_i + g_a) - log F(g_a))          (the self term removed)
exactly, for every row at once (rows in the same grid bin are equal). Reference: softmax of the same gridded logits
(= the exact continuous Gumbel-max distribution). Reported: TV(P, softmax), sum P (should be 1), for the flat ROMs u12 / u16 (A3 as written after Run 13) and the Run-14 segmented ROMs seg6 / seg8 / seg10,
T = 1.0 / 0.7, 16 positions of work/run14/logits.npz [meas, real logits; gridding error <= 2^-12 per logit, same for both].
usage (repo root): TS=1.0 python3 .../tv_full.py & TS=0.7 python3 .../tv_full.py  -> tv_full_T1.0.json, tv_full_T0.7.json (~20 min)"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
t0 = time.time(); Z = np.load(f"{ROOT}/work/run14/logits.npz")["z8"]; F = 11; h = 2.0 ** -F; out = {}
def design(name):
    """(levels int, probabilities) of a noise ROM design: 'u<b>' flat ROM of 2^b equiprobable entries (Run 13 / A3 as
    written: u16), 'seg<b>' the Run-14 segmented ROM (32 segments x 2^b)."""
    if name.startswith("u"): ub = int(name[1:]); l = A.gn_lut(ub, F).astype(np.int64); return l, np.full(len(l), 1.0 / len(l))
    rom, pr = A.gn_lut_seg(int(name[3:]), F); m = pr > 0; return rom[m].astype(np.int64), pr[m]
def tv_one(z, name):
    lut, wts = design(name)                                                      # integer grid units
    zi = np.rint(z / h).astype(np.int64); zi -= zi.max()                         # max logit at 0
    lo = zi.min(); zc = np.bincount(zi - lo)                                     # histogram, index k <-> z = lo + k
    gmin, gmax = int(lut.min()), int(lut.max())
    cnt = np.bincount(lut - gmin, weights=wts, minlength=gmax - gmin + 1)
    cum = np.cumsum(cnt)                                                         # P(g <= gmin + m)
    Fd = cum - 0.5 * cnt                                                     # P(g < d) + 1/2 P(g = d), d = gmin + m
    logF = np.log(np.maximum(Fd, 1e-300)); FLOOR = -60.0
    # logF over d in [gmin - 1, gmax + 1]: below gmin -> FLOOR (F = 0), above gmax -> 0
    L = np.concatenate([[FLOOR], np.maximum(logF, FLOOR), [0.0]]); d0 = gmin - 1
    # S(t) for t = z_k + g_a, with z_k in [lo, 0], g_a in [gmin, gmax] -> t in [lo + gmin, gmax]
    # S(t) = sum_j zc[j] * logF(t - zj): d = t - zj ranges; values d > gmax+1 -> 0, d < gmin-1 -> FLOOR
    tmin, tmax = lo + gmin, gmax; nt = tmax - tmin + 1
    # direct-convolution form: S[t] = sum_k zc[k] * Lext(t - (lo + k)); build Lext over d in [tmin - 0, tmax - lo]
    dmin, dmax = tmin - 0, tmax - lo
    Lx = np.zeros(dmax - dmin + 1); dd = np.arange(dmin, dmax + 1)
    Lx[dd < d0] = FLOOR; inr = (dd >= d0) & (dd <= gmax + 1); Lx[inr] = L[dd[inr] - d0]
    # S[t] = sum_k zc[k] * Lx[t - lo - k - dmin]  -> full convolution of zc with Lx, offset
    n = len(zc) + len(Lx) - 1; nf = 1 << int(np.ceil(np.log2(n)))
    conv = np.fft.irfft(np.fft.rfft(zc.astype(np.float64), nf) * np.fft.rfft(Lx, nf), nf)[:n]
    # conv[m] = sum_k zc[k] * Lx[m - k]; we need m - k = t - lo - k - dmin -> m = t - lo - dmin
    S = lambda t: conv[t - lo - dmin]
    ks = np.nonzero(zc)[0]; zk = lo + ks; P = np.zeros(len(ks))
    gL = L[lut - d0]                                                             # log F(g_a) for the self term
    ch = max(64, (1 << 24) // len(lut))                                        # rows per chunk (keeps RAM < 1 GB)
    for a in range(0, len(ks), ch):
        tt = zk[a:a + ch, None] + lut[None, :]
        P[a:a + ch] = np.exp(S(tt) - gL[None, :]) @ wts
    q = np.exp(zk.astype(np.float64) * h); q = q / (q * zc[ks]).sum()
    return float(0.5 * (zc[ks] * np.abs(P - q)).sum()), float((zc[ks] * P).sum())
def _ent(z): q = np.exp(z - z.max()); q /= q.sum(); return float(-(q * np.log(q + 1e-300)).sum())
ENT = {p: _ent(Z[p].astype(np.float64)) for p in range(0, len(Z), 16)}           # entropy at T = 1 (nats)
TS = [float(v) for v in os.environ.get("TS", "1.0,0.7").split(",")]
DES = os.environ.get("DES", "u12,u16,seg6,seg8,seg10").split(",")
for T in TS:
    for ub in DES:
        r = [tv_one(Z[p].astype(np.float64) / T, ub) for p in range(0, len(Z), 16)]
        out[f"{ub} T{T}"] = dict(tv_mean=float(np.mean([a for a, b in r])), tv_max=float(np.max([a for a, b in r])),
                                 psum_min=float(min(b for a, b in r)), psum_max=float(max(b for a, b in r)), n=len(r),
                                 tv=[a for a, b in r], entropy=[ENT[p] for p in range(0, len(Z), 16)])
        print(ub, T, out[f"{ub} T{T}"], round(time.time() - t0), flush=True)
json.dump(out, open(f"{HERE}/tv_full_T{TS[0]}.json", "w"), indent=1)
