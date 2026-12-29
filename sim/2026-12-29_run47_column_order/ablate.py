"""What the read shares are worth: error compensation with (a) the measured share of every column and precision (readcode.py), (b) the plain average of the 2-, 4-, 6-
and 8-bit errors (MatGPTQ's rule, arXiv 2602.03537), (c) the 8-bit error only, (d) the 4-bit error only. Same scales, layers 2, 10, 18, held-out tokens, K = 4, 3.5 b/w.
usage: python3 ablate.py -> ablate.json"""
from readcode import *
if __name__ == "__main__":
    Q.load(f"{ROOT}/models/qwen3-0.6b"); W = Q.W; _, cal = texts(); cal = cal[::2]; N, T = cal.shape; cs = Q.rope(T); A = np.load(f"{WK}/acts.npz"); h = W["embed"][cal].reshape(N * T, H); out = {}
    def do(l, g, x):
        k = f"{l}.{g}"; w = W[k]; d = len(w); xi, _ = actq(x, 9); b = np.repeat(ladder_hw(np.abs(xi).astype(np.int64).reshape(-1, 4, d).sum(1), 3.5, 20)[0], 4, 0); keep = np.arange(len(x)) % T >= 4
        z = xi[keep].astype(F); z /= np.sqrt((z * z).sum(1, keepdims=True)); m = np.stack([((z * z) * (b[keep] == c)).sum(0) for c in BITS]); M = z.T @ z / len(z); sh = m / np.maximum(m.sum(0) + ((z * z) * (b[keep] == 0)).sum(0), 1e-12); q0, s0 = readaware(w, m)
        xe = A[k].astype(np.int64); y = xe.astype(F) @ w; be = np.repeat(ladder_hw(np.abs(xe).reshape(-1, 4, d).sum(1), 3.5, 22)[0], 4, 0); err = lambda q: float((((sum((xe * (be == c)).astype(F) @ dec_prefix(q, s0, c) for c in BITS) - y) ** 2).sum(1) / (y * y).sum(1)).mean())
        one = lambda i: np.eye(4)[:, [i]] * np.ones((1, d)); r = dict(scales=err(q0), read=err(compensate(w, s0, M, sh, .02)), average=err(compensate(w, s0, M, np.full((4, d), .25), .02)), only8=err(compensate(w, s0, M, one(3), .02)), only4=err(compensate(w, s0, M, one(1), .02))); out[k] = r; print(k, {n: round(v, 5) for n, v in r.items()}, flush=True)
    for l in range(19):
        x = urms(h) * W[f"{l}.input_layernorm"]; t = l in (2, 10, 18); (do(l, "qkv", x) if t else 0); a = np.concatenate([attn(x[i:i + 4 * T] @ W[f"{l}.qkv"], l, len(x[i:i + 4 * T]) // T, T, cs) for i in range(0, N * T, 4 * T)]); (do(l, "o", a) if t else 0); h = h + a @ W[f"{l}.o"]
        x = urms(h) * W[f"{l}.post_attention_layernorm"]; (do(l, "gu", x) if t else 0); m_ = np.concatenate([silu_mul(x[i:i + 4096] @ W[f"{l}.gu"]) for i in range(0, N * T, 4096)]); (do(l, "down", m_) if t else 0); h = h + m_ @ W[f"{l}.down"]
    g = {n: float(np.exp(np.mean([np.log(r[n]) for r in out.values()]))) for n in out["2.qkv"]}; print("geometric mean against scales only:", {n: f"{v / g['scales'] - 1:+.1%}" for n, v in g.items()}); json.dump(dict(each=out, mean=g), open(f"{HERE}/ablate.json", "w"), indent=0)
