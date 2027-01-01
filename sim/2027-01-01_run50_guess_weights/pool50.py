"""Both halves of the real answers together (3 582 output tokens): KL per token, paired ratio to one token per pass, block bootstrap (blocks of 32 tokens).
Reads work/run50/<g|s><K>.npz of kl50.py. -> summary50.json"""
from flow50 import *
from math import log
if __name__ == "__main__":
    D = {}; C = {}; S = {}; rng = np.random.default_rng(0)
    for h, hn in (("g", "greedy"), ("s", "sampled")):
        recs = [r for r in GEN if r["mode"] == hn]; f = Flow(recs, 4)
        for K in (1, 4):
            for q in (f"{W50}/{h}{K}.npz", f"{W50}/{h}{K}b.npz"):
                if os.path.exists(q): z = np.load(q); D.update({(h, n): z[n] for n in z.files if n != "k"})
        C[h] = f.cl[np.flatnonzero(f.used)]                              # output tokens come in the same order for K = 1 and K = 4
    ref = "one26"; out = {}; names = [n for h, n in D if h == "g"]; names += [n for h, n in D if h == "s" and n not in names]
    for n in names:
        row = {}
        for tag, hs in (("greedy", "g"), ("sampled", "s"), ("both", "gs")):
            if any((h, n) not in D for h in hs): continue
            v = np.concatenate([D[h, n][0] for h in hs]); r = np.concatenate([D[h, ref][0] for h in hs]); t = np.concatenate([D[h, n][1] for h in hs]); c = np.concatenate([C[h] for h in hs]); m = len(v) // 32; B = []
            for _ in range(1000): i = (rng.integers(0, m, m)[:, None] * 32 + np.arange(32)).ravel(); B.append(v[i].mean() / r[i].mean())
            row[tag] = dict(kl=float(v.mean()), ratio=float(v.mean() / r.mean()), sd=float(np.std(B)), changed=int((1 - t).sum()), n=len(v), by_match=[float(v[c == q].mean()) for q in range(-1, 5)], n_match=[int((c == q).sum()) for q in range(-1, 5)])
        out[n] = row;  print(f"{n:8s}", " | ".join(f"{k}: KL {q['kl']:.4f} x{q['ratio']:.3f} +-{q['sd']:.3f} top word changed {q['changed']}/{q['n']}" for k, q in row.items()), "| by match none/1/2/3-4/5-8/9+", [round(x, 3) for x in list(row.values())[-1]["by_match"]])
    for a, b in (("w30", "base30"), ("m30", "base30"), ("s30", "base30"), ("w30", "m30"), ("s30", "today"), ("s30", "base"), ("w30", "s30")):       # paired: same tokens
        if all((h, n) in D for h in "gs" for n in (a, b)):
            x, y = (np.concatenate([D[h, n][0] for h in "gs"]) for n in (a, b)); m = len(x) // 32; B = [(lambda i: x[i].mean() / y[i].mean())((rng.integers(0, m, m)[:, None] * 32 + np.arange(32)).ravel()) for _ in range(2000)]; out[f"{a}/{b}"] = dict(ratio=float(x.mean() / y.mean()), sd=float(np.std(B)), p_better=float(np.mean(np.array(B) < 1))); print(f"{a} / {b}: KL x{x.mean() / y.mean():.3f} +- {np.std(B):.3f}, lower in {100 * np.mean(np.array(B) < 1):.0f} % of the resamples")
    json.dump(out, open(f"{HERE}/summary50.json", "w"), indent=0)
