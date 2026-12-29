"""x codes (10-bit signed, today's basis) of 3 groups of 8 consecutive tokens (wiki, code, notes) for every matrix input -> work/arch1/acts.npz"""
from ebasis import *
if __name__ == "__main__":
    Q.load(f"{ROOT}/models/qwen3-0.6b"); W = Q.W; ev, _ = texts(); ids = np.stack([ev["wiki0"][:264], ev["code0"][:264], ev["tech0"][:264]]); B, T = ids.shape; cs = Q.rope(T); h = W["embed"][ids].reshape(B * T, H); out = {}; k = np.concatenate([np.arange(b * T + 256, b * T + 264) for b in range(B)])
    q = lambda x: actq(x[k], 10)[0].astype(np.int16)
    for l in range(NL):
        x = urms(h) * W[f"{l}.input_layernorm"]; out[f"{l}.qkv"] = q(x); a = attn(x @ W[f"{l}.qkv"], l, B, T, cs); out[f"{l}.o"] = q(a); h = h + a @ W[f"{l}.o"]
        x = urms(h) * W[f"{l}.post_attention_layernorm"]; out[f"{l}.gu"] = q(x); m = silu_mul(x @ W[f"{l}.gu"]); out[f"{l}.down"] = q(m); h = h + m @ W[f"{l}.down"]
    out["head"] = q(urms(h) * W["norm"]); np.savez_compressed(f"{WK}/acts.npz", **out); print("ok", len(out))
