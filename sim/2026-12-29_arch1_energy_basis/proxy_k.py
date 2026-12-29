"""Screen 3: K tokens share one column choice (one plane read serves K tokens). Output NMSE against bytes for K = 1..16.
Joint score of column j over the K tokens: max of |code|, sum of |code|, or rms; tokens = K consecutive tokens of one text ("seq") or
K different texts ("mix"). static = a fixed choice by calibration variance (the K -> infinity limit).  -> proxy_k.json"""
from ebasis import *
from proxy2 import gem
if __name__ == "__main__":
    Q.load(f"{ROOT}/models/qwen3-0.6b"); ev, cal = texts(); W = Q.W; T = 128; seqs = np.concatenate([np.stack([ev["wiki0"][:T], ev["wiki1"][:T], ev["wiki2"][:T], ev["code0"][:T], ev["code0"][256:256 + T], ev["tech0"][:T], ev["tech0"][256:256 + T], ev["wiki0"][256:256 + T]])]); B = len(seqs); cs = Q.rope(T); BS = Bases(); LS = (3, 14, 24); S = np.load(f"{WK}/moments.npz"); hs = {}; h = W["embed"][seqs].reshape(B * T, H)
    for l in range(max(LS) + 1):
        hs[l] = h; a = attn((urms(h) * W[f"{l}.input_layernorm"]) @ W[f"{l}.qkv"], l, B, T, cs); h = h + a @ W[f"{l}.o"]; h = h + silu_mul((urms(h) * W[f"{l}.post_attention_layernorm"]) @ W[f"{l}.gu"]) @ W[f"{l}.down"]
    pos = np.tile(np.arange(T), B); sel = pos >= 16; acc = {}; nm = lambda y, r: 100 * float(np.mean(((y - r) ** 2).sum(1) / (r * r).sum(1)))
    for l in LS:
        LW = LayerW(BS, "own", l, old=True); h = hs[l]; a = attn((urms(h) * LW.g1) @ W[f"{l}.qkv"], l, B, T, cs); co = np.repeat(LW.co.reshape(NK, HD), 2, 0).reshape(-1); h2 = h + a @ W[f"{l}.o"]; m = silu_mul((urms(h2) * LW.g2) @ W[f"{l}.gu"])
        sm = np.sqrt(np.array(S[f"{l}.down"])) * LW.cd; so = np.concatenate([np.repeat(np.sqrt(np.diag(S[f"{l}.o.{g}"]))[None], 2, 0).reshape(-1) for g in range(NK)]) * co
        X = {"qkv": (LW.u1(h), np.sqrt(np.diag(S[f"{l}.qkv"])) * LW.c1), "o": (a * co, so), "gu": (LW.u2(h2), np.sqrt(np.diag(S[f"{l}.gu"])) * LW.c2), "down": (m * LW.cd, sm)}
        for k, (x, sv) in X.items():
            x = x[sel].astype(F).reshape(B, T - 16, -1); d = x.shape[2]; w = LW.fpw[k]; q8, s = quant_prefix(w); D = {b: dec_prefix(q8, s, b) for b in BITS}
            for order in ("seq", "mix"):
                z = x.reshape(-1, d) if order == "seq" else x.transpose(1, 0, 2).reshape(-1, d); ref = z @ w; xi, sx = actq(z, 12); v = np.abs(xi)
                if order == "seq":
                    acc.setdefault((k, "old", 1, 3.0, "seq"), []).append(nm(gemv(z, LW.q[k], 3.0, .05, 8), ref))
                    st = np.round(sv / sv.max() * 2047)[None]
                    for bw in (2.5, 3.0, 3.5, 4.0): acc.setdefault((k, "static", 999, bw, "seq"), []).append(nm(gem(z, D, np.repeat(ladder_hw(st, bw, 22)[0], len(z), 0), 12), ref))
                for K in (1, 2, 4, 8, 16) if order == "seq" else (2, 4, 8):
                    vg = v.reshape(-1, K, d)
                    for rule, g in (("max", vg.max(1)), ("sum", vg.sum(1) / K), ("rms", np.sqrt((vg.astype(np.float64) ** 2).mean(1)))):
                        if K == 1 and rule != "max": continue
                        for bw in (2.5, 3.0, 3.5): acc.setdefault((k, rule, K, bw, order), []).append(nm(gem(z, D, np.repeat(ladder_hw(np.ceil(g).astype(np.int64), bw, 22)[0], K, 0), 12), ref))
        print("layer", l, flush=True)
    r = {"|".join(map(str, a)): float(np.mean(b)) for a, b in acc.items()}; json.dump(r, open(f"{HERE}/proxy_k.json", "w"), indent=0)
    print("NMSE %, mean of 3 layers; today's N3.0 at K = 1:", {k: round(r[f"{k}|old|1|3.0|seq"], 2) for k in ("qkv", "o", "gu", "down")})
    for k in ("qkv", "o", "gu", "down"):
        for order, rule in (("seq", "max"), ("seq", "sum"), ("seq", "rms"), ("mix", "max"), ("mix", "sum")):
            print(f"{k:4s} {order} {rule}", " | ".join(f"K{K}: " + " ".join(f"{r.get(f'{k}|{rule if K > 1 else 'max'}|{K}|{bw}|{order if K > 1 else 'seq'}', float('nan')):.2f}" for bw in (2.5, 3.0, 3.5)) for K in (1, 2, 4, 8, 16)))
        print(f"{k:4s} static 2.5/3/3.5/4:", " ".join(f"{r[f'{k}|static|999|{bw}|seq']:.2f}" for bw in (2.5, 3.0, 3.5, 4.0)), flush=True)
