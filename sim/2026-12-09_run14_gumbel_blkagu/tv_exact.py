"""Run 14 E2b: exact total-variation distance of the LUT Gumbel-max sampler (no Monte-Carlo).
The coupling metric of gnu_quality.py is only an upper bound (a draw can change token in a near-tie even when the
marginal distribution is unchanged). Here the exact output distribution of argmax_i(z_i/T + g(idx_i)) with idx uniform
over 2^ubits levels and g = the hardware LUT value (lut/2^F) is computed by summing over the levels of the winner:
  P(i) = 2^-ubits * sum_a prod_{j != i} F_j(z_i/T + g_a - z_j/T),  F_j = P(g < .) (j < i) or P(g <= .) (j > i; ties -> lower row)
and compared with the exact softmax. Exact over a sub-vocabulary: the top-M rows by refined logit z8 of a real position
(M = 64; renormalised), 16 positions (every 16th of work/run14/logits.npz), T = 1.0 and 0.7 [meas, real logits].
usage (repo root): python3 sim/2026-12-09_run14_gumbel_blkagu/tv_exact.py -> tv_exact.json (~6 min)"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
t0 = time.time(); Z = np.load(f"{ROOT}/work/run14/logits.npz")["z8"]; M = 64; out = {}
def dist(z, g):
    gs = np.sort(g); N = len(g); P = np.zeros(len(z))
    for i in range(len(z)):
        lp = np.zeros(N)
        for j in range(len(z)):
            if j == i: continue
            t = z[i] + g - z[j]
            c = np.searchsorted(gs, t, side="left" if j < i else "right") / N
            with np.errstate(divide="ignore"): lp += np.log(c)
        P[i] = np.exp(lp).mean()
    return P
for ub in (8, 12, 16):
    lut = A.gn_lut(ub, 11).astype(np.float64) * 2.0 ** -11
    for T in (1.0, 0.7):
        tv = []
        for p in range(0, len(Z), 16):
            z = np.sort(Z[p].astype(np.float64))[::-1][:M] / T
            q = np.exp(z - z.max()); q /= q.sum(); P = dist(z, lut)
            tv.append(float(0.5 * np.abs(P - q).sum()) + 0 * float(abs(P.sum() - 1)))
        out[f"u{ub} T{T}"] = dict(tv_mean=float(np.mean(tv)), tv_max=float(np.max(tv)), n=len(tv))
        print(ub, T, out[f"u{ub} T{T}"], round(time.time() - t0), flush=True)
json.dump(out, open(f"{HERE}/tv_exact.json", "w"), indent=1)
