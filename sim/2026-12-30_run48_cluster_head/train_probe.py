"""Probe vectors trained on calibration text: softmax over the tiles is fitted to the probability mass that the full head puts into every tile (soft-label cross-entropy, as the learned
cluster routing of arXiv 2404.11731, which uses the single nearest item as label). Start = least-squares probe; L-BFGS in a whitened input space; early stop on 6 calibration windows.
usage: python3 train_probe.py <lab> [penalty]  -> work/run48/ptr_<lab>.npy, train_probe.json"""
from quality import *
from scipy.optimize import minimize
if __name__ == "__main__":
    a = sys.argv[1]; lam = float(sys.argv[2]) if len(sys.argv) > 2 else 1e-3; t0 = time.time(); E, g = load(); Q.W.clear(); h = np.load(f"{W48}/h_cal.npy"); va = np.arange(4, len(h), 9); tr = np.setdiff1d(np.arange(len(h)), va)
    X = {n: (urms(h[i][:, 4:].reshape(-1, H)) * g).astype(F) for n, i in (("tr", tr), ("va", va))}; w0, o, st = fit_probe(a, E, g, X["tr"][::2]); Eo = E[o]; T = {}
    for n, x in X.items():
        q = f"{W48}/T_{a}_{n}.npy"
        if os.path.exists(q): T[n] = np.load(q); continue
        out = []
        for i in range(0, len(x), 512): z = x[i:i + 512] @ Eo.T; z -= z.max(1, keepdims=True); p = np.add.reduceat(np.exp(z), st, 1); out.append(p / p.sum(1, keepdims=True))
        T[n] = np.concatenate(out).astype(F); np.save(q, T[n])
    print("targets", T["tr"].shape, round(time.time() - t0), "s", flush=True); M = (X["tr"].T @ X["tr"]).astype(np.float64) / len(X["tr"]); ev, U = np.linalg.eigh(M); ev = np.maximum(ev, 0) + 3e-4 * ev.mean(); Wh = ((U / np.sqrt(ev)) @ U.T).astype(F); iW = ((U * np.sqrt(ev)) @ U.T).astype(F); Z = {n: x @ Wh for n, x in X.items()}; v0 = w0 @ iW; best = [1e9, v0, 0]; hist = []
    def loss(v, n, grad=True):
        s = Z[n] @ v.T; s -= s.max(1, keepdims=True); p = np.exp(s); Zs = p.sum(1, keepdims=True); p /= Zs; l = float(-(T[n] * (s - np.log(Zs))).sum() / len(s)); return (l, ((p - T[n]).T @ Z[n]) / len(s)) if grad else l
    def f(q): v = q.reshape(v0.shape).astype(F); l, G_ = loss(v, "tr"); d = v - v0; return l + lam / 2 * float((d * d).sum()), (G_ + lam * d).astype(np.float64).ravel()
    ent = {n: float(-(T[n] * np.log(np.maximum(T[n], 1e-30))).sum() / len(T[n])) for n in T}; k = [0]
    def cb(q):
        k[0] += 1
        if k[0] % 4: return
        v = q.reshape(v0.shape).astype(F); l = loss(v, "va", False) - ent["va"]; hist.append((k[0], l)); print(k[0], "held-out KL of the tile mass", round(l, 4), round(time.time() - t0), "s", flush=True)
        if l < best[0]: best[:] = [l, v.copy(), k[0]]
        elif k[0] - best[2] > 24: raise StopIteration
    print("start: train", loss(v0, "tr", False) - ent["tr"], "held out", loss(v0, "va", False) - ent["va"], flush=True)
    try: minimize(f, v0.astype(np.float64).ravel(), jac=True, method="L-BFGS-B", callback=cb, options=dict(maxiter=60, maxcor=12))
    except StopIteration: pass
    w = (best[1] @ Wh).astype(F); np.save(f"{W48}/ptr_{a}_{lam}.npy", w); p = f"{HERE}/train_probe.json"; old = json.load(open(p)) if os.path.exists(p) else {}; old[f"{a}|{lam}"] = dict(best=best[0], it=best[2], hist=hist, start=loss(v0, "va", False) - ent["va"]); json.dump(old, open(p, "w"))
