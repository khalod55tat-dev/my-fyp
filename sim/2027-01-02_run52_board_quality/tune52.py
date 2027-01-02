"""Tuned weight codes for BOTH board formats, same method, same calibration text, same file size: scale per (row, group) with the least expected error, then
GPTQ-style compensation (arXiv 2210.17323). INT4 is tuned for its one read precision, A5 for the read mix of the board's own rule (K = 1, mean of 2.7 and 3.3 b/w).
usage: python3 tune52.py [u|t]   u = all positions of the calibration text (adopted), t = without the first 4 words of each text, as in Run 47 (spoils INT4, see README)
-> work/run52/<u|t>_<l>.<g>.npz, tune52.json (share of output energy lost on 512 calibration positions kept out of the fit)"""
from board52 import *
import readcode as RC
AL = (1.0, .95, .9, .85, .8, .75, .7, .65, .6, .55, .5)
def pick(w, err):
    """range factor per (row, group) with the least err(r = w / range) -> board scales"""
    ng = len(w) // G; wg = w.reshape(ng, G, -1); m = np.abs(wg).max(1, keepdims=True); m[m == 0] = 1e-8; best = np.full((ng, w.shape[1]), np.inf); ba = np.ones_like(best)
    for a in AL: s = m * F(a); e = err(wg / s) * s[:, 0].astype(np.float64) ** 2; u = e < best; best[u] = e[u]; ba[u] = a
    t = m[:, 0] * ba; S = t.max(0) / 255; return np.clip(np.round(t / S[None]), 1, 255).astype(np.int64), S
def comp_i4(w, st, H, damp):
    d, n = w.shape; W = w.astype(F).copy(); H = H.astype(np.float64); H[np.diag_indices(d)] += damp * np.trace(H) / d; U = RC._upper(H); q = np.empty((d, n), np.int8)
    for a in range(0, d, G):
        b = a + G; s = (st[a // G, 0] / 7).astype(F); E = np.empty((G, n), F)
        for j in range(a, b): q[j] = np.clip(np.rint(W[j] / s), -7, 7); e = (W[j] - q[j] * s) / U[j, j]; E[j - a] = e; W[j + 1:b] -= U[j, j + 1:b, None] * e[None]
        W[b:] -= U[a:b, b:].T @ E
    return q
if __name__ == "__main__":
    t0 = time.time(); W = load(); cal = np.load(f"{W52}/cal.npy"); N, T = cal.shape; cs = Q.rope(T); h = W["embed"][cal].reshape(N * T, H); res = {}; tr = np.ones(N * T, bool); PRE = sys.argv[1] if len(sys.argv) > 1 else "u"; tr[np.arange(N * T) % T < 4] = False; ho = np.flatnonzero((np.arange(N * T) % 52 == 51) & tr)[:512]; tr = tr if PRE == "t" else np.ones(N * T, bool); tr[ho] = False
    def do(k, x):
        w = W[k]; d = w.shape[0]; z = x[tr]; z = z / np.sqrt((z * z).sum(1, keepdims=True) + 1e-20); M = z.T @ z; m = 0
        for q in (27, 33):
            for i in range(0, len(z), 4096): zz = z[i:i + 4096]; _, pl = choose(zz, q); m = m + .5 * np.stack([((zz * zz) * (pl == p)).sum(0) for p in (1, 2, 3, 4)])
        D_ = np.maximum(np.diag(M), 1e-12); sh = m / D_[None]; ng = d // G; mg = m.reshape(4, ng, G, 1).astype(F); dg = D_.reshape(ng, G, 1)
        sc4, S4 = pick(w, lambda r: ((r - np.clip(np.rint(r * 7), -7, 7) / 7) ** 2 * dg).sum(1))
        def e5(r):
            r = r * 128; q = np.clip(np.floor(r), -128, 127); e = 0
            for p in range(4): kk = F(2.0 ** (6 - 2 * p)); e = e + ((r - (np.floor(q / kk) + F(.5)) * kk) ** 2 * mg[p]).sum(1)
            return e / 128 ** 2
        sc5, S5 = pick(w, e5); st4, st5 = rng_of(sc4, S4), rng_of(sc5, S5); q4 = comp_i4(w, st4, M / len(z), .02); q5 = RC.compensate(w, (st5 / 128).astype(F), M / len(z), sh, .02); np.savez(f"{W52}/{PRE}_{k}.npz", q4=q4, st4=st4, q5=q5, st5=st5, sc4=sc4.astype(np.uint8), sc5=sc5.astype(np.uint8))
        xe = x[ho]; y = xe @ w; e0 = (y * y).sum(1); st0 = rng_of(*scales(w)); xr = round9(xe); L = {}
        for n, a, b in (("plain", (plain(w, st0, "i4"), st0), (plain(w, st0, "a5"), st0)), ("tuned", (q4, st4), (q5, st5))):
            f = lambda yh: float((((yh - y) ** 2).sum(1) / e0).mean()); L[f"i4 {n}"] = f(xr @ dec(*a, "i4"))
            for q in (27, 33): xh, pl = choose(xe, q); L[f"a5 {q} {n}"] = f(sum((xh * (pl == i)) @ dec(*b, "a5", 2 * i) for i in (1, 2, 3, 4)))
        res[k] = L; print(k, " ".join(f"{a} {b:.4f}" for a, b in L.items()), round(time.time() - t0), "s", flush=True)
    for l in range(NL):
        x = urms(h) * W[f"{l}.input_layernorm"]; do(f"{l}.qkv", x); w = W[f"{l}.qkv"]; a = np.concatenate([attn(x[i:i + 4 * T] @ w, l, len(x[i:i + 4 * T]) // T, T, cs) for i in range(0, N * T, 4 * T)]); do(f"{l}.o", a); h = h + a @ W[f"{l}.o"]; del a
        x = urms(h) * W[f"{l}.post_attention_layernorm"]; do(f"{l}.gu", x); w = W[f"{l}.gu"]; m_ = np.concatenate([silu_mul(x[i:i + 4096] @ w) for i in range(0, N * T, 4096)]); do(f"{l}.down", m_); h = h + m_ @ W[f"{l}.down"]; del m_, x
        json.dump(res, open(f"{HERE}/tune52{'' if PRE == 'u' else '_t'}.json", "w"), indent=0)
