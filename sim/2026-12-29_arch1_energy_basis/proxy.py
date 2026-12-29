"""Fast screen: output NMSE of single matrices on held-out FP activations, per basis, budget B, 8-bit share r and x width.
usage: python3 proxy.py  -> proxy.json"""
from ebasis import *
if __name__ == "__main__":
    Q.load(f"{ROOT}/models/qwen3-0.6b"); ev, _ = texts(); ids = np.stack([ev["wiki0"], ev["code0"]]); B, T = ids.shape; cs = Q.rope(T); BS = Bases(); LS = (2, 9, 16, 23)
    hs = {}; h = Q.W["embed"][ids].reshape(B * T, H)
    for l in range(24):
        if l in LS: hs[l] = h
        h = Q.block(h.reshape(B, T, H), l, lambda x, w, n: x @ w, cs).reshape(B * T, H) if h.ndim == 2 else h
    out = {}; sel = np.arange(B * T) % T >= 16; nm = lambda y, r: float(((y - r) ** 2).sum() / (r * r).sum())
    for kind in ("raw", "own", "glob", "seg7", "layer", "sub"):
        t0 = time.time(); acc = {}
        for l in LS:
            LW = LayerW(BS, kind, l); h = hs[l]; x = LW.u1(h); W = Q.W; y = (urms(h) * LW.g1) @ W[f"{l}.qkv"]; a = attn(y, l, B, T, cs)
            xo = a if kind == "raw" else (a if LW.Rv is None else np.einsum("tigk,gkm->tigm", a.reshape(-1, NK, 2, HD).transpose(0, 2, 1, 3), LW.Rv, optimize=True).transpose(0, 2, 1, 3).reshape(-1, 2048)) * np.repeat(LW.co.reshape(NK, HD), 2, 0).reshape(-1)
            h2 = h + a @ W[f"{l}.o"]; x2 = LW.u2(h2); m = silu_mul((urms(h2) * LW.g2) @ W[f"{l}.gu"]); xd = m if kind == "raw" else m * LW.cd
            for k, xx in (("qkv", x), ("o", xo), ("gu", x2), ("down", xd)):
                xx = xx[sel].astype(F); w4, w8 = LW.q[k]
                # reference = the 8 b weights with float x: isolates selection, 4 b and x quantisation (8 b weight error itself is about 5e-5)
                ref = xx @ w8
                for xb in (8, 10, 12):
                    for bw, r in ((3.0, .05), (3.0, .15), (3.0, .3), (2.0, .05), (2.0, .15), (2.0, .3), (2.0, .5), (1.5, .15), (1.5, .3), (1.5, .5), (1.0, .3), (1.0, .5)):
                        if xb != 8 and r not in (.15, .3): continue
                        acc.setdefault((k, bw, r, xb), []).append(nm(gemv(xx, (w4, w8), bw, r, xb), ref))
                acc.setdefault((k, "I4", 0, 8), []).append(nm((lambda q: (q[0] * q[1]).astype(F))(actq(xx, 8)) @ w4, ref))
        for (k, bw, r, xb), v in acc.items(): out[f"{kind}|{k}|{bw}|{r}|{xb}"] = float(np.mean(v))
        print(f"\n{kind}  ({time.time() - t0:.0f} s)   NMSE %")
        for k in ("qkv", "o", "gu", "down"):
            g = lambda bw, r, xb: 100 * out[f"{kind}|{k}|{bw}|{r}|{xb}"]
            print(f"  {k:4s} I4 {g('I4', 0, 8):5.2f} | 3.0: " + " ".join(f"{g(3.0, r, 8):5.2f}" for r in (.05, .15, .3)) + " | 2.0: " + " ".join(f"{g(2.0, r, 8):5.2f}" for r in (.05, .15, .3, .5)) + f" (x12 {g(2.0, .3, 12):5.2f})" + " | 1.5: " + " ".join(f"{g(1.5, r, 8):5.2f}" for r in (.15, .3, .5)) + f" (x12 {g(1.5, .3, 12):5.2f})" + " | 1.0: " + " ".join(f"{g(1.0, r, 8):5.2f}" for r in (.3, .5)) + f" (x12 {g(1.0, .3, 12):5.2f})", flush=True)
    json.dump(out, open(f"{HERE}/proxy.json", "w"), indent=0)
