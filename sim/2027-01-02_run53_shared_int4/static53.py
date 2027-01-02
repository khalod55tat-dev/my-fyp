"""Screening: fixed precision per column (chosen offline from the calibration text) with full error compensation, against INT4 and the steered code, on single matrices.
A column has one precision for every token, so the compensation works as in plain GPTQ, and one read serves any K. Score of a column: d = its mean energy, c = the energy that the other columns cannot explain, 1 / inv(H)_jj.
Bits = water-filling on the score (one bit per factor 4), g = granularity in bits.   usage: python3 static53.py 2,13,24 -> static53.json"""
from tune53 import *
def alloc(c, B, g, lo=0, hi=8):
    """bits per column, mean at most B: b = log4(c) + level, rounded to multiples of g"""
    v = .5 * np.log2(np.maximum(c, 1e-20)); a, b_ = -60., 60.
    for _ in range(60):
        m = (a + b_) / 2; b = np.clip(np.rint((v + m) / g) * g, lo, hi); b[b == 1] = 2
        if b.mean() <= B: a = m
        else: b_ = m
    b = np.clip(np.rint((v + a) / g) * g, lo, hi); b[b == 1] = 2; return b.astype(int)
def qz(r, b):
    """symmetric b-bit value of r in [-1, 1] (b scalar)"""
    if b == 0: return np.zeros_like(r)
    m = 2 ** (b - 1) - 1; return np.clip(np.rint(r * m), -m, m) / F(m) if b > 2 else np.clip(np.floor(r * 2) + F(.5), -1.5, 1.5) / 2
def comp_st(w, st, H, bits, damp=.02):
    d, n = w.shape; W = w.astype(F).copy(); H = H.astype(np.float64); H[np.diag_indices(d)] += damp * np.trace(H) / d; U = RC._upper(H); Y = np.empty((d, n), F)
    for a in range(0, d, G):
        b = a + G; s = st[a // G, 0].astype(F); E = np.empty((G, n), F)
        for j in range(a, b): Y[j] = qz(W[j] / s, bits[j]) * s; e = (W[j] - Y[j]) / U[j, j]; E[j - a] = e; W[j + 1:b] -= U[j, j + 1:b, None] * e[None]
        W[b:] -= U[a:b, b:].T @ E
    return Y
def scales_st(w, D_, bits):
    ng = len(w) // G; bg = bits.reshape(ng, G); dg = D_.reshape(ng, G)
    def err(r):
        e = np.zeros((ng, r.shape[2]), F)
        for b in np.unique(bits): m = (bg == b) * dg; e += ((r - qz(r, b)) ** 2 * m[:, :, None].astype(F)).sum(1)
        return e
    return rng_of(*pick(w, err))
def score(M, n, kind, damp=.02):
    if kind == "d": return np.diag(M) / n
    X = (M / n).astype(np.float64); X[np.diag_indices(len(X))] += damp * np.trace(X) / len(X); return 1 / np.diag(np.linalg.inv(X))
if __name__ == "__main__":
    t0 = time.time(); only = [int(v) for v in sys.argv[1].split(",")]; W = load(); cal = np.load(f"{W52}/cal.npy"); N, T = cal.shape; cs = Q.rope(T); h = W["embed"][cal].reshape(N * T, H); res = {}
    st = starts(N, T, 4); n = len(st) - 1; hold = (np.arange(n) % 52 == 51) & (np.diff(st) == 4); rw = np.repeat(hold, np.diff(st))
    def do(k, x):
        w = W[k]; z = x[~rw]; z = z / np.sqrt((z * z).sum(1, keepdims=True) + 1e-20); M = z.T @ z; D_ = np.maximum(np.diag(M), 1e-12); xe = x[rw]; y = xe @ w; e0 = (y * y).sum(1); L = {}; xr = round9(xe); wn = (w * w).mean(1)
        for kind, g, B in (("d", 2, 3.4), ("c", 2, 3.0), ("c", 2, 3.4), ("c", 1, 3.0), ("c", 1, 3.4), ("c", 1, 3.7), ("c", 1, 4.0)):
            b = alloc(score(M, len(z), kind), B, g); Y = comp_st(w, scales_st(w, D_, b), M / len(z), b); L[f"{kind}{g} {B}"] = float((((xr @ Y - y) ** 2).sum(1) / e0).mean())
        res[k] = L; print(k, " ".join(f"{a} {b:.4f}" for a, b in L.items()), "bits", np.bincount(b, minlength=9).tolist(), round(time.time() - t0), "s", flush=True); json.dump(res, open(f"{HERE}/static53.json", "w"), indent=0)
    for l in range(max(only) + 1):
        go = do if l in only else (lambda k, x: None)
        x = urms(h) * W[f"{l}.input_layernorm"]; go(f"{l}.qkv", x); w = W[f"{l}.qkv"]; a = np.concatenate([attn(x[i:i + 4 * T] @ w, l, len(x[i:i + 4 * T]) // T, T, cs) for i in range(0, N * T, 4 * T)]); go(f"{l}.o", a); h = h + a @ W[f"{l}.o"]; del a
        x = urms(h) * W[f"{l}.post_attention_layernorm"]; go(f"{l}.gu", x); w = W[f"{l}.gu"]; m_ = np.concatenate([silu_mul(x[i:i + 4096] @ w) for i in range(0, N * T, 4096)]); go(f"{l}.down", m_); h = h + m_ @ W[f"{l}.down"]; del m_, x
