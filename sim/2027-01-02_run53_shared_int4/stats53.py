"""Tables from work/run53/q0*.npz and q1*.npz (24 windows): mean KL, 90 % range from resampling whole windows, paired ratios, and the budget at which the steered format reaches the KL of a fixed one.
usage: python3 stats53.py  -> stats53.json, stats53.txt"""
import glob, json, os, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); W = f"{H}/../../work/run53"; P = {}; names = {}; bits = {}
for p in (0, 1):
    for q in sorted(glob.glob(f"{W}/q{p}*.npz")):
        z = np.load(q); nm = [str(s) for s in z["names"]]; names[p] = nm
        for v in z.files:
            if v != "names": P.setdefault(v, {})[p] = z[v].reshape(4, len(nm), -1).mean(2)
for q in glob.glob(f"{H}/bits_q*.json"):
    for v, b in json.load(open(q)).items():
        if b: bits.setdefault(v, []).append(b)
V = [v for v in P if len(P[v]) == 2]; P = {v: np.concatenate([P[v][0], P[v][1]], 1) for v in V}; nm = names[0] + names[1]; kind = np.array([s.rstrip("0123456789") for s in nm]); ks = ["wiki", "code", "notes"]; r = np.random.default_rng(53)
idx = np.concatenate([r.choice(np.flatnonzero(kind == k), (10000, int((kind == k).sum()))) for k in ks], 1); ci = lambda f: [float(x) for x in np.percentile(f, [5, 95])]; n = len(nm) * 495
out = dict(windows=len(nm), predictions=n, formats={}, ratios={}); L = [f"{len(nm)} windows, {n} predictions; word 0 of every window exact in every format", "format   KL (90 % range)           wiki    code    notes   same top word  perplexity"]
for v in V:
    kl, t1, ac, nl = P[v]; o = out["formats"][v] = dict(bits=float(np.mean(bits[v])) if v in bits else {"i4": 4, "d4": 4, "d3": 3}.get(v), kl=float(kl.mean()), kl_ci=ci(kl[idx].mean(1)), kinds={k: float(kl[kind == k].mean()) for k in ks}, top1=float(t1.mean()), ppl=float(np.exp(nl.mean())))
    L.append(f"{v:7s}  {o['kl']:.4f} ({o['kl_ci'][0]:.4f} to {o['kl_ci'][1]:.4f})  " + "  ".join(f"{o['kinds'][k]:.4f}" for k in ks) + f"   {100 * o['top1']:.1f} %   {o['ppl']:.2f}   bits {o['bits'] or 0:.2f}")
for a, b in (("d4", "i4"), ("s4:3.7", "o4:3.7"), ("s4:3.7", "d4"), ("s2:3.4", "d4"), ("y4:3.0", "d4"), ("y4:3.0", "s4:3.7"), ("s4:3.0", "d3"), ("s4:3.4", "d3"), ("s4:3.4", "i4"), ("s4:4.0", "i4"), ("s4:4.0", "d4"), ("m4:3.4", "d3"), ("m4:3.4", "s4:3.4"), ("s2:3.0", "d3"), ("s2:3.4", "d4"), ("x4:3.0", "d3"), ("x4:3.0", "s4:3.0"), ("x4:2.6", "d3"), ("x4:2.6", "s4:3.0"), ("x2:2.6", "d3"), ("x2:2.6", "s2:3.0"), ("x1:2.6", "d3"), ("x1:2.6", "x2:2.6"), ("w4:3.0", "d3"), ("w4:3.0", "m4:3.4"), ("y4:3.4", "i4"), ("y4:3.4", "d4")):
    if a in P and b in P: x, y = P[a][0], P[b][0]; o = out["ratios"][f"{a} / {b}"] = dict(ratio=float(x.mean() / y.mean()), ci=ci(x[idx].mean(1) / y[idx].mean(1)), lower=int((x < y).sum())); L.append(f"KL {a} / {b}: {o['ratio']:.3f} ({o['ci'][0]:.3f} to {o['ci'][1]:.3f}), lower in {o['lower']} of {len(nm)} windows")
for K in (4, 2):
    c = sorted((float(v.split(":")[1]), P[v][0]) for v in V if v.startswith(f"s{K}:"))
    if len(c) > 1:
        for f in ("d3", "d4", "i4"):
            if f not in P: continue
            def at(i):
                b = [q for q, _ in c]; y = [np.log(p[i].mean(-1)) for _, p in c]; t = np.log(P[f][0][i].mean(-1)); g = [(b[j] + (t - y[j]) * (b[j + 1] - b[j]) / (y[j + 1] - y[j])) for j in range(len(b) - 1)]; u = g[0]
                for j in range(1, len(g)): u = np.where(t < y[j], g[j], u)
                return u
            e = at(idx); o = float(at(np.arange(len(nm)))); rng = (c[0][0], c[-1][0]); out.setdefault("equal", {})[f"K{K} = {f}"] = dict(bits=o, ci=ci(e), inside=bool(rng[0] <= o <= rng[1])); L.append(f"steered K = {K} has the KL of {f} at {o:.2f} b/w ({ci(e)[0]:.2f} to {ci(e)[1]:.2f})" + ("" if rng[0] <= o <= rng[1] else "  (outside the measured budgets)"))
open(f"{H}/stats53.txt", "w").write("\n".join(L) + "\n"); json.dump(out, open(f"{H}/stats53.json", "w"), indent=1); print("\n".join(L))
