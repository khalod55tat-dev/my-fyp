"""Equal-sized word clusters (offline). cos = spherical k-means on the head rows (FlashHead's choice); act = k-means in the space where distance = expected logit difference on
calibration text (rows times the square root of the second moment of the head input).   usage: python3 cluster.py <h> <cos|act> ...  -> work/run48/lab_<kind><h>.npy"""
from common48 import *
def kmeans(X, h, it=12, sph=False, seed=48):
    n = len(X); C = -(-n // h); rng = np.random.default_rng(seed); c = X[rng.choice(n, C, replace=False)].copy()
    for i in range(it):
        if sph: c /= np.linalg.norm(c, axis=1, keepdims=True) + 1e-9
        b = 0 if sph else .5 * (c * c).sum(1); S = X @ c.T - b; lab = balanced(S, h) if i >= it - 4 else S.argmax(1)
        cnt = np.bincount(lab, minlength=C); o = np.argsort(lab, kind="stable"); e = np.cumsum(cnt); s = e - cnt; m = np.flatnonzero(cnt); c[m] = np.add.reduceat(X[o], s[m], 0) / cnt[m, None]
        d = np.flatnonzero(cnt == 0); c[d] = X[rng.choice(n, len(d))]
    return lab, float(((X - c[lab]) ** 2).sum() / ((X - X.mean(0)) ** 2).sum())
if __name__ == "__main__":
    E, g = load(); t0 = time.time(); h = np.load(f"{W48}/h_cal.npy")[:, 4:].reshape(-1, H); u = urms(h); M = (u.T @ u).astype(np.float64) / len(u); w, U = np.linalg.eigh(M * g[:, None] * g[None]); R = (U * np.sqrt(np.maximum(w, 0))).astype(F)
    for a in sys.argv[1:]:
        k, hh = a[:3], int(a[3:]); X = E / np.linalg.norm(E, axis=1, keepdims=True) if k == "cos" else E @ R; lab, r = kmeans(X, hh, sph=k == "cos"); np.save(f"{W48}/lab_{a}.npy", lab); print(a, "clusters", lab.max() + 1, "rest variance", round(r, 3), round(time.time() - t0), "s", flush=True)
