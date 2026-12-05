import numpy as np
from bitsieve_model import abs8, lod_bin, budget_scan, tier
rng = np.random.default_rng(1)
d = 2048; N4, N24 = d // 8, d // 2          # budget: 2*N4 + (N24-N4) chunks per column-pair
budget = 2 * N4 + (N24 - N4)
def token(kind):
    x = rng.laplace(0, 1, d) if kind != "t3" else rng.standard_t(3, d)
    if kind == "outlier": x[rng.choice(d, 4, replace=False)] *= 60     # massive-activation channels
    q = np.clip(np.round(x / (np.abs(x).max() / 127)), -128, 127).astype(int)
    return q
rows = []
for kind in ("laplace", "t3", "outlier"):
    util, cap4, fixed_chunks = [], [], []
    for _ in range(200):
        q = token(kind); v = np.array([abs8(int(t)) for t in q])
        hist = np.bincount([lod_bin(int(t)) for t in v], minlength=15)
        t2, t1 = budget_scan(hist, N4, N24)
        k = np.array([tier(int(t), t1, t2) for t in v])
        ch = 2 * (k == 2).sum() + (k == 1).sum()
        assert (k == 2).sum() <= N4 and (k >= 1).sum() <= N24
        util.append(ch / budget)
        top = set(np.argsort(-v, kind="stable")[:N4]); cap4.append(len(top & set(np.where(k == 2)[0])) / N4)
        # fixed-threshold mode (calibrated once on laplace tokens: tau1=4, tau2=24)
        kf = np.array([tier(int(t), 4, 24) for t in v]); fixed_chunks.append((2 * (kf == 2).sum() + (kf == 1).sum()) / budget)
    rows.append((kind, np.mean(util), np.min(util), np.mean(cap4), np.mean(fixed_chunks), np.std(fixed_chunks), np.min(fixed_chunks), np.max(fixed_chunks)))
print(f"budget = {budget} chunks of {2*d} (b_eff target = {2*budget/d:.2f} bits/col)")
print("token kind | budget-mode util mean/min | top-N4 captured | fixed-tau bytes vs budget mean/std/min/max")
for r in rows: print(f"{r[0]:8s} | {r[1]:.3f} / {r[2]:.3f} | {r[3]:.3f} | {r[4]:.2f} / {r[5]:.2f} / {r[6]:.2f} / {r[7]:.2f}")
