"""tok/s and read statistics of the shared-fetch engine for each column order [sim: speed.py of the A5 study, i.e. Run-39 engine model + Run-11 token
model], real held-out activations. "oracle" = columns sorted by the planes this very fetch group reads: the best any order could do.
usage: python3 speed47.py -> speed47.json, speed47.log"""
from common47 import *
import speed as P
KINDS = ("raw", "rand", "heat", "normheat", "heatfree", "oracle")
def oracle(A, t, K, B=None):
    o = {}
    for k in A: b = P.plan_bits(A[k][t:t + 8], (P.HBUD if k == "head" else P.BUD)[K], K); o[k] = A[k][:, np.argsort(-b, kind="stable")]
    return o
def stats(A, t, K, h):
    n = by = one = 0
    for l in range(NL):
        for g, (do, _) in P.SH.items():
            nt = -(-do // 1024) if h == 1024 else 1
            for _, rd in P.reads(P.plan_bits(A[f"{l}.{g}"][t:t + 8], P.BUD[K], K), h, "plane"): n += nt * sum(f for f, _ in rd); by += nt * len(rd)
    return n, by
if __name__ == "__main__":
    Q.load(f"{ROOT}/models/qwen3-0.6b"); A0 = np.load(f"{WK}/acts.npz"); A0 = {k: A0[k] for k in A0.files}; out = {}
    for N in (1, 8):
        for K in (1, 4):
            for kind in KINDS:
                if kind != "oracle": O = orders(kind); A = {k: A0[k][:, O[k]] for k in A0}
                rs = []; st = []
                for t in (0, 8, 16):
                    a = oracle(A0, t, K) if kind == "oracle" else A; rs.append(P.engine(a, t, K, N)); st.append(stats(a, t, K, 1024 // N))
                full = [P.pass_ms(r[0], r[1], K, N) for r in rs]; pre = [P.pass_ms(r[0], 0.0, K, N, head=False)[0] for r in rs]
                o = dict(ms=float(np.mean([f[0] for f in full])), prefill_ms=float(np.mean(pre)), engine=float(np.mean([f[1]["engine"] for f in full])), head=float(np.mean([f[1]["head"] for f in full])), runs=float(np.mean([s[0] for s in st])), reads=float(np.mean([s[1] for s in st])),
                         per={g: float(np.mean([sum(d[g]["total"] for d in r[0]) for r in rs])) for g in GR}, MB=float(np.mean([r[2] * N for r in rs]) / 1e6))
                out[f"{N}|{K}|{kind}"] = o; b = out[f"{N}|{K}|raw"]
                print(f"N {N} K {K} {kind:9s} pass {o['ms']:.3f} ms ({b['ms'] / o['ms'] - 1:+.1%} tok/s) | prompt {K / o['prefill_ms'] * 1e3:.0f} tok/s ({b['prefill_ms'] / o['prefill_ms'] - 1:+.1%}) | engine {o['engine']:.2f} head {o['head']:.2f} ms | run starts {o['runs']:.0f} reads {o['reads']:.0f} | MB {o['MB']:.1f} | " + " ".join(f"{g} {v / b['per'][g] - 1:+.1%}" for g, v in o["per"].items()), flush=True)
    json.dump(out, open(f"{HERE}/speed47.json", "w"), indent=1)
