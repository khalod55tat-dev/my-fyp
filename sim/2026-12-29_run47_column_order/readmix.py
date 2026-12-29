"""Read mix of every input column on calibration text (18 of the 52 windows): m[p][j] = mean over tokens of x_j^2 / |x|^2 counted only when the ladder reads
column j with p planes (p = 1..4), for K = 1 / 2 / 4 at 2.7 / 3.2 / 3.5 b/w -> work/run47/readmix.npz.   usage: python3 readmix.py   (about 5 min)"""
from common47 import *
PT = ((1, 2.7), (2, 3.2), (4, 3.5))
if __name__ == "__main__":
    t0 = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b"); W = Q.W; _, cal = texts(); cal = cal[::3]; N, T = cal.shape; cs = Q.rope(T); S = {}
    def add(k, x):
        xi, _ = actq(x, 9); a0 = np.abs(xi).astype(np.int64); e = (xi * xi).astype(F); e /= e.sum(1, keepdims=True)
        for K, B in PT:
            a = a0.reshape(-1, K, x.shape[1]).sum(1); b = np.repeat(ladder_hw(a, B, 2 * (8 + int(np.log2(K))))[0], K, 0); m = np.stack([(e * (b == c))[4:].sum(0) for c in BITS]); S[f"{k}|{K}"] = S.get(f"{k}|{K}", 0) + m
    for i in range(0, N, 2):
        ids = cal[i:i + 2]; B = len(ids); h = W["embed"][ids].reshape(B * T, H)
        for l in range(NL):
            x = urms(h) * W[f"{l}.input_layernorm"]; add(f"{l}.qkv", x); a = attn(x @ W[f"{l}.qkv"], l, B, T, cs); add(f"{l}.o", a); h = h + a @ W[f"{l}.o"]
            x = urms(h) * W[f"{l}.post_attention_layernorm"]; add(f"{l}.gu", x); m = silu_mul(x @ W[f"{l}.gu"]); add(f"{l}.down", m); h = h + m @ W[f"{l}.down"]
        print(i, round(time.time() - t0), flush=True)
    np.savez(f"{W47}/readmix.npz", **S)
