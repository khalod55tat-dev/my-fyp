"""Output error of every third layer's matrices with fixed clip factors and with read-aware scales, same column choice and bytes (24 held-out tokens).
usage: python3 proxy_s.py -> proxy_s.json, proxy_s.log"""
from scales import *
if __name__ == "__main__":
    Q.load(f"{ROOT}/models/qwen3-0.6b"); A = np.load(f"{WK}/acts.npz"); out = {}; al = {}
    for l in range(0, NL, 3):
        for g in GR:
            k = f"{l}.{g}"; xi = A[k].astype(np.int64); w = Q.W[k]; y = xi.astype(F) @ w; e0 = (y * y).sum(1)
            for K, B in ((1, 2.7), (4, 3.5)):
                a = np.abs(xi).reshape(-1, K, xi.shape[1]).sum(1); b = np.repeat(ladder_hw(a, B, 22)[0], K, 0)
                def err(q, s): return float((((sum((xi * (b == c)).astype(F) @ dec_prefix(q, s, c) for c in BITS) - y) ** 2).sum(1) / e0).mean())
                out[f"{k}|{K}|today"] = err(*quant_prefix_hw(w))
                for a_ in (.85, .7, .6): out[f"{k}|{K}|{a_}"] = err(*fixed(w, a_))
                q, s, ba = readaware(w, mix(k, K), True); out[f"{k}|{K}|read"] = err(q, s); al[f"{k}|{K}"] = float(ba.mean())
        print("layer", l, flush=True)
    json.dump(dict(err=out, alpha=al), open(f"{HERE}/proxy_s.json", "w"), indent=0)
    for K in (1, 4):
        for g in GR:
            r = {n: np.exp(np.mean([np.log(out[f"{l}.{g}|{K}|{n}"]) for l in range(0, NL, 3)])) for n in ("today", "0.85", "0.7", "0.6", "read")}
            print(f"K {K} {g:4s}", " ".join(f"{n} {v:.4f} ({v / r['today'] - 1:+.1%})" for n, v in r.items()), "| mean clip factor", round(np.mean([al[f"{l}.{g}|{K}"] for l in range(0, NL, 3)]), 2))
