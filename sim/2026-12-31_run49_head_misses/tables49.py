"""Per position and tile, on held-out text: probe score S, best word logit M and probability mass P of every tile (float probes; the hardware formats come in quality49.py).
Every rule for choosing tiles can then be replayed in seconds (rules49.py).   -> work/run49/tab_<set>_<head>.npz
heads: old = Run 48 (clusters and probes from cal1) | refit = same clusters, probes fitted on cal1 + cal2 | new = clusters and probes from cal1 + cal2 | two = new, two probe rows per tile | chat = new clusters, probes fitted on cal1 + cal2 + cal3 (answers of short chats, weight 4)
sets : big (40 new windows, groups of 4 positions) | gen (16 real outputs) | q (13 windows of Run 48, engine-quantised hidden states)
usage: python3 tables49.py cluster | <head> ..."""
import os, sys
HERE49 = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(f"{HERE49}/../2026-12-30_run48_cluster_head"))
from common48 import *
import cluster as CL
W49 = f"{ROOT}/work/run49"
def cal(which, step=1, off=4): return np.concatenate([np.load(f"{W49}/h_{c}.npy")[:, off::step].reshape(-1, H) for c in which])
def metric(E, g, u): M = (u.T @ u).astype(np.float64) / len(u); w, U = np.linalg.eigh(M * g[:, None] * g[None]); return (U * np.sqrt(np.maximum(w, 0))).astype(F)
def halves(X, lab, seed=49):
    """every tile split into two equal halves along its widest direction: labels 0 .. 2C - 1"""
    out = np.empty(len(lab), np.int64)
    for c in range(lab.max() + 1): i = np.flatnonzero(lab == c); y = X[i] - X[i].mean(0); v = y[np.argmax((y * y).sum(1))]; [v := (y @ v) @ y for _ in range(4)]; o = np.argsort(y @ v); out[i[o]] = 2 * c + (np.arange(len(i)) >= len(i) / 2)
    return out
def fit(lab, E, U, lam=.1):
    """Run-48 probe: tile mean + least-squares correction towards the tile's largest logit"""
    o = np.argsort(lab, kind="stable"); n = np.bincount(lab); st = np.cumsum(n) - n; Eo = E[o]; c = np.add.reduceat(Eo, st, 0) / n[:, None]; A = np.zeros((H, H)); b = np.zeros((H, len(st)))
    for i in range(0, len(U), 512): x = U[i:i + 512]; r = np.maximum.reduceat(x @ Eo.T, st, 1) - x @ c.T; A += (x.T @ x).astype(np.float64); b += (x.T @ r).astype(np.float64)
    return (c + np.linalg.solve(A + np.eye(H) * lam * np.trace(A) / H, b).T).astype(F)
def sets(g):
    T0 = np.arange(16, 508, 4); ix = (T0[:, None] + np.arange(4)).ravel(); f = lambda h: (urms(h) * g).astype(F); q = (np.arange(16, 508, 4)[:, None] + np.arange(4)).ravel()
    return dict(big=f(np.load(f"{W49}/h_big.npy")[:, ix].reshape(-1, H)), gen=f(np.load(f"{W49}/h_gen.npy")), **(dict(q=f(np.load(f"{W49}/h_q.npy")[:, q].reshape(-1, H))) if os.path.exists(f"{W49}/h_q.npy") else {}))
if __name__ == "__main__":
    E, g = load(); Q.W.clear(); t0 = time.time()
    if sys.argv[1] == "cluster":
        for nm, w in (("old", ["cal1"]), ("new", ["cal1", "cal2"])):
            X = E @ metric(E, g, urms(cal(w))); lab, r = CL.kmeans(X, 256); np.save(f"{W49}/lab_{nm}.npy", lab); np.save(f"{W49}/lab2_{nm}.npy", halves(X, lab)); print(nm, lab.max() + 1, "tiles, rest variance", round(r, 3), round(time.time() - t0), "s", flush=True)
        sys.exit()
    c3 = (urms(np.load(f"{W49}/h_cal3.npy")) * g).astype(F); U = {1: (urms(cal(["cal1"], 2)) * g).astype(F), 2: (urms(cal(["cal1", "cal2"], 2)) * g).astype(F)}; D = sets(g)
    for hd in sys.argv[1:]:
        lab = np.load(f"{W49}/lab_{'new' if hd in ('new', 'two', 'chat') else 'old'}.npy"); p = f"{W49}/probe_{hd}.npy"
        if not os.path.exists(p): np.save(p, fit(np.load(f"{W49}/lab2_new.npy") if hd == "two" else lab, E, U[1] if hd == "old" else np.concatenate([U[2], *[c3] * 4]) if hd == "chat" else U[2]))
        v = np.load(p); o = np.argsort(lab, kind="stable"); n = np.bincount(lab); st = np.cumsum(n) - n; Eo = E[o]; print(hd, "probe ready", round(time.time() - t0), "s", flush=True)
        for s, x in D.items():
            if os.path.exists(f"{W49}/tab_{s}_{hd}.npz"): continue
            S, M, P, T = [], [], [], []
            for i in range(0, len(x), 256):
                z = x[i:i + 256] @ Eo.T; sc = x[i:i + 256] @ v.T; S.append(sc.reshape(len(sc), len(st), -1).max(2) if hd == "two" else sc); M.append(np.maximum.reduceat(z, st, 1)); T.append(o[z.argmax(1)]); p = np.exp(z - z.max(1, keepdims=True)); p = np.add.reduceat(p, st, 1); P.append(p / p.sum(1, keepdims=True))
            np.savez(f"{W49}/tab_{s}_{hd}.npz", S=np.concatenate(S), M=np.concatenate(M), P=np.concatenate(P).astype(F), top=np.concatenate(T)); print(hd, s, len(x), round(time.time() - t0), "s", flush=True)
