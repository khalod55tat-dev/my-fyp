"""How often the ladder reads each input column (calibration text only: 40 wiki + 12 code windows of 512 tokens, none of them scored later)
-> work/run47/heat.npz: per matrix the mean planes per column (K = 4, 3.5 b/w, 9-bit x) and the mean log2 joint score.
usage: python3 heat.py      (FP forward pass, about 5 min)"""
from common47 import *
if __name__ == "__main__":
    t0 = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b"); W = Q.W; _, cal = texts(); N, T = cal.shape; cs = Q.rope(T); K = 4; pl = {}; lg = {}; n = 0
    def add(k, x, B=3.5):
        xi, _ = actq(x, 9); a = np.abs(xi).astype(np.int64).reshape(-1, K, x.shape[1]).sum(1)[1:]          # first group holds position 0 of window 1 only; harmless
        b, _, _ = ladder_hw(a, B, 20); pl[k] = pl.get(k, 0) + (b // 2).sum(0).astype(np.float64); lg[k] = lg.get(k, 0) + np.log2(a + 1.0).sum(0); cnt[k] = cnt.get(k, 0) + len(a)
    cnt = {}
    for i in range(0, N, 2):
        ids = cal[i:i + 2]; B = len(ids); h = W["embed"][ids].reshape(B * T, H)
        for l in range(NL):
            x = urms(h) * W[f"{l}.input_layernorm"]; add(f"{l}.qkv", x); a = attn(x @ W[f"{l}.qkv"], l, B, T, cs); add(f"{l}.o", a); h = h + a @ W[f"{l}.o"]
            x = urms(h) * W[f"{l}.post_attention_layernorm"]; add(f"{l}.gu", x); m = silu_mul(x @ W[f"{l}.gu"]); add(f"{l}.down", m); h = h + m @ W[f"{l}.down"]
        add("head", urms(h) * W["norm"], 2.1); print(i, round(time.time() - t0), flush=True)
    np.savez(f"{W47}/heat.npz", **{f"pl.{k}": v / cnt[k] for k, v in pl.items()}, **{f"lg.{k}": v / cnt[k] for k, v in lg.items()})
