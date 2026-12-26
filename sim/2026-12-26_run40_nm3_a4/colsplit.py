"""Run 40 E1b: o and down split by input columns over the units (A4 placement P4, Megatron-style) [meas, real
Qwen3-0.6B weights, the Run-7 N3.0 datapath model].

P4 = P3 + o and down split by INPUT columns: with head-aligned qkv rows (P2) unit u already holds the attention output
of its heads, and with gate / up row pairing (P3) it holds SiLU(g)*u of its rows; these are exactly the o / down input
columns of the unit. So o / down need no broadcast of their input; each unit returns a partial y (H values) and the host
adds N partials. Cost: the unit's front-end sees only its slice, so the INT8 scale and the budget-exact column choice
are per slice (same fraction of columns, f*d/N per slice) instead of per whole vector.
Variants (all with N3.0 weights at every matrix, RTN, run7lib datapath; reference = FP model):
  N3.0          spec: one INT8 scale and one budget scan per token over the whole input vector
  P4-fp32       o / down: 8 slices, per-slice INT8 scale + per-slice scan, partials summed in fp32
  P4-fp16       the same, every partial rounded to fp16 before the host sum (link format)
Text: Run-7 windows: 8 wiki + 4 code windows of 128 tokens, positions 4..127.
usage (repo root): python3 sim/2026-12-26_run40_nm3_a4/colsplit.py -> colsplit.json"""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/sim/2026-12-06_run7_qwen3_perlayer"); import run7lib as R
Q = R.Q; Q.load(f"{ROOT}/models/qwen3-0.6b")
D = np.load(f"{ROOT}/work/data/run7_seqs.npz"); SETS = {"wiki": D["wiki"], "code": D["code"]}
P0 = 4; NU = 8


def split_apply(x, w, name, f16):
    d = x.shape[1]; s = d // NU; y = np.zeros((x.shape[0], w.shape[1]), np.float32)
    W4, W8 = R.deq(name, w, True); tset, B, r = R.MENU["N3.0"]; f = B / (4 + 4 * r)
    for u in range(NU):
        xs = x[:, u * s:(u + 1) * s]; xi, sx = R.actq(xs); xh = (xi * sx).astype(np.float32)
        mh, mt = R.scan(R.bins(np.abs(xi)), (int(round(r * f * s)), int(round(f * s))))
        p = (xh * mh) @ W8[u * s:(u + 1) * s] + (xh * (mt & ~mh)) @ W4[u * s:(u + 1) * s]
        y += p.astype(np.float16).astype(np.float32) if f16 else p
    return y

def make(var):
    if var == "N3.0": return lambda x, w, nm: R.apply(x, w, nm, "N3.0")
    f16 = var.endswith("fp16")
    def lin(x, w, nm):
        if nm.endswith(".o") or nm.endswith(".down"): return split_apply(x, w, nm, f16)
        return R.apply(x, w, nm, "N3.0")
    return lin

VARS = ["N3.0", "P4-fp32", "P4-fp16"]
lsm = lambda h: Q.logsoftmax((h @ Q.W["embed"].T).astype(np.float32))

if __name__ == "__main__":
    res = {}; t0 = time.time()
    for sname, seqs in SETS.items():
        for wi in range(len(seqs)):
            ids = seqs[wi:wi + 1]; ref = lsm(Q.hidden(ids)[0])[P0:]
            for var in VARS:
                lp = lsm(Q.hidden(ids, make(var))[0])[P0:]
                if var == "N3.0": lb = lp
                kl = (np.exp(ref) * (ref - lp)).sum(-1); t1 = lp.argmax(-1) == ref.argmax(-1)
                klb = (np.exp(lb) * (lb - lp)).sum(-1); tb = lp.argmax(-1) == lb.argmax(-1)
                rr = res.setdefault(var, {}).setdefault(sname, {"kl": [], "top1": [], "kl_n3": [], "top1_n3": []})
                rr["kl"] += kl.tolist(); rr["top1"] += t1.astype(int).tolist()
                rr["kl_n3"] += klb.tolist(); rr["top1_n3"] += tb.astype(int).tolist()
            print(sname, wi, "%.0fs" % (time.time() - t0),
                  {v: round(float(np.mean(res[v][sname]["kl"])), 4) for v in VARS}, flush=True)
    summ = {v: {s: {k: float(np.mean(res[v][s][k])) for k in ("kl", "top1", "kl_n3", "top1_n3")} for s in SETS} for v in VARS}
    json.dump(dict(variants=VARS, slices=NU, positions=f"{P0}..127", summary=summ), open(f"{HERE}/colsplit.json", "w"), indent=1)
    for v in VARS: print(v, summ[v])
