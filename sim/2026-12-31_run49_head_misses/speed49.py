"""tok/s with the word-cluster head of Run 49 [sim: Run-39 engine model + Run-11 token model, real activations], next to the shared screen and the head of Run 48; layers and budgets as Run 47 / 48.
Tiles per pass = measured means (quality49.json) for K = 1 / 2 / 4, on the 13 windows (q) and on real answers (gen). Equal KL: layer budgets raised by (extra KL) / 0.16 per bit (slope of Run 47).
usage: python3 speed49.py acts ; python3 speed49.py  -> speed49.json"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, f"{HERE}/../2026-12-30_run48_cluster_head"); sys.argv, ARG = sys.argv[:1], sys.argv[1:]
from speed48 import *
import speed48 as S8
HERE = os.path.dirname(os.path.abspath(__file__))
def acts():
    """x codes of 3 x 8 tokens as acts.py of the A5 study, from the frozen windows"""
    Q.load(f"{ROOT}/models/qwen3-0.6b"); W = Q.W; z = json.load(open(f"{HERE}/ev13_ids.json")); ids = np.array([z["ids"][z["names"].index(n)][:264] for n in ("wiki0", "code0", "tech0")]); B, T = ids.shape; cs = Q.rope(T); h = W["embed"][ids].reshape(B * T, H); out = {}; k = np.concatenate([np.arange(b * T + 256, b * T + 264) for b in range(B)]); q = lambda x: actq(x[k], 10)[0].astype(np.int16)
    for l in range(NL):
        x = urms(h) * W[f"{l}.input_layernorm"]; out[f"{l}.qkv"] = q(x); a = attn(x @ W[f"{l}.qkv"], l, B, T, cs); out[f"{l}.o"] = q(a); h = h + a @ W[f"{l}.o"]
        x = urms(h) * W[f"{l}.post_attention_layernorm"]; out[f"{l}.gu"] = q(x); m = silu_mul(x @ W[f"{l}.gu"]); out[f"{l}.down"] = q(m); h = h + m @ W[f"{l}.down"]
    out["head"] = q(urms(h) * W["norm"]); np.savez_compressed(f"{WK}/acts.npz", **out)
if __name__ == "__main__":
    if ARG == ["acts"]: acts(); sys.exit()
    A = np.load(f"{WK}/acts.npz"); A = {k: A[k] for k in A.files}; QJ = json.load(open(f"{HERE}/quality49.json")); DR = json.load(open(f"{ROOT}/sim/2026-12-29_arch1_energy_basis/draft.json")); T = (0, 8, 16); lay = {}; out = {}
    V48 = {1: "old:1:128:3:512:d12", 2: "old:2:192:3:512:d12", 4: "old:4:256:3:512:d12"}; V49 = {1: "new:1:128:3:512:d12:next8+4", 2: "new:2:192:3:512:d10:next8+4", 4: "new:4:256:3:512:d10:next8+4"}; BS = {1: "base:1:1.5:512", 2: "base:2:1.8:512", 4: "base:4:2.1:512"}
    KL = lambda v, K: QJ[f"q|{v[K]}"]["kl_model"] - QJ[f"q|{BS[K]}"]["kl_model"]; TI = lambda s, v, K: QJ.get(f"{s}|{v[K]}", {}).get("tiles")
    cfg = [("shared screen", None, None, 0)] + [(f"{n}, {s}{', equal KL' if e else ''}", v, s, e) for n, v in (("Run 48", V48), ("Run 49", V49)) for s in ("q", "gen") for e in ((0, 1) if s == "q" else (0,))]
    for N in (1, 8):
        for nm, v, s, e in cfg:
            R = {}
            for K in (1, 2, 3, 4):
                k = 4 if K == 3 else K; x = max(0, KL(v, k)) / .16 if e else 0; ms = []; hm = []; mb = []
                if v: ti = TI(s, v, k) or np.sqrt(TI(s, v, 1) * TI(s, v, 4)); r2 = QJ[f"q|{v[k]}"]["rows2"]; sp = (256, max(8, int(round(ti / 8)) * 8) if N == 8 else int(round(ti)), 3.0, r2)
                for t in T:
                    ky = (N, K, t, round(x, 3))
                    if ky not in lay: lay[ky] = P.engine(A, t, K, N, bud={K: BL[K] + x})
                    l, hc, by, hby = lay[ky]; ho = 512
                    if v: hc, hby, _ = head(A["head"][t:t + 8], K, N, sp); ho = r2 / k
                    a, br = P.pass_ms(l, hc, K, N, ho=ho); ms.append(a); hm.append(br["head"]); mb.append((hby * N + ho * K * 1040) / 1e6)
                R[K] = dict(ms=float(np.mean(ms)), head_ms=float(np.mean(hm)), head_MB=float(np.mean(mb)), extra_bits=float(x), tiles=float(ti) if v else 594)
            rows = DR["K4|" + ("n1" if N == 1 else "n2")]; one = lambda rr: 1e3 * sum(r["tokens"] for r in rr) / sum(R[int(w)]["ms"] * c for r in rr for w, c in r["passes"].items()); each = {n: one([r for r in rows if r["name"] == n]) for n in {r["name"] for r in rows}}
            out[f"{N}|{nm}"] = dict(passes=R, one=one(rows), each=each); print(f"N {N} {nm:24s} one token per pass {1e3 / R[1]['ms']:.1f} tok/s | one user with lookup {one(rows):.1f} ({min(each.values()):.0f} to {max(each.values()):.0f}) | tiles {[round(R[k]['tiles']) for k in (1, 2, 4)]} head ms {[round(R[k]['head_ms'], 2) for k in (1, 2, 4)]} MB {[round(R[k]['head_MB'], 1) for k in (1, 2, 4)]} extra b/w {[round(R[k]['extra_bits'], 2) for k in (1, 2, 4)]}", flush=True)
    json.dump(out, open(f"{HERE}/speed49.json", "w"), indent=0)
