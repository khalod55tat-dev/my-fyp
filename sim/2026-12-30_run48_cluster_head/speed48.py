"""tok/s with the word-cluster head [sim: Run-39 engine model + Run-11 token model, real activations], same layers and budgets as Run 47 (2.6 / 3.1 / 3.3 / 3.4 b/w).
Head = (1) probe matrix, all tiles' probe vectors at 8 bits, tile height 256 (N = 8: 128); (2) tile choice: SEL; (3) P tiles of h rows at B b/w; (4) re-read of the union
of the K tokens' best rows at 8 bits.   usage: python3 speed48.py <spec1> <spec2> <spec4> <spec users>   spec = h:P:B:rows2 (rows2 = rows re-read per pass)   -> speed48.json, speed48.log"""
import sys, os
HERE48 = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.abspath(f"{HERE48}/../2026-12-29_arch1_energy_basis"))
from ebasis import *
import speed as P
NC = P.NC; SEL = lambda C, p: 500 if C > 200 else 250     # tile choice: list complete 410 to 470 cycles after job 2 starts in the RTL (594 tiles), counted as exposed
BL = {1: 2.6, 2: 3.1, 3: 3.3, 4: 3.4}
EQ = {1: 2.8, 2: 3.25, 3: 3.42, 4: 3.52}; UB = {0: 3.5, 1: 3.7}     # 'equal KL': layer budgets raised until they pay back the head's extra KL, 0.1 b/w per 0.016 KL (slope of Run 47 at K = 4) [est]
def job(x, B, K, rows, h):
    rd = P.reads(np.full(H, 8) if B >= 8 else P.plan_bits(x, B, K), h, "plane"); nt = -(-rows // h); return NC.sim_matrix_h(rd, H, nt, h, P.CFG)["t_done"], nt * NC.unit_bytes(rd)
def head(x, K, N, spec):
    """cycles without the re-read, bytes per unit, parts"""
    h, p, B, _ = spec; C = -(-V // h); a, ba = job(x, 8, K, -(-C // N), 256 if N == 1 else 128); s = SEL(-(-C // N), p // N); b, bb = job(x, B, K, p * h // N, h); return a + s + b, ba + bb, (a, s, b)
V = 151936
if __name__ == "__main__":
    sp = [tuple(float(v) if i == 2 else int(v) for i, v in enumerate(a.split(":"))) for a in sys.argv[1:5]]; S1, S2, S4, SU = sp; NEW = {1: S1, 2: S2, 3: S4, 4: S4}
    A = np.load(f"{WK}/acts.npz"); A = {k: A[k] for k in A.files}; DR = json.load(open(f"{ROOT}/sim/2026-12-29_arch1_energy_basis/draft.json")); T = (0, 8, 16); out = dict(spec=sp); lay = {}
    for N in (1, 8):
        for nm in ("shared screen", "clusters", "clusters, equal KL"):
            bl = EQ if "equal" in nm else BL; e = int("equal" in nm)
            R = {}
            for K in (1, 2, 3, 4):
                f = []; hb = 0; parts = []
                for t in T:
                    if (N, K, t, e) not in lay: lay[(N, K, t, e)] = P.engine(A, t, K, N, bud=bl)
                    l, hc, by, hby = lay[(N, K, t, e)]; ho = 512; pt = (0, 0, hc)
                    if nm != "shared screen": hc, hby, pt = head(A["head"][t:t + 8], K, N, NEW[K]); ho = NEW[K][3] / K
                    f.append(P.pass_ms(l, hc, K, N, ho=ho)); hb += (hby * N + ho * K * 1040) / 3e6; parts.append(pt)
                R[K] = dict(prefill=K * 1e3 / float(np.mean([P.pass_ms(lay[(N, K, t, e)][0], 0.0, K, N, head=False)[0] for t in T])), ms=float(np.mean([x[0] for x in f])), head_ms=float(np.mean([x[1]["head"] for x in f])), head_MB=hb, layers_MB=by * N / 1e6, br={k: float(np.mean([x[1][k] for x in f])) for k in f[0][1]}, parts=np.mean(parts, 0).tolist())
            u = []
            for t in T:
                l, hc, _, _ = P.engine(A, t, 4, N, bud={4: UB[e]}); ho = 512
                if nm != "shared screen": hc = head(A["head"][t:t + 8], 4, N, SU)[0]; ho = SU[3] / 4
                u.append(P.pass_ms(l, hc, 4, N, share_kv=False, ho=ho)[0])
            rows = DR["K4|" + ("n1" if N == 1 else "n2")]; one = lambda rr: 1e3 * sum(r["tokens"] for r in rr) / sum(R[int(w)]["ms"] * c for r in rr for w, c in r["passes"].items()); each = {n: one([r for r in rows if r["name"] == n]) for n in {r["name"] for r in rows}}
            out[f"{N}|{nm}"] = dict(passes=R, users=4e3 / float(np.mean(u)), one=one(rows), each=each)
            print(f"N {N} {nm:18s} | one token per pass {1e3 / R[1]['ms']:.1f} tok/s | prompt {R[4]['prefill']:.0f} | four users {4e3 / np.mean(u):.0f} | one user with lookup {one(rows):.1f} ({min(each.values()):.0f} to {max(each.values()):.0f}) | head ms K 1/2/4 " + " / ".join(f"{R[k]['head_ms']:.2f}" for k in (1, 2, 4)) + " | head MB " + " / ".join(f"{R[k]['head_MB']:.1f}" for k in (1, 2, 4)) + f" | pass ms {R[1]['ms']:.2f} / {R[4]['ms']:.2f} | parts K 4 (cycles) {[round(q) for q in R[4]['parts']]}", flush=True)
    json.dump(out, open(f"{HERE48}/speed48.json", "w"), indent=1)
