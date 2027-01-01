"""tok/s for one user with text lookup, when guess passes carry shifts and budgets per match class [sim: Run-39 engine model + Run-11 token model; real x codes].
Same layers, head (Run 49) and 'equal KL' convention as speed49.py; the passes are the real ones of passes50.py.
usage: python3 speed50.py <name@shifts@budgets[@mx4]> ...   (same form as kl50.py; the first is the baseline)  -> speed50.json"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, f"{HERE}/../2026-12-30_run48_cluster_head"); ARG = sys.argv[1:]; sys.argv = sys.argv[:1]
from speed48 import *
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); from passes50 import GEN, passes, cls
S49 = json.load(open(f"{HERE}/../2026-12-31_run49_head_misses/speed49.json")); SH = [0] * 8; JS = 0
def pb(xg, B, K):
    a = np.abs(xg[:K]).astype(np.int64) >> np.array(SH[:K])[:, None]; a = ((a.max(0) + a.sum(0)) >> 1 if JS else a.sum(0))[None]; return ladder_hw(a, B, 2 * (9 + int(np.ceil(np.log2(K)))))[0][0]
P.plan_bits = pb
def main():
    global SH, JS
    A = np.load(f"{WK}/acts.npz"); A = {k: A[k] for k in A.files}; out = {}; memo = {}
    for N, nmin in ((1, 1), (8, 2)):
        Q9 = S49[f"{N}|Run 49, q, equal KL"]["passes"]; PS = {(r["name"], r["mode"]): passes(r, 4, 4, nmin) for r in GEN}; base = None
        for s in ARG:
            p = s.split("@"); JS = int(len(p) > 3); g = p[1].split(","); g = g * 5 if len(g) == 1 else g; b = [float(v) for v in p[2].split(",")]; b = b * 5 if len(b) == 1 else b; ms = {}; mb = {}
            for c in range(-1, 5):
                for w in ((1,) if c < 0 else (2, 3, 4)):
                    sh = [0] * 8 if c < 0 else [int(q) for q in g[c].ljust(8, g[c][-1])]; B = BL[w] + (0 if c < 0 else b[c] - BL[4]); ex = Q9[str(w)]["extra_bits"]; ky = (JS, N, w, tuple(sh[:w]), round(B + ex, 3))
                    if ky not in memo:
                        t_ = []; m_ = []
                        for t in (0, 8, 16):
                            SH = sh; l, _, by, _ = P.engine(A, t, w, N, bud={w: B + ex}); hm = Q9[str(w)]["head_ms"]; x, br = P.pass_ms(l, 0.0, w, N, ho=0); t_.append(x - br.get("head", 0) + hm); m_.append(by * N / 1e6)
                        memo[ky] = (float(np.mean(t_)), float(np.mean(m_)))
                    ms[c, w], mb[c, w] = memo[ky]
            def rate(sel): n = t = y = 0; [(n := n + a + 1, t := t + ms[cls(L) if d else -1, 1 + len(d)], y := y + mb[cls(L) if d else -1, 1 + len(d)]) for k, v in PS.items() if sel(k) for _, d, a, L in v]; return 1e3 * n / t, y / n
            one, mbt = rate(lambda k: True); each = {n: rate(lambda k: k[0] == n)[0] for n in dict.fromkeys(k[0] for k in PS)}; hf = {m: rate(lambda k: k[1] == m)[0] for m in ("greedy", "sampled")}; base = base or one
            out[f"{N}|{p[0]}"] = dict(spec=s, tok_s=one, each=each, half=hf, layers_MB_per_token=mbt, pass_ms={f"{c}|{w}": v for (c, w), v in ms.items()})
            print(f"N {N} {p[0]:14s} {one:6.1f} tok/s ({one / base - 1:+.1%}) layers {mbt:.1f} MB per token | pass ms, width 4 by match " + " ".join(f"{ms[c, 4]:.2f}" for c in range(5)) + " | " + " ".join(f"{k} {v:.0f}" for k, v in each.items()) + f" | greedy {hf['greedy']:.1f} sampled {hf['sampled']:.1f}", flush=True)
    json.dump(out, open(f"{HERE}/speed50.json", "w"), indent=0)
if __name__ == "__main__": main()
