import numpy as np
from bitsieve_model import abs8, lod_bin, budget_scan, budget_scan2, tier, TierEncoder
rng = np.random.default_rng(1)
d = 2048; N4, N24 = d // 8, d // 2; budget = 2 * N4 + (N24 - N4)
def token(kind):
    x = rng.laplace(0, 1, d) if kind != "t3" else rng.standard_t(3, d)
    if kind == "outlier": x[rng.choice(d, 4, replace=False)] *= 60
    return np.clip(np.round(x / (np.abs(x).max() / 127)), -128, 127).astype(int)
print(f"d={d}, budget={budget} chunks of {2*d}  (target b_eff={2*budget/d:.2f} bits/col)")
print("kind     | v1 util mean/min | v2 util mean/min | v2 top-N4 capture | v2 4b-set min|x| / exact min|x|")
for kind in ("laplace", "t3", "outlier"):
    u1, u2, cap, rat = [], [], [], []
    for _ in range(200):
        q = token(kind); v = np.array([abs8(int(t)) for t in q]); bins = [lod_bin(int(t)) for t in v]
        hist = np.bincount(bins, minlength=15)
        t2, t1 = budget_scan(hist, N4, N24); k1 = np.array([tier(int(t), t1, t2) for t in v])
        u1.append((2 * (k1 == 2).sum() + (k1 == 1).sum()) / budget)
        enc = TierEncoder(*budget_scan2(hist, N4, N24)); k = np.array([enc.step(b) for b in bins])
        assert (k == 2).sum() <= N4 and (k >= 1).sum() <= N24
        u2.append((2 * (k == 2).sum() + (k == 1).sum()) / budget)
        top = np.argsort(-v, kind="stable")[:N4]; cap.append(len(set(top) & set(np.where(k == 2)[0])) / N4)
        rat.append(v[k == 2].min() / max(1, v[top].min()))
    print(f"{kind:8s} | {np.mean(u1):.3f} / {np.min(u1):.3f}    | {np.mean(u2):.3f} / {np.min(u2):.3f}    | {np.mean(cap):.3f}             | {np.mean(rat):.2f}")
