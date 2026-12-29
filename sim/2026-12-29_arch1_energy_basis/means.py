"""first moments of the same matrix inputs -> work/arch1/means.npz (about 5 min)"""
from ebasis import *
if __name__ == "__main__":
    t0 = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b"); _, cal = texts(); N, T = cal.shape; cs = Q.rope(T); S = {}; c = 0; W = Q.W
    for i in range(0, N, 2):
        ids = cal[i:i + 2]; B = len(ids); h = W["embed"][ids].reshape(B * T, H); keep = np.tile(np.arange(T) >= 1, B); c += int(keep.sum())
        def add(k, x): S[k] = S.get(k, 0) + x[keep].sum(0, dtype=np.float64)
        for l in range(NL):
            u = urms(h); add(f"{l}.qkv", u); a = attn((u * W[f"{l}.input_layernorm"]) @ W[f"{l}.qkv"], l, B, T, cs); add(f"{l}.o", a); h = h + a @ W[f"{l}.o"]
            u = urms(h); add(f"{l}.gu", u); m = silu_mul((u * W[f"{l}.post_attention_layernorm"]) @ W[f"{l}.gu"]); add(f"{l}.down", m); h = h + m @ W[f"{l}.down"]
        add("head", urms(h))
    np.savez(f"{WK}/means.npz", **{k: (v / c).astype(F) for k, v in S.items()}); print(c, round(time.time() - t0), "s")
    M = np.load(f"{WK}/moments.npz"); R = {k: float((S[k] / c) @ (S[k] / c) / (np.trace(M[k]) if M[k].ndim == 2 else M[k].sum())) for k in S if ".o" not in k}
    for g in ("qkv", "gu", "down"): print(g, "share of energy in the mean:", np.round([R[f"{l}.{g}"] for l in range(0, NL, 3)], 2))
