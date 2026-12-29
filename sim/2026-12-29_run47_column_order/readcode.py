"""Read-aware weight codes. GPTQ (arXiv 2210.17323) walks over the columns and lets the later columns absorb the rounding error of the earlier ones. Here a
column has no single rounding error: it is read with 0 to 4 planes, chosen per fetch. So the error that is passed on is the average one,
  e_j = sum_p s_jp (w_j - decode(code_j, p planes)),   s_jp = share of column j's input energy that arrives while the ladder reads p planes (K = 4, 3.5 b/w),
measured on the calibration text (FP activations, 40 wiki + 12 code windows of 512 tokens). Scales: read-aware (scales.py). One stored image serves every K.
Layer by layer, so memory stays small.   usage: python3 readcode.py [damping] [dense]  -> work/run47/code_<l>.<g>.npz (int8 codes and steps; git-ignored), readcode.log
"dense": the same method for a dense 4-bit read (every column 2 planes, every token), the fair INT4 baseline -> dense_<l>.<g>.npz, readcode_dense.json"""
from scales import *
def compensate(w, st, H, sh, damp):
    """w (d, rows), st (ng, 1, rows), H (d, d) second moment, sh (4, d) shares -> int8 codes (d, rows)"""
    d, n = w.shape; W = w.astype(F).copy(); H = H.astype(np.float64); H[np.diag_indices(d)] += damp * np.trace(H) / d
    U = _upper(H); q8 = np.empty((d, n), np.int8)
    for a in range(0, d, G):
        b = a + G; s = st[a // G, 0]; E = np.empty((G, n), F)
        for j in range(a, b):
            r = W[j] / s; q = np.clip(np.floor(r), -128, 127); q8[j] = q; e = r * F(1 - sh[:, j].sum())
            for p in range(4): k = F(2.0 ** (6 - 2 * p)); e = e + (r - (np.floor(q / k) + F(.5)) * k) * F(sh[p, j])
            e = e * s / U[j, j]; E[j - a] = e; W[j + 1:b] -= U[j, j + 1:b, None] * e[None]
        W[b:] -= U[a:b, b:].T @ E
    return q8
def _upper(H):
    """upper Cholesky factor U of the inverse: inv(H) = U^T U (GPTQ's form)"""
    return np.linalg.cholesky(np.linalg.inv(H)).T.astype(F)
if __name__ == "__main__":
    damp = float(sys.argv[1]) if len(sys.argv) > 1 else .02; dense = "dense" in sys.argv; t0 = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b"); W = Q.W; ev, cal = texts(); N, T = cal.shape; cs = Q.rope(T); A = np.load(f"{WK}/acts.npz")
    h = W["embed"][cal].reshape(N * T, H); res = {}
    for l in range(NL):
        def do(g, x):
            k = f"{l}.{g}"; w = W[k]; d = w.shape[0]; xi, _ = actq(x, 9); a = np.abs(xi).astype(np.int64).reshape(-1, 4, d).sum(1); b = np.repeat(ladder_hw(a, 3.5, 20)[0], 4, 0)
            keep = np.arange(len(x)) % T >= 4; z = xi[keep].astype(F); z /= np.sqrt((z * z).sum(1, keepdims=True)); bk = b[keep]; m = np.stack([((z * z) * (bk == c)).sum(0) for c in BITS]); M = z.T @ z; sh = m / np.maximum(np.diag(M), 1e-12)[None]
            q0, s0 = readaware(w, m); q = compensate(w, s0, M / len(z), sh, damp); np.savez(f"{W47}/{'dense' if dense else 'code'}_{k}.npz", q=q, s=s0, q0=q0)
            xe = A[k].astype(np.int64); y = xe.astype(F) @ w; e0 = (y * y).sum(1); be = np.full(xe.shape, 4, np.int8) if dense else np.repeat(ladder_hw(np.abs(xe).reshape(-1, 4, d).sum(1), 3.5, 22)[0], 4, 0)
            err = lambda q, s: (((sum((xe * (be == c)).astype(F) @ dec_prefix(q, s, c) for c in BITS) - y) ** 2).sum(1) / e0); e = [err(*quant_prefix_hw(w)), err(q0, s0), err(q, s0)]
            res[k] = [[float(v[i * 8:i * 8 + 8].mean()) for i in range(3)] for v in e]; print(k, "held-out error (wiki / code / notes): today", *["%.4f" % v for v in res[k][0]], "| scales", *["%.4f" % v for v in res[k][1]], "| codes", *["%.4f" % v for v in res[k][2]], round(time.time() - t0), "s", flush=True)
        x = urms(h) * W[f"{l}.input_layernorm"]; do("qkv", x); a = np.concatenate([attn(x[i:i + 4 * T] @ W[f"{l}.qkv"], l, len(x[i:i + 4 * T]) // T, T, cs) for i in range(0, N * T, 4 * T)]); do("o", a); h = h + a @ W[f"{l}.o"]; del a
        x = urms(h) * W[f"{l}.post_attention_layernorm"]; do("gu", x); m_ = np.concatenate([silu_mul(x[i:i + 4096] @ W[f"{l}.gu"]) for i in range(0, N * T, 4096)]); do("down", m_); h = h + m_ @ W[f"{l}.down"]; del m_, x
        json.dump(res, open(f"{HERE}/readcode{'_dense' if dense else ''}.json", "w"), indent=0)
