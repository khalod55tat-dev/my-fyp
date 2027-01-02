"""Tuned weight codes for all 112 layer matrices, one method (scales by least expected error, then GPTQ-style compensation, arXiv 2210.17323) and one calibration text for every format:
  q4  INT4 with 15 levels (-7..7), as Run 52       d4, d3  fixed 4 and 3 bits without a zero (16 and 8 levels, the grid of the A5 code cut after 4 or 3 bits)
  s4, s2  A5 code, tuned for the read mix of the ladder at K = 4 (mean of 3.4 and 3.9 b/w) and at K = 2 (3.0 and 3.5), steps 0, 2, 6, 10
usage: python3 tune53.py <first layer> <last layer>  -> work/run53/<l>.<g>.npz, tune53_<first>.json (share of output energy lost on calibration passes kept out of the fit)"""
from common53 import *
from tune52 import pick, comp_i4
from screen53 import e5
MIX = {"s4": (4, (3.4, 3.9)), "s2": (2, (3.0, 3.5))}
def mixes(z, st, Bs):
    """energy of every column that arrives at 1, 2, 3, 4 planes"""
    m = 0
    for B in Bs:
        for i in range(0, len(st) - 1, 1024): s = st[i:i + 1025]; zz = z[s[0]:s[-1]]; _, pl = choose_k(zz, s - s[0], B, "sh"); pr = rows(pl, s); m = m + np.stack([(zz * zz * (pr == p)).sum(0) for p in (1, 2, 3, 4)]) / len(Bs)
    return m
def comp_d(w, st, H, b, damp=.02):
    d, n = w.shape; W = w.astype(F).copy(); H = H.astype(np.float64); H[np.diag_indices(d)] += damp * np.trace(H) / d; U = RC._upper(H); q = np.empty((d, n), np.int8); m = 2 ** (b - 1)
    for a in range(0, d, G):
        e_ = a + G; s = (st[a // G, 0] / m).astype(F); E = np.empty((G, n), F)
        for j in range(a, e_): q[j] = np.clip(np.floor(W[j] / s), -m, m - 1); e = (W[j] - (q[j] + F(.5)) * s) / U[j, j]; E[j - a] = e; W[j + 1:e_] -= U[j, j + 1:e_, None] * e[None]
        W[e_:] -= U[a:e_, e_:].T @ E
    return q
def split(N, T, K):
    """passes, and which of them are kept out of the fit (one in 52)"""
    st = starts(N, T, K); n = len(st) - 1; hold = (np.arange(n) % 52 == 51) & (np.diff(st) == K); return np.repeat(hold, np.diff(st)), np.concatenate([[0], np.cumsum(np.diff(st)[~hold])])
if __name__ == "__main__":
    t0 = time.time(); A, B_ = int(sys.argv[1]), int(sys.argv[2]); W = load(); cal = np.load(f"{W52}/cal.npy"); N, T = cal.shape; cs = Q.rope(T); h = W["embed"][cal].reshape(N * T, H); res = {}; rw, s4 = split(N, T, 4)
    s2 = np.unique(np.concatenate([s4, (s4[:-1] + 2)[np.diff(s4) > 2]]))                   # passes of two words inside the same rows
    def do(k, x):
        w = W[k]; d = w.shape[0]; z = x[~rw]; z = z / np.sqrt((z * z).sum(1, keepdims=True) + 1e-20); M = z.T @ z; D_ = np.maximum(np.diag(M), 1e-12); ng = d // G; dg = D_.reshape(ng, G, 1).astype(F); nz = M / len(z); xe = x[rw]; y = xe @ w; e0 = (y * y).sum(1); L = {}; f = lambda yh: float((((yh - y) ** 2).sum(1) / e0).mean()); xr = round9(xe).astype(F); sv = {}
        sr = rng_of(*pick(w, lambda r: ((r - np.clip(np.rint(r * 7), -7, 7) / 7) ** 2 * dg).sum(1))); q = comp_i4(w, sr, nz, .02); sv.update(q4=q, st_q4=sr); L["i4"] = f(xr @ dec(q, sr, "i4"))
        for b in (4, 3): m = F(2 ** (b - 1)); sr = rng_of(*pick(w, lambda r: ((r - (np.clip(np.floor(r * m), -m, m - 1) + F(.5)) / m) ** 2 * dg).sum(1))); q = comp_d(w, sr, nz, b); sv[f"d{b}"], sv[f"st_d{b}"] = q, sr; L[f"d{b}"] = f(xr @ dec_d(q, sr, b))
        for nm, (K, Bs) in MIX.items():
            m = mixes(z, s4 if K == 4 else s2, Bs); mg = m.reshape(4, ng, G, 1).astype(F); sr = rng_of(*pick(w, lambda r: e5(r, mg))); q = RC.compensate(w, (sr / 128).astype(F), nz, m / D_[None], .02); sv[nm], sv[f"st_{nm}"] = q, sr; DD = {i: dec(q, sr, "a5", 2 * i) for i in (1, 2, 3, 4)}; se = np.arange(0, len(xe) + 1, K)
            for B in (3.0, 3.4, 4.0): xh, pl = choose_k(xe, se, B, "sh"); pr = rows(pl, se); L[f"{nm} {B}"] = f(sum((xh * (pr == i)) @ v for i, v in DD.items()))
        res[k] = L; print(k, " ".join(f"{a} {b:.4f}" for a, b in L.items()), round(time.time() - t0), "s", flush=True); np.savez(f"{W53}/{k}.npz", **sv)
    for l in range(B_ + 1):
        go = do if l >= A else (lambda k, x: None)
        x = urms(h) * W[f"{l}.input_layernorm"]; go(f"{l}.qkv", x); w = W[f"{l}.qkv"]; a = np.concatenate([attn(x[i:i + 4 * T] @ w, l, len(x[i:i + 4 * T]) // T, T, cs) for i in range(0, N * T, 4 * T)]); go(f"{l}.o", a); h = h + a @ W[f"{l}.o"]; del a
        x = urms(h) * W[f"{l}.post_attention_layernorm"]; go(f"{l}.gu", x); w = W[f"{l}.gu"]; m_ = np.concatenate([silu_mul(x[i:i + 4096] @ w) for i in range(0, N * T, 4096)]); go(f"{l}.down", m_); h = h + m_ @ W[f"{l}.down"]; del m_, x
        for c in list(W.c): del W.c[c]
        if res: json.dump(res, open(f"{HERE}/tune53_{A}.json", "w"), indent=0)
