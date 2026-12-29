"""Summary over all 13 held-out windows (5 of the A5 study + 8 new ones) -> summary.json. Every window counts the same; ratio = geometric mean against the A5 codes.
usage: python3 summary.py"""
import json, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); J = lambda f: json.load(open(f"{H}/{f}")); a, b, c = J("kl_order.json"), J("kl_code.json"), J("kl_more.json")
W5, W8 = ["wiki0", "wiki1", "wiki2", "code0", "tech0"], ["wiki0", "wiki1", "wiki2", "wiki3", "code0", "code1", "tech0", "tech1"]
def v(n): r = (a if n in a else b)[n]; return np.array([r[w]["kl"] for w in W5] + [c[n][w]["kl"] for w in W8])
raw = v("raw:3.5:4"); o = {}
for k, n in (("raw", "raw:3.5:4"), ("scale", "scale:3.5:4"), ("code", "code:3.5:4"), ("code34", "code:3.4:4")):
    x = v(n); r = np.log(x / raw); o[k] = float(x.mean()); o[k + "_ratio"] = float(np.exp(r.mean())); o[k + "_better"] = int((x < raw).sum())
    print(f"{n:12s} mean KL {x.mean():.4f}  ratio {np.exp(r.mean()):.3f} (+- {r.std(ddof=1) / 13 ** .5:.3f})  better in {(x < raw).sum()} of 13 | wiki {np.exp(r[[0, 1, 2, 5, 6, 7, 8]].mean()):.3f} code {np.exp(r[[3, 9, 10]].mean()):.3f} notes {np.exp(r[[4, 11, 12]].mean()):.3f}")
for x, y in (("code:2.6:1", "raw:2.7:1"), ("code:3.1:2", "raw:3.2:2")): r = np.log([b[x][w]["kl"] / b[y][w]["kl"] for w in W5]); o[x + "_ratio"] = float(np.exp(r.mean())); print(x, "against", y, f"ratio {np.exp(r.mean()):.3f} (5 windows)")
x, y = v("code:3.5:4"), v("scale:3.5:4"); print("codes against scales only", round(float(np.exp(np.log(x / y).mean())), 3), "better in", int((x < y).sum()))
json.dump(o, open(f"{H}/summary.json", "w"), indent=1)
