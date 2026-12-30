"""Final hidden states -> work/run48/: h_cal (52 calibration windows, FP), h_fp / h_q (13 held-out windows: 5 of the A5 study + 8 of Run 47; h_q = every layer through the
shared-fetch ladder at 3.5 b/w, K = 4, hardware formats, A5 codes).   usage: python3 capture.py   (about 12 min)"""
import os, sys
HERE48 = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(f"{HERE48}/../2026-12-29_run47_column_order"))
from kl47 import *
W48 = f"{ROOT}/work/run48"; os.makedirs(W48, exist_ok=True)
if __name__ == "__main__":
    t0 = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b"); W = Q.W; ev, cal = texts(); N, T = cal.shape; cs = Q.rope(T); out = []; A = {}
    for i in range(0, N, 4):
        ids = cal[i:i + 4]; B = len(ids); h = W["embed"][ids].reshape(B * T, H)
        for l in range(NL): h = h + attn((urms(h) * W[f"{l}.input_layernorm"]) @ W[f"{l}.qkv"], l, B, T, cs) @ W[f"{l}.o"]; h = h + silu_mul((urms(h) * W[f"{l}.post_attention_layernorm"]) @ W[f"{l}.gu"]) @ W[f"{l}.down"]
        out.append(h.reshape(B, T, H)); print("cal", i, round(time.time() - t0), flush=True)
    np.save(f"{W48}/h_cal.npy", np.concatenate(out)); np.save(f"{W48}/ids_cal.npy", cal); del out
    for tag, e in (("a", ev), ("b", more())):
        got = {}; KE.score = lambda hs, vs, st, t, ids, names: got.update(fp=hs["FP"], q=hs[vs[0]["name"]], ids=ids)
        run(["raw:3.5:4"], "kl_order.json" if tag == "a" else "more.json"); n = len(got["ids"])
        for k in ("fp", "q"): np.save(f"{W48}/h_{k}_{tag}.npy", got[k].reshape(n, T, H))
        np.save(f"{W48}/ids_{tag}.npy", got["ids"]); json.dump(list(e), open(f"{W48}/names_{tag}.json", "w")); print(tag, list(e), round(time.time() - t0), flush=True)
