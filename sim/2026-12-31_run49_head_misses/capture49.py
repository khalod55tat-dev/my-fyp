"""Hidden states before the LM head -> work/run49/h_*.npy (about 25 min on 2 CPUs).   usage: python3 capture49.py [ev13]     (ev13 = only the last set)
cal1 (52 windows of Run 48), cal2 (64 new), big (40 new held-out), gen (16 real outputs of gen.json, output positions only): full-precision layers.
ev13: full precision and through the shared-fetch ladder at 3.5 b/w, K = 4, A5 codes, hardware formats (as Run 48)."""
from texts49 import *
import gc
def fp(ids, T):
    B = len(ids); W = Q.W; cs = Q.rope(T); h = W["embed"][ids].reshape(B * T, H)
    for l in range(NL): h = h + attn((urms(h) * W[f"{l}.input_layernorm"]) @ W[f"{l}.qkv"], l, B, T, cs) @ W[f"{l}.o"]; h = h + silu_mul((urms(h) * W[f"{l}.post_attention_layernorm"]) @ W[f"{l}.gu"]) @ W[f"{l}.down"]
    return h.reshape(B, T, H)
if __name__ == "__main__":
    t0 = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b")
    if "ev13" not in sys.argv:
        R = json.load(open(f"{ROOT}/sim/2026-12-29_arch1_energy_basis/gen.json")); hs = []
        for r in R: s = np.array(r["prompt"] + r["out"][:-1]); hs.append(fp(s[None], len(s))[0, len(r["prompt"]) - 1:])
        np.save(f"{W49}/h_gen.npy", np.concatenate(hs)); print("gen", sum(map(len, hs)), round(time.time() - t0), "s", flush=True)
        for n in ("big", "cal2", "cal1"): ids = np.load(f"{W49}/ids_{n}.npy"); np.save(f"{W49}/h_{n}.npy", np.concatenate([fp(ids[i:i + 4], 512) for i in range(0, len(ids), 4)])); print(n, round(time.time() - t0), "s", flush=True)
    ids = np.load(f"{W49}/ids_ev13.npy"); names = json.load(open(f"{HERE}/ev13_ids.json"))["names"]; ot = KE.score; out = {"fp": [], "q": []}
    import kl47 as K7
    for i in range(0, 13, 5):
        got = {}; part = ids[i:i + 5]; KE.score = lambda hs, vs, st, t, a, b: got.update(fp=hs["FP"], q=hs[vs[0]["name"]]); nm = ["wiki0", "wiki1", "wiki2", "code0", "tech0"][:len(part)]
        K7.texts = lambda: (dict(zip(["wiki0", "wiki1", "wiki2", "code0", "tech0"], list(part) + [part[0]] * 5)), None); run(["raw:3.5:4"], "ev13.json")
        for k in out: out[k].append(got[k].reshape(5, 512, H)[:len(part)])
        print("ev13", i, round(time.time() - t0), "s", flush=True)
    for k in out: np.save(f"{W49}/h_{k}.npy", np.concatenate(out[k]))
