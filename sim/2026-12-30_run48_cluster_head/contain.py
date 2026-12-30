"""How deep must we read? Rank of the tile that holds the right word (argmax of the full head) in the probe order, and the probability mass inside the first P tiles, on
held-out positions.   usage: python3 contain.py <lab name> ... -> contain.json    probes: cen = tile mean, off = mean + a constant per tile, fit = vector fitted to the tile's largest logit"""
from common48 import *
PS = (8, 16, 32, 64, 128, 256)
def probes(lab, E, g, U, B=4096):
    """U (n, 1024) calibration inputs (already times norm gain). Target of a tile: its largest logit. Returns {name: (C, 1025) vectors, last entry = constant}"""
    C = lab.max() + 1; o = np.argsort(lab, kind="stable"); cnt = np.bincount(lab, minlength=C); st = np.cumsum(cnt) - cnt; c = np.add.reduceat(E[o], st, 0) / cnt[:, None]; XtR = np.zeros((1025, C)); XtX = np.zeros((1025, 1025)); mr = np.zeros(C)
    for i in range(0, len(U), 512):
        x = U[i:i + 512]; z = x @ E[o].T; mx = np.maximum.reduceat(z, st, 1); mu = x @ c.T; ref = mx.max(1, keepdims=True); r = mx - mu
        w = np.ones(len(x)); x1 = np.concatenate([x, np.ones((len(x), 1), F)], 1).astype(np.float64); XtX += x1.T @ x1; XtR += x1.T @ r; mr += r.sum(0)
    n = len(U); off = mr / n; out = dict(cen=np.c_[c, np.zeros(C)], off=np.c_[c, off]); S = XtX / n
    for lam in (.1, .3): R = np.diag(np.r_[np.full(1024, lam * np.trace(S[:1024, :1024]) / 1024), 1e-6]); d = np.linalg.solve(S + R, XtR / n).T; out[f"fit{lam}"] = np.c_[c + d[:, :1024], d[:, 1024]]
    return {k: v.astype(F) for k, v in out.items()}, o, st
if __name__ == "__main__":
    E, g = load(); hq, names, _ = windows("q"); pos = np.arange(16, 511, 3); X = (urms(hq[:, pos].reshape(-1, H)) * g); cal = np.load(f"{W48}/h_cal.npy"); U = (urms(cal[:, 4::2].reshape(-1, H)) * g).astype(F); t0 = time.time(); res = {}; w = np.repeat(np.arange(13), len(pos)); print(len(X), "held-out,", len(U), "calibration positions", flush=True)
    for a in sys.argv[1:]:
        lab = np.load(f"{W48}/lab_{a}.npy"); pr, o, st = probes(lab, E, g, U); np.savez(f"{W48}/probe_{a}.npz", **pr); rk = {k: [] for k in pr}; ms = {k: [] for k in pr}
        for i in range(0, len(X), 256):
            x = X[i:i + 256].astype(F); z = x @ E[o].T; mx = np.maximum.reduceat(z, st, 1); top = mx.argmax(1); p = np.exp(z - z.max(1, keepdims=True)); pt = np.add.reduceat(p, st, 1); pt /= pt.sum(1, keepdims=True)
            for k, v in pr.items(): s = x @ v[:, :1024].T + v[:, 1024]; rk[k].append((s > s[np.arange(len(x)), top][:, None]).sum(1)); q = np.argsort(-s, 1); ms[k].append(np.cumsum(np.take_along_axis(pt, q, 1), 1)[:, [min(P, pt.shape[1]) - 1 for P in PS]])
        for k in pr:
            r = np.concatenate(rk[k]); m = np.concatenate(ms[k]); res[f"{a}|{k}"] = dict(h=int(a[3:]), tiles=len(st), miss={P: float((r >= P).mean()) for P in PS}, mass={P: float(m[:, j].mean()) for j, P in enumerate(PS)}, max_rank=int(r.max()))
            print(f"{a:8s} {k:7s} tiles {len(st)} | word missed % " + " ".join(f"P{P} {100 * (r >= P).mean():.2f}" for P in PS) + " | mass " + " ".join(f"{m[:, j].mean():.4f}" for j in range(len(PS))), round(time.time() - t0), "s", flush=True)
    p = f"{HERE}/contain.json"; old = json.load(open(p)) if os.path.exists(p) else {}; old.update(res); json.dump(old, open(p, "w"), indent=0)
