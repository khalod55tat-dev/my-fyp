"""Screening on single matrices. Tuned weight codes for passes of K = 4 words, same method (scales by least expected error, then GPTQ-style compensation) and same text for every format:
  q4  INT4, tuned for its one precision                       q5  A5 code (8 digits of +-1), tuned for the read mix of the ladder at K = 4, mean of 3.4 and 3.9 b/w
  t, r  hybrid: INT4 value t and a 4-bit residual r, tuned for the read mix of its own ladder {0, 4, 6, 8} at 3.4 and 3.9 b/w
usage: python3 screen53.py 2,13,24 -> screen53.json (stopped after layer 13 in Run 53)
128 passes of the calibration text are kept out of the fit; the errors are measured on them."""
from common53 import *
from tune52 import pick, comp_i4
KB = (3.4, 3.9)
def mixes(z, st, lad):
    """energy of every column that arrives at 1, 2, 3, 4 planes"""
    m = 0
    for B in KB:
        for i in range(0, len(st) - 1, 1024):
            s = st[i:i + 1025]; zz = z[s[0]:s[-1]]; _, pl = choose_k(zz, s - s[0], B, lad); pr = rows(pl, s); m = m + np.stack([(zz * zz * (pr == p)).sum(0) for p in (1, 2, 3, 4)]) / len(KB)
    return m
def comp_hy(w, st, H, sh, damp):
    d, n = w.shape; W = w.astype(F).copy(); H = H.astype(np.float64); H[np.diag_indices(d)] += damp * np.trace(H) / d; U = RC._upper(H); t = np.empty((d, n), np.int8); r = np.empty((d, n), np.int8)
    for a in range(0, d, G):
        b = a + G; s = (st[a // G, 0] / 7).astype(F); E = np.empty((G, n), F)
        for j in range(a, b):
            v = W[j] / s; q = np.clip(np.rint(v), -7, 7); f = np.clip(np.floor((v - q) * 16), -8, 7); t[j] = q; r[j] = f; e = v * F(1 - sh[1:, j].sum()) + (v - q) * F(sh[1, j]) + (v - q - (np.floor(f / 4) * 4 + 2) / 16) * F(sh[2, j]) + (v - q - (f + F(.5)) / 16) * F(sh[3, j]); e = e * s / U[j, j]; E[j - a] = e; W[j + 1:b] -= U[j, j + 1:b, None] * e[None]
        W[b:] -= U[a:b, b:].T @ E
    return t, r
def e5(r, mg):
    r = r * 128; q = np.clip(np.floor(r), -128, 127); e = 0
    for p in range(4): k = F(2.0 ** (6 - 2 * p)); e = e + ((r - (np.floor(q / k) + F(.5)) * k) ** 2 * mg[p]).sum(1)
    return e / 128 ** 2
def ehy(r, mg):
    r = r * 7; q = np.clip(np.rint(r), -7, 7); d = r - q; f = np.clip(np.floor(d * 16), -8, 7); return ((d ** 2 * mg[1]).sum(1) + ((d - (np.floor(f / 4) * 4 + 2) / 16) ** 2 * mg[2]).sum(1) + ((d - (f + F(.5)) / 16) ** 2 * mg[3]).sum(1)) / 49
if __name__ == "__main__":
    t0 = time.time(); only = [int(v) for v in sys.argv[1].split(",")] if len(sys.argv) > 1 else None; W = load(); cal = np.load(f"{W52}/cal.npy"); N, T = cal.shape; cs = Q.rope(T); h = W["embed"][cal].reshape(N * T, H); res = {}
    st = starts(N, T, 4); n = len(st) - 1; hold = (np.arange(n) % 52 == 51) & (np.diff(st) == 4); rw = np.repeat(hold, np.diff(st)); sf = np.concatenate([[0], np.cumsum(np.diff(st)[~hold])]); sh_ = np.arange(0, 4 * hold.sum() + 1, 4)
    LD = {"a5": "a5", "hy": "hy"}
    if only: LD = {"a5": "a5", "a5 0,2,6,10": ((0, 2, 6, 10), (1, 1, 1, 1)), "a5 0,2,5,9": ((0, 2, 5, 9), (1, 1, 1, 1)), "hy": "hy", "hy 0,5,9": ((0, 5, 9), (2, 1, 1)), "hy 0,6,10": ((0, 6, 10), (2, 1, 1)), "hy 0,3,7": ((0, 3, 7), (2, 1, 1))}
    def do(k, x):
        w = W[k]; d = w.shape[0]; z = x[~rw]; z = z / np.sqrt((z * z).sum(1, keepdims=True) + 1e-20); M = z.T @ z; D_ = np.maximum(np.diag(M), 1e-12); ng = d // G; dg = D_.reshape(ng, G, 1); nz = M / len(z); xe = x[rw]; y = xe @ w; e0 = (y * y).sum(1); L = {}; f = lambda yh: float((((yh - y) ** 2).sum(1) / e0).mean())
        sc4, S4 = pick(w, lambda r: ((r - np.clip(np.rint(r * 7), -7, 7) / 7) ** 2 * dg).sum(1)); st4 = rng_of(sc4, S4); q4 = comp_i4(w, st4, nz, .02); L["i4"] = f(round9(xe) @ dec(q4, st4, "i4")); sv = dict(q4=q4, st4=st4)
        for nm, lad in LD.items():
            m = mixes(z, sf, lad); mg = m.reshape(4, ng, G, 1).astype(F); s_, S_ = pick(w, lambda r: (e5 if nm[0] == "a" else ehy)(r, mg)); sr = rng_of(s_, S_); sh = m / D_[None]
            if nm[0] == "a": q5 = RC.compensate(w, (sr / 128).astype(F), nz, sh, .02); DD = {i: dec(q5, sr, "a5", 2 * i) for i in (1, 2, 3, 4)}; sv.update(q5=q5, st5=sr)
            else: t, r = comp_hy(w, sr, nz, sh, .02); DD = {i: dec_hy(t, r, sr, i) for i in (2, 3, 4)}; sv.update(t=t, r=r, sth=sr)
            for B in (3.0, 3.4, 3.7, 4.0): xh, pl = choose_k(xe, sh_, B, lad); pr = rows(pl, sh_); L[f"{nm} {B}"] = f(sum((xh * (pr == i)) @ v for i, v in DD.items()))
        res[k] = L; print(k, " ".join(f"{a} {b:.4f}" for a, b in L.items()), round(time.time() - t0), "s", flush=True)
        if not only: np.savez(f"{W53}/{k}.npz", **sv)
    for l in range(NL if not only else max(only) + 1):
        go = do if not only or l in only else (lambda k, x: None)
        x = urms(h) * W[f"{l}.input_layernorm"]; go(f"{l}.qkv", x); w = W[f"{l}.qkv"]; a = np.concatenate([attn(x[i:i + 4 * T] @ w, l, len(x[i:i + 4 * T]) // T, T, cs) for i in range(0, N * T, 4 * T)]); go(f"{l}.o", a); h = h + a @ W[f"{l}.o"]; del a
        x = urms(h) * W[f"{l}.post_attention_layernorm"]; go(f"{l}.gu", x); w = W[f"{l}.gu"]; m_ = np.concatenate([silu_mul(x[i:i + 4096] @ w) for i in range(0, N * T, 4096)]); go(f"{l}.down", m_); h = h + m_ @ W[f"{l}.down"]; del m_, x
        if res: json.dump(res, open(f"{HERE}/{'screen53' if only else 'tune53'}.json", "w"), indent=0)
