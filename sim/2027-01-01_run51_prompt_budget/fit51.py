"""Late-layer fill as in RidgeFill (arXiv 2611.09709): x_l = h_S + A_l h_S + b_l, closed form, fitted on the calibration text of Run 47 (52 x 512 tokens, first 4 of each left out).
Full-precision activations. usage: python3 fit51.py 14 18 21 -> work/run51/ridge_<S>.npz, fit51.json (share of the change x_l - h_S that the map explains, on 4 windows left out of the fit)"""
from prompt51 import *
if __name__ == "__main__":
    SS = [int(s) for s in sys.argv[1:]]; Q.load(f"{ROOT}/models/qwen3-0.6b"); W = Q.W; _, cal = texts(); N, L = cal.shape; cs = Q.rope(L); hold = np.zeros(N, bool); hold[[10, 25, 42, 49]] = True; t0 = time.time(); M = {}; E = {}; keep1 = np.arange(L) >= 4
    def states(ids):
        B = len(ids); h = W["embed"][ids].reshape(B * L, H); o = {}; k = np.tile(keep1, B)
        for l in range(NL):
            if l >= min(SS): o[l] = h[k]
            x = urms(h) * W[f"{l}.input_layernorm"]; h = h + attn(x @ W[f"{l}.qkv"], l, B, L, cs) @ W[f"{l}.o"]; h = h + silu_mul((urms(h) * W[f"{l}.post_attention_layernorm"]) @ W[f"{l}.gu"]) @ W[f"{l}.down"]
        return o
    idx = np.flatnonzero(~hold)
    for i in range(0, len(idx), 4):
        o = states(cal[idx[i:i + 4]])
        for S in SS:
            X = np.concatenate([o[S], np.ones((len(o[S]), 1), F)], 1); M[S] = M.get(S, 0) + (X.T @ X).astype(np.float64)
            for l in range(S + 1, NL): M[S, l] = M.get((S, l), 0) + (X.T @ (o[l] - o[S])).astype(np.float64)
        print(i, round(time.time() - t0), flush=True)
    sol = {}
    for S in SS:
        C = M[S].copy(); n = C[-1, -1]; mu = C[:H, -1] / n; C0 = C[:H, :H] - n * np.outer(mu, mu); C0[np.diag_indices(H)] += .03 * np.trace(C0) / H; ch = np.linalg.inv(C0); d = {}
        for l in range(S + 1, NL): my = M[S, l][-1] / n; A = ch @ (M[S, l][:H] - n * np.outer(mu, my)); d[f"A{l}"] = A.astype(F); d[f"b{l}"] = (my - mu @ A).astype(F)
        np.savez(f"{W51}/ridge_{S}.npz", **d); sol[S] = d
    o = states(cal[hold]); res = {}
    for S in SS:
        for l in range(S + 1, NL): dl = o[l] - o[S]; e = dl - o[S] @ sol[S][f"A{l}"] - sol[S][f"b{l}"]; res[f"{S}>{l}"] = [float((dl ** 2).sum() / (o[l] ** 2).sum()), float((e ** 2).sum() / (o[l] ** 2).sum())]
        print(S, {k: [round(x, 3) for x in v] for k, v in res.items() if k.startswith(f"{S}>")}, flush=True)
    json.dump(res, open(f"{HERE}/fit51.json", "w"), indent=0)
