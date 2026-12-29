"""Screen 2: output NMSE of single matrices on held-out activations for basis x mean shift x weight code x tier rule.
usage: python3 proxy2.py [kinds]  -> proxy2.json"""
from ebasis import *
def gem(x, D, bits, xb=8):
    if xb: xi, sx = actq(x, xb); xh = (xi * sx).astype(F)
    else: xh = x
    return sum(((xh * (bits == b)) @ D[b]) for b in D if (bits == b).any())
if __name__ == "__main__":
    Q.load(f"{ROOT}/models/qwen3-0.6b"); ev, _ = texts(); ids = np.stack([ev["wiki0"][:256], ev["code0"][:256]]); B, T = ids.shape; cs = Q.rope(T); BS = Bases(); LS = (3, 14, 24); MU = np.load(f"{WK}/means.npz"); W = Q.W
    hs = {}; h = W["embed"][ids].reshape(B * T, H)
    for l in range(max(LS) + 1):
        hs[l] = h; a = attn((urms(h) * W[f"{l}.input_layernorm"]) @ W[f"{l}.qkv"], l, B, T, cs); h = h + a @ W[f"{l}.o"]; h = h + silu_mul((urms(h) * W[f"{l}.post_attention_layernorm"]) @ W[f"{l}.gu"]) @ W[f"{l}.down"]
    sel = np.arange(B * T) % T >= 16; nm = lambda y, r: 100 * float(((y - r) ** 2).sum() / (r * r).sum()); out = {}
    kinds = sys.argv[1:] or ["own", "glob", "seg7", "layer", "sub"]
    for kind in kinds:
        t0 = time.time(); acc = {}
        for l in LS:
            LW = LayerW(BS, kind, l); h = hs[l]; a = attn((urms(h) * LW.g1) @ W[f"{l}.qkv"], l, B, T, cs); rv = lambda a: a if LW.Rv is None else np.einsum("tigk,gkm->tigm", a.reshape(-1, NK, 2, HD).transpose(0, 2, 1, 3), LW.Rv, optimize=True).transpose(0, 2, 1, 3).reshape(-1, 2048)
            co = np.repeat(LW.co.reshape(NK, HD), 2, 0).reshape(-1); h2 = h + a @ W[f"{l}.o"]; m = silu_mul((urms(h2) * LW.g2) @ W[f"{l}.gu"]); rt = lambda v, R: v if R is None else v @ R
            X = {"qkv": (LW.u1(h), rt(MU[f"{l}.qkv"], LW.R1) * LW.c1), "o": (rv(a) * co, rv(MU[f"{l}.o"][None])[0] * co), "gu": (LW.u2(h2), rt(MU[f"{l}.gu"], LW.R2) * LW.c2), "down": (m * LW.cd, MU[f"{l}.down"] * LW.cd)}
            for k, (x, mu) in X.items():
                x = x[sel].astype(F); w = LW.fpw[k]; ref = x @ w; add = lambda nme, y: acc.setdefault((k, nme), []).append(nm(y, ref)); w4, w8 = LW.q[k]
                q8, s = quant_prefix(w); D = {b: dec_prefix(q8, s, b) for b in (2, 4, 6, 8)}
                for sh in (0, 1):
                    z = (x - mu).astype(F) if sh else x; y0 = (mu @ w)[None] if sh else 0; v = np.abs(actq(z, 8)[0]); vf = np.abs(actq(z, 12)[0]) / 16
                    add(f"I4|{sh}", y0 + (np.float32(actq(z, 8)[1]) * actq(z, 8)[0]).astype(F) @ w4); add(f"P4|{sh}", y0 + gem(z, D, np.full(z.shape, 4)))
                    for bw in (3.0, 2.0, 1.5, 1.0):
                        r = .05 if bw >= 2 else .15; f = bw / (4 + 4 * r); mh = topn(v, int(r * f * z.shape[1])); mt = topn(v, int(f * z.shape[1])); bits = 4 * mt.astype(int) + 4 * mh
                        add(f"old{bw}|{sh}", y0 + gem(z, {4: w4, 8: w8}, bits)); add(f"new84{bw}|{sh}", y0 + gem(z, D, bits))
                        for nme, vv, xb, ra, bi in (("L8642", v, 8, (1, 2.5, 8.7, 33), (2, 4, 6, 8)), ("L842", v, 8, (1, 2.5, 16), (2, 4, 8)), ("L8642x12", vf, 12, (1, 2.5, 8.7, 33), (2, 4, 6, 8))): add(f"{nme}_{bw}|{sh}", y0 + gem(z, D, ladder(vv, bw, ra, bi), xb))
        print(f"\n{kind} ({time.time() - t0:.0f} s)  NMSE % of the matrix output, mean of layers {LS}; shift 0 / 1")
        for k in ("qkv", "o", "gu", "down"):
            g = lambda n: "/".join(f"{np.mean(acc[(k, f'{n}|{s}')]):5.2f}" for s in (0, 1)); print(f"  {k:4s} dense I4 {g('I4')} P4 {g('P4')}")
            for bw in (3.0, 2.0, 1.5, 1.0): print(f"       {bw}: old {g(f'old{bw}')} | new code, {{8,4}} {g(f'new84{bw}')} | ladder 842 {g(f'L842_{bw}')} | 8642 {g(f'L8642_{bw}')} | x12 {g(f'L8642x12_{bw}')}", flush=True)
        out.update({f"{kind}|{a}|{b}": float(np.mean(v)) for (a, b), v in acc.items()}); json.dump(out, open(f"{HERE}/proxy2.json", "w"), indent=0)
