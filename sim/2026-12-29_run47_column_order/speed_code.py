"""tok/s with the read-aware codes: same engine, same model as speed.py, only the budgets change (equal quality, budgets from kl_code*.json).
usage: python3 speed_code.py <K=1> <K=2> <K=3> <K=4> <K=4 users> -> speed_code.json, speed_code.log"""
from common47 import *
import speed as P
if __name__ == "__main__":
    b1, b2, b3, b4, bu = map(float, sys.argv[1:6]); NEW = {1: b1, 2: b2, 3: b3, 4: b4}; OLD = {k: P.BUD[k] for k in NEW}; A = np.load(f"{WK}/acts.npz"); A = {k: A[k] for k in A.files}; DR = json.load(open(f"{WK}/../../sim/2026-12-29_arch1_energy_basis/draft.json")); out = dict(budget_old=OLD, budget_new=NEW, users=[3.6, bu]); T = (0, 8, 16)
    for N in (1, 8):
        base = P.T39.token("Qwen3-0.6B", "N3.0", 1, "row", "run9", 512, None) if N == 1 else P.A4.token("Qwen3-0.6B", "N3.0", N, "P3")
        out[f"{N}|today"] = base["tok_s"]
        for nm, bud, us in (("A5", OLD, 3.6), ("codes", NEW, bu)):
            R = {}
            for K in (1, 2, 3, 4):
                rs = [P.engine(A, t, K, N, bud=bud) for t in T]; f = [P.pass_ms(r[0], r[1], K, N) for r in rs]; R[K] = dict(ms=float(np.mean([x[0] for x in f])), prefill=K * 1e3 / float(np.mean([P.pass_ms(r[0], 0.0, K, N, head=False)[0] for r in rs])), br={k: float(np.mean([x[1][k] for x in f])) for k in f[0][1]}, MB=rs[0][2] * N / 1e6)
            ru = [P.engine(A, t, 4, N, bud={4: us}) for t in T]; users = 4e3 / float(np.mean([P.pass_ms(r[0], r[1], 4, N, share_kv=False)[0] for r in ru]))
            rows = DR["K4|" + ("n1" if N == 1 else "n2")]; one = lambda rr: 1e3 * sum(r["tokens"] for r in rr) / sum(R[int(w)]["ms"] * c for r in rr for w, c in r["passes"].items()); each = {n: one([r for r in rows if r["name"] == n]) for n in {r["name"] for r in rows}}
            out[f"{N}|{nm}"] = dict(passes=R, users=users, one=one(rows), each=each)
            print(f"N {N} {nm:5s} | one token per pass {1e3 / R[1]['ms']:.1f} tok/s | prompt K = 4 {R[4]['prefill']:.0f} | four users {users:.0f} | one user with lookup {one(rows):.1f} ({min(each.values()):.0f} to {max(each.values()):.0f}) | pass K = 4 {R[4]['ms']:.2f} ms, layers {R[4]['MB']:.0f} MB {({k: round(v, 2) for k, v in R[4]['br'].items()})}", flush=True)
    json.dump(out, open(f"{HERE}/speed_code.json", "w"), indent=1)
