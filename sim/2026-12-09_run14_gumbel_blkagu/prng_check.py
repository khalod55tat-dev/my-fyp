"""Run 14 E3: is the hardware PRNG good enough? Speck32/64 in counter mode (A3 §6.6 Gumbel mode, Run 14 [spec]).
(a) Statistics of u16 (= the x word) over 2^22 counters (tokens 0..15 x rows 0..262143, seed 0x0123456789abcdef): chi-square over the
    65 536 bins, bit balance, lag-1 correlation along rows and along tokens; the same for numpy's PCG64 as a baseline.
(b) End-to-end sampling test on real data: for 4 positions of work/run14/logits.npz (two highest-entropy, two median),
    N = 2 048 draws (token counter 0..2047) through the whole hardware path (Speck -> v32 -> segmented ROM seg6 (Run 14) -> GSCALE/GSH noise ->
    sat36 key on the screen y_int -> top-32 -> VU pick) at T = 1. Empirical token frequencies vs the exact softmax(z8/T):
    TV and a chi-square test over tokens with expected count >= 5; baseline = the same N with exact float64 Gumbel-max
    draws from numpy (pure sampling noise).
usage (repo root): python3 sim/2026-12-09_run14_gumbel_blkagu/prng_check.py -> prng_check.json (~7 min)"""
import sys, os, json, time, math, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
t0 = time.time(); SEED = 0x0123456789ABCDEF; rk = A.speck_round_keys(SEED); out = {}
def stats(U):                                   # U: (tokens, rows) uint16 values
    h = np.bincount(U.reshape(-1), minlength=65536); e = U.size / 65536
    chi = float(((h - e) ** 2 / e).sum()); z = (chi - 65535) / math.sqrt(2 * 65535)
    bits = [float(((U >> b) & 1).mean()) for b in range(16)]
    f = U.astype(np.float64) / 65536 - 0.5
    lr = float((f[:, 1:] * f[:, :-1]).mean() / f.var()); lt = float((f[1:] * f[:-1]).mean() / f.var())
    return dict(chi2=chi, chi2_z=z, bit_mean_min=min(bits), bit_mean_max=max(bits), lag1_rows=lr, lag1_tokens=lt)
rows = np.arange(1 << 18)
Us = np.stack([A.gn_u16(rk, t, rows) for t in range(16)]).astype(np.int64)
out["speck"] = stats(Us); out["pcg64"] = stats(np.random.default_rng(7).integers(0, 65536, Us.shape))
print(json.dumps(out), round(time.time() - t0), flush=True)
d = np.load(f"{ROOT}/work/run14/logits.npz"); Y, Z, C = d["y"], d["z8"], d["c"]
def ent(z): p = np.exp(z - z.max()); p /= p.sum(); return float(-(p * np.log(p + 1e-300)).sum()), p
E = np.array([ent(Z[p].astype(np.float64))[0] for p in range(len(Z))]); order = np.argsort(E)
pick = [int(order[-1]), int(order[-2]), int(order[len(order) // 2]), int(order[len(order) // 2 + 1])]
rom, _ = A.gn_lut_seg(A.GN_SEG_B, 11); N = 2048; T = 1.0; rng = np.random.default_rng(99); out["sampling"] = []
for p in pick:
    y = Y[p]; zf = Z[p]; _, P = ent(zf.astype(np.float64)); gs, gsh = A.gn_scale_csr(T, C[p])
    hw = np.zeros(len(y), np.int64); bl = np.zeros(len(y), np.int64); vrows = np.arange(len(y))
    for tok in range(N):
        g = rom[A.gn_seg_index(A.gn_v32(rk, tok, vrows))].astype(np.int64)
        key = A.gn_key(y, A.gn_noise(g, gs, gsh)); r = np.argpartition(-key, 32)[:32]
        hw[A.vu_gumbel_pick(zf[r], r, g[r], np.float32(1 / T))[0]] += 1
        bl[int(np.argmax(zf.astype(np.float64) / T - np.log(-np.log(rng.random(len(y))))))] += 1
    def gof(cn):
        m = P * N >= 5; e = P[m] * N; o = cn[m]
        chi = float(((o - e) ** 2 / e).sum() + ((cn[~m].sum() - P[~m].sum() * N) ** 2 / max(P[~m].sum() * N, 1e-9)))
        return dict(tv=float(0.5 * np.abs(cn / N - P).sum()), chi2=chi, dof=int(m.sum()))
    out["sampling"].append(dict(pos=p, entropy_nats=float(E[p]), hw=gof(hw), numpy_exact=gof(bl)))
    print(out["sampling"][-1], round(time.time() - t0), flush=True)
json.dump(out, open(f"{HERE}/prng_check.json", "w"), indent=1); print("done", round(time.time() - t0))
