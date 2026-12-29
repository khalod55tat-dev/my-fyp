"""Output error of every matrix (relative squared error of y, 24 held-out tokens = 6 fetch groups of 4) for each column order, same bytes.
usage: python3 proxy47.py -> proxy47.json"""
from common47 import *
KINDS = ("raw", "rand", "heat", "norm", "normheat", "heatfree")
if __name__ == "__main__":
    Q.load(f"{ROOT}/models/qwen3-0.6b"); A = np.load(f"{WK}/acts.npz"); O = {k: orders(k) for k in KINDS}; out = {}; t0 = time.time()
    for l in range(0, NL, 3):
        for g in GR:
            k = f"{l}.{g}"; xi = A[k].astype(np.int64); w = Q.W[k]; y = xi.astype(F) @ w; e0 = (y * y).sum(1)
            for B in (3.0, 3.5):
                for kind in KINDS:
                    p = O[kind][k]; xp = xi[:, p]; q, s = quant_prefix_hw(w[p]); a = np.abs(xp).reshape(-1, 4, len(p)).sum(1); b = np.repeat(ladder_hw(a, B, 22)[0], 4, 0)
                    yh = sum((xp * (b == c)).astype(F) @ dec_prefix(q, s, c) for c in BITS); out[f"{k}|{kind}|{B}"] = float((((yh - y) ** 2).sum(1) / e0).mean())
        print(l, round(time.time() - t0), flush=True)
    json.dump(out, open(f"{HERE}/proxy47.json", "w"), indent=0)
    for B in (3.0, 3.5):
        for g in GR:
            r = {kind: np.exp(np.mean([np.log(out[f"{l}.{g}|{kind}|{B}"]) for l in range(0, NL, 3)])) for kind in KINDS}; print(B, g, " ".join(f"{k} {v:.4f} ({v / r['raw'] - 1:+.1%})" for k, v in r.items()))
