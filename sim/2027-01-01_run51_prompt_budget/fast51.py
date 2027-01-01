"""fetch() of flow50.py with the column choice in C (fast51.c). python3 fast51.py = check against the numpy version"""
import os, ctypes as C, subprocess, numpy as np
H_ = os.path.dirname(os.path.abspath(__file__)); _so = os.path.abspath(f"{H_}/../../work/run51/fast51.so"); os.makedirs(os.path.dirname(_so), exist_ok=True)
if not os.path.exists(_so) or os.path.getmtime(_so) < os.path.getmtime(f"{H_}/fast51.c"): subprocess.run(["gcc", "-O3", "-march=native", "-ffp-contract=off", "-fno-math-errno", "-fopenmp", "-shared", "-fPIC", "-o", _so, f"{H_}/fast51.c", "-lm"], check=True)
L = C.CDLL(_so); p = lambda a: a.ctypes.data_as(C.c_void_p)
def choose(x, sh, grp, P, B):
    x = np.ascontiguousarray(x, np.float32); R, d = x.shape; g = np.ascontiguousarray(grp, np.int64); s = np.ascontiguousarray(sh, np.int64); b = (np.broadcast_to(np.asarray(B, float), (P,)) * d).astype(np.int64) // 2; xh = np.empty_like(x); pl = np.empty((P, d), np.int8)
    L.choose(p(x), C.c_long(R), C.c_long(d), p(g), p(s), C.c_long(P), p(b), C.c_int(20), p(xh), p(pl)); return xh, pl
def fetch(x, D, sh, start, grp, B, rule="sum", chunk=128):
    """y = sum over the precisions of (x where the column is read at b bits) @ D[b]; rows in blocks, and per block only the columns some pass reads at b bits"""
    P = len(start); xh, pl = choose(x, sh, grp, P, B); g = np.ascontiguousarray(grp, np.int64); R, d = xh.shape; y = np.zeros((R, D[2].shape[1]), np.float32); p0 = 0; st = np.append(np.asarray(start, np.int64), R)
    while p0 < P:
        p1 = max(p0 + 1, int(np.searchsorted(st, st[p0] + chunk, "right")) - 1); r = slice(st[p0], st[p1]); q = pl[p0:p1]; xb = xh[r]; gb = np.ascontiguousarray(g[r] - p0); buf = np.empty_like(xb)
        for n in (1, 2, 3, 4):
            c = (q == n).any(0); k = int(c.sum())
            if not k: continue
            L.mask(p(xb), p(q), p(gb), C.c_long(len(xb)), C.c_long(d), C.c_int(n), p(buf)); y[r] += buf @ D[2 * n] if k > .7 * d else buf[:, c] @ D[2 * n][c]
        p0 = p1
    return y, pl
if __name__ == "__main__":
    import sys, time; sys.path.insert(0, f"{H_}/../2027-01-01_run50_guess_weights"); import flow50 as f; r = np.random.default_rng(1)
    for d in (1024, 3072):
        x = (r.standard_normal((1200, d)) * np.exp(r.standard_normal(d))).astype(np.float32); x[7] = 0; w = r.integers(1, 5, 1200); st = np.concatenate([[0], np.cumsum(w)]); st = st[st < 1200]; grp = np.zeros(1200, int); grp[st] = 1; grp = np.cumsum(grp) - 1; sh = r.integers(0, 3, 1200); B = r.uniform(0, 5, len(st)); D = {b: r.standard_normal((d, 64)).astype(np.float32) for b in (2, 4, 6, 8)}
        t = time.time(); y0, b0 = f.fetch(x, D, sh, st, grp, B); t1 = time.time(); y1, pl = fetch(x, D, sh, st, grp, B); t2 = time.time(); xi, sx = f.actq(x, 9)
        print(d, "planes equal", np.array_equal(b0, pl[grp] * 2), "x equal", np.array_equal(choose(x, sh, grp, len(st), B)[0], (xi * sx).astype(np.float32)), "y max difference", float(np.abs(y0 - y1).max()), f"time {t1 - t:.3f} -> {t2 - t1:.3f} s")
