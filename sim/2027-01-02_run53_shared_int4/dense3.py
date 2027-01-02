"""Screening: which dense 3-bit code is best, 7 levels with a zero or 8 levels without, and a 1-bit-per-plane nested code at 3 bits. usage: python3 dense3.py 2,13 -> dense3.json"""
import static53 as S
from static53 import *
def rise(r, b): m = F(2.0 ** (b - 1)); return np.clip(np.floor(r * m) + F(.5), -m + .5, m - .5) / m
if __name__ == "__main__":
    t0 = time.time(); only = [int(v) for v in sys.argv[1].split(",")]; W = load(); cal = np.load(f"{W52}/cal.npy"); N, T = cal.shape; cs = Q.rope(T); h = W["embed"][cal].reshape(N * T, H); res = {}; mid = S.qz
    st = starts(N, T, 4); n = len(st) - 1; hold = (np.arange(n) % 52 == 51) & (np.diff(st) == 4); rw = np.repeat(hold, np.diff(st))
    def do(k, x):
        w = W[k]; z = x[~rw]; z = z / np.sqrt((z * z).sum(1, keepdims=True) + 1e-20); M = z.T @ z; D_ = np.maximum(np.diag(M), 1e-12); xe = x[rw]; y = xe @ w; e0 = (y * y).sum(1); L = {}; xr = round9(xe)
        for nm, q, B in (("3 zero", mid, 3), ("3 no zero", rise, 3), ("4 zero", mid, 4), ("4 no zero", rise, 4)):
            S.qz = q; b = np.full(len(w), B); Y = S.comp_st(w, S.scales_st(w, D_, b), M / len(z), b); L[nm] = float((((xr @ Y - y) ** 2).sum(1) / e0).mean())
        res[k] = L; print(k, " ".join(f"{a}: {b:.4f}" for a, b in L.items()), round(time.time() - t0), "s", flush=True); json.dump(res, open(f"{HERE}/dense3.json", "w"), indent=0)
    for l in range(max(only) + 1):
        go = do if l in only else (lambda k, x: None)
        x = urms(h) * W[f"{l}.input_layernorm"]; go(f"{l}.qkv", x); w = W[f"{l}.qkv"]; a = np.concatenate([attn(x[i:i + 4 * T] @ w, l, len(x[i:i + 4 * T]) // T, T, cs) for i in range(0, N * T, 4 * T)]); go(f"{l}.o", a); h = h + a @ W[f"{l}.o"]; del a
        x = urms(h) * W[f"{l}.post_attention_layernorm"]; go(f"{l}.gu", x); w = W[f"{l}.gu"]; m_ = np.concatenate([silu_mul(x[i:i + 4096] @ w) for i in range(0, N * T, 4096)]); go(f"{l}.down", m_); h = h + m_ @ W[f"{l}.down"]; del m_, x
