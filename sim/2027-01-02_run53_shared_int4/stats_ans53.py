"""Paired comparison on the 16 real answers: KL per word, ratio to fixed 4 bits, 90 % range from resampling blocks of 32 words. usage: python3 stats_ans53.py -> stats_ans53.json/.txt"""
import json, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); W = f"{H}/../../work/run53"; Z = {f: np.load(f"{W}/ans_{f}.npz") for f in ("d4", "steer+0.3", "steer", "mix", "d3") if os.path.exists(f"{W}/ans_{f}.npz")}; r = np.random.default_rng(1); b = Z["d4"]["kl"]; m = len(b) // 32; out = {}; L = []
ix = [(r.integers(0, m, m)[:, None] * 32 + np.arange(32)).ravel() for _ in range(4000)]
for f, z in Z.items():
    x = z["kl"]; q = [x[i].mean() / b[i].mean() for i in ix]; a = np.array([x[z["seq"] == s].mean() / b[z["seq"] == s].mean() for s in range(16)]); out[f] = dict(kl=float(x.mean()), changed=int((z["same"] == 0).sum()), n=len(x), ratio=float(x.mean() / b.mean()), ci=[float(v) for v in np.percentile(q, [5, 95])], lower_answers=int((a < 1).sum()))
    o = out[f]; L.append(f"{f:10s} KL per word {o['kl']:.4f}, other top word {o['changed']} of {o['n']}, KL / fixed 4 bits {o['ratio']:.2f} ({o['ci'][0]:.2f} to {o['ci'][1]:.2f}), lower in {o['lower_answers']} of 16 answers")
open(f"{H}/stats_ans53.txt", "w").write("\n".join(L) + "\n"); json.dump(out, open(f"{H}/stats_ans53.json", "w"), indent=1); print("\n".join(L))
