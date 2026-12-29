"""LM head with a shared fetch: pass 1 screens all 151 936 rows at B bits per weight with one column choice for K tokens, pass 2 re-reads the
best 512 rows per token at 8 b. Metric: KL and top-1 against the FP head on FP hidden states (240 held-out positions).
bases: raw = today's columns; rot = head basis R (one extra 1024 x 1024 transform).  -> head_k.json"""
from ebasis import *
if __name__ == "__main__":
    Q.load(f"{ROOT}/models/qwen3-0.6b"); W = Q.W; ev, _ = texts(); ids = np.stack(list(ev.values())); B, T = ids.shape; cs = Q.rope(T); p = f"{WK}/h_FP.npy"
    if not os.path.exists(p):
        h = W["embed"][ids].reshape(B * T, H)
        for l in range(NL):
            h = h + attn((urms(h) * W[f"{l}.input_layernorm"]) @ W[f"{l}.qkv"], l, B, T, cs) @ W[f"{l}.o"]; h = h + silu_mul((urms(h) * W[f"{l}.post_attention_layernorm"]) @ W[f"{l}.gu"]) @ W[f"{l}.down"]
        np.save(p, h)
    h = np.load(p).reshape(B, T, H)[:, 304:352].reshape(-1, H); u = urms(h); E = W["embed"]; V = len(E); n = len(h); R = Bases().R("sub", NL, "qkv"); C = {}; t0 = time.time()
    var = [("raw", "old", 1, 2.0)] + [("raw", "lad", K, b) for K, bs in ((1, (1.0, 1.25, 1.5, 2.0)), (4, (1.5, 2.0, 2.5, 3.0)), (8, (2.0, 2.5, 3.0))) for b in bs] + [("rot", "lad", K, b) for K, bs in ((1, (.5, .75, 1.0, 1.5)), (4, (1.0, 1.5, 2.0)), (8, (1.5, 2.0))) for b in bs]
    zf = np.zeros((n, V), F); Z = {v: np.zeros((n, V), F) for v in var}; Z8 = {b: np.zeros((n, V), F) for b in ("raw", "rot")}; plan = {}
    for basis in ("raw", "rot"):
        g = W["norm"]; x = u * g
        if basis == "rot":                               # x = c * R^T u, rows of the head = E diag(g) R / c
            A = (E * g) @ R; c = np.sqrt((A * A).sum(0)); x = (u @ R) * c
        xi, sx = actq(x, 10); X8 = (xi * sx).astype(F)
        for v in var:
            if v[0] != basis: continue
            if v[1] == "old": q8, s8 = actq(x, 8); plan[v] = ((q8 * s8).astype(F), topn(np.abs(q8), 512) * 4)
            else:
                a = np.abs(xi).astype(np.int64).reshape(-1, v[2], H).sum(1); plan[v] = (X8, np.repeat(ladder_hw(a, v[3], 2 * (9 + int(np.log2(v[2]))))[0], v[2], 0))
        for r0 in range(0, V, 18992):
            blk = E[r0:r0 + 18992]; w = (blk if basis == "raw" else ((blk * g) @ R) / c).T.astype(F); q8, s = quant_prefix(w); D = {b: dec_prefix(q8, s, b) for b in BITS}
            if basis == "raw": zf[:, r0:r0 + 18992] = (u * g) @ blk.T; old4 = quant(w)[0]
            Z8[basis][:, r0:r0 + 18992] = X8 @ D[8]
            for v in plan:
                if v[0] == basis: xh, bits = plan[v]; Z[v][:, r0:r0 + 18992] = (xh * (bits > 0)) @ old4 if v[1] == "old" else sum((xh * (bits == b)) @ D[b] for b in BITS if (bits == b).any())
        print(basis, round(time.time() - t0), "s", flush=True)
    def lsm(z): z = z.astype(np.float64); z = z - z.max(1, keepdims=True); return z - np.log(np.exp(z).sum(1, keepdims=True))
    P = lsm(zf); out = {}
    for v in var:
        z = Z[v]; a = {}
        for k2 in (0, 256, 512, 1024):
            m = z.copy()
            if k2: t = np.argpartition(-z, k2, 1)[:, :k2]; np.put_along_axis(m, t, np.take_along_axis(Z8[v[0]], t, 1), 1)
            L = lsm(m); a[k2] = (float((np.exp(P) * (P - L)).sum(1).mean()), float((L.argmax(1) == P.argmax(1)).mean()))
        out["|".join(map(str, v))] = a; print(v, " ".join(f"K2={k}: KL {a[k][0]:.4f} top-1 {100 * a[k][1]:.1f}" for k in a), flush=True)
    json.dump(out, open(f"{HERE}/head_k.json", "w"), indent=0)
