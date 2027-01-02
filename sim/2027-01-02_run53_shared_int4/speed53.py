"""Speed of fixed-precision shared reads against the steered ladder [sim: Run-39 engine model + Run-11 token model, real x codes of 3 x 8 tokens, context 512; same rules as speed.py of the A5 study].
Fixed b bits: every column is read at b bits (columns that are zero for all K words too), so a tile group is one burst. Front-end: 'same' = the timing of the steered engine (careful), 'none' = no histogram and no
second pass, a group starts as soon as its x is there (bsf_fixplan). Mixed 3 = qkv and gate/up fixed at 3 bits, o and down steered at 3.0 b/w. Steered: steps 0, 2, 6, 10 for K > 1 and the old steps for K = 1.
prompt = K neighbouring words, no LM head, every layer in full; users = K different texts (own KV streams, shared-screen head); one user = text lookup with the head of Run 49 and the real passes of Run 50.
Mixed 4 / b = qkv and gate/up fixed at 4 bits, o and down steered at b.
usage: python3 speed53.py [configurations]  -> speed53.json (named configurations are added to the file)"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ARG = sys.argv[1:]; sys.argv = sys.argv[:1]; sys.path.insert(0, f"{HERE}/../2026-12-30_run48_cluster_head"); sys.path.insert(0, f"{HERE}/../2027-01-01_run50_guess_weights")
from speed48 import *
from passes50 import GEN, passes, cls
HERE = os.path.dirname(os.path.abspath(__file__)); NC, E39, SH = P.NC, P.E39, P.SH; CF = {"same": P.CFG, "none": dict(P.CFG, hist_fused=True, p2=4096)}
S49 = json.load(open(f"{HERE}/../2026-12-31_run49_head_misses/speed49.json")); TOK = (0, 8, 16)
def pbits(xg, B, K):
    a = np.abs(xg[:K]).astype(np.int64).sum(0)[None]; return ladder_hw(a, B, 2 * (9 + int(np.ceil(np.log2(K)))), (0, 3, 6, 10) if K == 1 else (0, 2, 6, 10))[0][0]
def fixed(d_in, h, b):
    """reads of one tile: scales, then one burst of 128 columns x h rows x b bits per group"""
    o = []
    for g in range(d_in // G):
        rd = [(1, max(64, min(256, h - k))) if k == 0 else (0, min(256, h - k)) for k in range(0, h, 256)]; n = G * h * b // 8; f = 1
        while n > 0: x = min(256, n); rd.append((f, max(64, x))); f = 0; n -= x
        o.append((g, rd))
    return o
def layers(A, t, K, N, fmt, fe="same"):
    lay, by = [], 0
    for l in range(NL):
        d = {}
        for g, (d_out, d_in) in SH.items():
            ntu, h = E39.split(d_out, N, "row"); q = fmt[g in ("o", "down")] if isinstance(fmt, tuple) else fmt; pg = fixed(d_in, h, q) if isinstance(q, int) else P.reads(pbits(A[f"{l}.{g}"][t:t + 8], q, K), h, "plane"); r = NC.sim_matrix_h(pg, d_in, ntu, h, CF[fe if isinstance(q, int) else "same"]); d[g] = dict(total=r["t_done"], red_end=r["red_end"]); by += ntu * NC.unit_bytes(pg)
        lay.append(d)
    return lay, by * N / 1e6
if __name__ == "__main__":
    A = np.load(f"{WK}/acts.npz"); A = {k: A[k] for k in A.files}; out = {}
    ARG_ = ARG; cfg = [("steered 3.4", 3.4, "same"), ("steered 3.0", 3.0, "same"), ("steered 4.0", 4.0, "same"), ("fixed 4", 4, "same"), ("fixed 4, no front-end", 4, "none"), ("fixed 3", 3, "same"), ("fixed 3, no front-end", 3, "none"), ("mixed 3", (3, 3.0), "none"), ("steered 3.7", 3.7, "same"), ("mixed 4 / 3.4", (4, 3.4), "none"), ("mixed 4 / 3.0", (4, 3.0), "none")]
    if ARG_: cfg = [c for c in cfg if c[0] in ARG_]; out = json.load(open(f"{HERE}/speed53.json"))
    for N in (1, 8):
        hd = {K: np.mean([P.engine(A, t, K, N)[1] for t in TOK]) for K in (1, 2, 4, 8)}; Q9 = S49[f"{N}|Run 49, q, equal KL"]["passes"]; PS = [p for r in GEN for p in passes(r, 4, 4, 1 if N == 1 else 2)]
        k1 = [layers(A, t, 1, N, 3.0) for t in TOK]; one1 = np.mean([P.pass_ms(l, 0.0, 1, N, ho=0)[0] - P.pass_ms(l, 0.0, 1, N, ho=0)[1].get("head", 0) for l, _ in k1]) + Q9["1"]["head_ms"]
        for nm, f, fe in cfg:
            R = {}
            for K in (1, 2, 3, 4, 8):
                ls = [layers(A, t, K, N, f, fe) for t in TOK]; pr = np.mean([P.pass_ms(l, 0.0, K, N, head=False)[0] for l, _ in ls]); o = dict(prompt=K / pr * 1e3, pass_ms=float(pr), MB=float(np.mean([b for _, b in ls])), engine_ms=float(np.mean([P.pass_ms(l, 0.0, K, N, head=False)[1]["engine"] for l, _ in ls])))
                if K in hd: o["users"] = K / np.mean([P.pass_ms(l, hd[K], K, N, share_kv=False)[0] for l, _ in ls]) * 1e3
                if K < 8: a = [P.pass_ms(l, 0.0, K, N, ho=0) for l, _ in ls]; o["one_ms"] = float(np.mean([x[0] - x[1].get("head", 0) for x in a]) + Q9[str(K)]["head_ms"])
                R[K] = {k: float(v) for k, v in o.items()}
            n = sum(a + 1 for _, d, a, L in PS); ms = lambda s1: sum((one1 if s1 and not d else R[1 + len(d)]["one_ms"]) for _, d, a, L in PS)
            R["lookup"] = 1e3 * n / ms(False); R["lookup, single passes steered 3.0"] = 1e3 * n / ms(True); out[f"{N}|{nm}"] = R
            print(f"N {N} {nm:22s} " + " | ".join(f"K {K} prompt {R[K]['prompt']:.0f}" + (f" users {R[K]['users']:.0f}" if "users" in R[K] else "") + f" {R[K]['MB']:.0f} MB {R[K]['engine_ms']:.2f} ms" for K in (1, 2, 4, 8)) + f" | lookup {R['lookup']:.1f} / {R['lookup, single passes steered 3.0']:.1f}", flush=True)
    json.dump(out, open(f"{HERE}/speed53.json", "w"), indent=0)
