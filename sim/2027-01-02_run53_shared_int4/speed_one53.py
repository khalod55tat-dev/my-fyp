"""One user with text lookup, tuned INT4-class fixed reads against steered reads at the budgets of answers53.py [sim]. Same passes, shifts, head (Run 49, equal KL) and token model as speed50.py.
  steered +u : guess passes 3.0 + u (2.9, 2.7 for 3 and 2 words), single words 2.6 + u       fixed b : every pass at b bits, reading starts after the first group
usage: python3 speed_one53.py <u> ... -> speed_one53.json"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); US = [float(v) for v in sys.argv[1:]]; sys.argv = sys.argv[:1]; import speed53 as S5
from speed53 import *
def steered(A, t, K, N, B, sh):
    lay = []
    for l in range(NL):
        d = {}
        for g, (d_out, d_in) in SH.items():
            x = np.abs(A[f"{l}.{g}"][t:t + 8][:K]).astype(np.int64) >> np.array(sh[:K])[:, None]; pl = ladder_hw(x.sum(0)[None], B, 2 * (9 + int(np.ceil(np.log2(K)))), (0, 3, 6, 10))[0][0]; ntu, h = E39.split(d_out, N, "row"); r = NC.sim_matrix_h(P.reads(pl, h, "plane"), d_in, ntu, h, CF["same"]); d[g] = dict(total=r["t_done"], red_end=r["red_end"])
        lay.append(d)
    return lay
if __name__ == "__main__":
    A = np.load(f"{WK}/acts.npz"); A = {k: A[k] for k in A.files}; out = {}; SHF = [[0, 1, 1, 1]] * 2 + [[0] * 4] * 3; PB = {1: 2.6, 2: 2.7, 3: 2.9, 4: 3.0}
    for N in (1, 8):
        Q9 = S49[f"{N}|Run 49, q, equal KL"]["passes"]; PS = [p for r in GEN for p in passes(r, 4, 4, 1 if N == 1 else 2)]; n = sum(a + 1 for _, d, a, L in PS)
        ms = lambda lays, w: float(np.mean([(lambda x: x[0] - x[1].get("head", 0))(P.pass_ms(l, 0.0, w, N, ho=0)) for l in lays]) + Q9[str(w)]["head_ms"])
        for nm in [f"steered +{u:g}" for u in US] + ["fixed 4", "fixed 3"]:
            M = {}
            for c in (0, 2):
                for w in (1, 2, 3, 4): M[c, w] = ms([steered(A, t, w, N, PB[w] + float(nm.split("+")[1]), SHF[c]) for t in TOK] if nm[0] == "s" else [layers(A, t, w, N, int(nm[-1]), "none")[0] for t in TOK], w) if nm[0] == "s" or c == 0 else M[0, w]
            r = 1e3 * n / sum(M[0 if d and cls(L) < 2 else 2, 1 + len(d)] for _, d, a, L in PS); out[f"{N}|{nm}"] = dict(tok_s=r, pass_ms={f"{c}|{w}": v for (c, w), v in M.items()}); print(f"N {N} {nm:14s} {r:.1f} tok/s, pass of 4 {M[2, 4]:.2f} ms, single {M[2, 1]:.2f} ms", flush=True)
    json.dump(out, open(f"{HERE}/speed_one53.json", "w"), indent=0)
