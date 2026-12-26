"""Run 40 E1: what precision can y (and the vectors that cross the host link) have? [meas, real Qwen3-0.6B weights]

Reference: FP model (model/qwen3np.py, fp32, FP weights). Every variant uses FP weights + INT8 per-token activations at
every linear input (A8 = the A3 front-end quantiser, symmetric max/127), so only the link format differs.
Variants (y = linear output):
  A8          y fp32 (what the units compute after the §7.5 final scale; reference for the link formats)
  all-fp16    every linear output rounded to fp16 (P1: every y crosses the link)
  all-bf16    every linear output rounded to bf16
  all-int8u   every y as INT8 with one scale per (token, unit slice), 8 slices of d_out/8 rows (memory-side max)
  all-int8t   every y as INT8 with one scale per token (needs a global max: an extra round trip)
  P3-fp16     A4 placement P3: qkv and gate;up outputs stay in the unit; what crosses is the attention output and
              SiLU(g)*u (inputs of o / down, rounded before their INT8 quantiser) and the o / down outputs (fp16)
  P3-int8u    the same with INT8 per (token, unit slice)
Scores: KL(FP || variant) and top-1 vs FP, and KL(A8 || variant), top-1 vs A8 (isolates the link format).
Text: Run-7 windows (work/data/run7_seqs.npz): 8 wiki + 4 code windows of 128 tokens; scored positions 4..127.
usage (repo root): python3 sim/2026-12-26_run40_nm3_a4/ynarrow.py -> ynarrow.json"""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model"); import qwen3np as Q
Q.load(f"{ROOT}/models/qwen3-0.6b")
D = np.load(f"{ROOT}/work/data/run7_seqs.npz"); SETS = {"wiki": D["wiki"], "code": D["code"]}
P0 = 4; NU = 8


def a8(x):
    s = np.abs(x).max(-1, keepdims=True) / 127.0; s[s == 0] = 1
    return np.clip(np.round(x / s), -127, 127) * s

def f16(y): return y.astype(np.float16).astype(np.float32)
def bf16(y):
    u = y.astype(np.float32).view(np.uint32); u = (u + 0x7FFF + ((u >> 16) & 1)) & 0xFFFF0000
    return u.view(np.float32)
def int8u(y):
    n, d = y.shape; z = y.reshape(n, NU, d // NU); return a8(z).reshape(n, d)
def int8t(y): return a8(y)

NAR = {"fp16": f16, "bf16": bf16, "int8u": int8u, "int8t": int8t}
def make(var):
    if var == "A8": return lambda x, w, nm: a8(x) @ w
    scope, fmt = var.split("-"); f = NAR[fmt]
    if scope == "all": return lambda x, w, nm: f(a8(x) @ w)
    def lin(x, w, nm):                                     # P3
        if nm.endswith(".o") or nm.endswith(".down"): return f(a8(f(x)) @ w)
        return a8(x) @ w
    return lin

VARS = ["A8", "all-fp16", "all-bf16", "all-int8u", "all-int8t", "P3-fp16", "P3-int8u"]
lsm = lambda h: Q.logsoftmax((h @ Q.W["embed"].T).astype(np.float32))

if __name__ == "__main__":
    res = {}; t0 = time.time()
    for sname, seqs in SETS.items():
        for wi in range(len(seqs)):
            ids = seqs[wi:wi + 1]
            ref = lsm(Q.hidden(ids)[0])[P0:]
            for var in VARS:
                lp = lsm(Q.hidden(ids, make(var))[0])[P0:]
                if var == "A8": la8 = lp
                kl = (np.exp(ref) * (ref - lp)).sum(-1); t1 = (lp.argmax(-1) == ref.argmax(-1))
                kla = (np.exp(la8) * (la8 - lp)).sum(-1); ta = (lp.argmax(-1) == la8.argmax(-1))
                r = res.setdefault(var, {}).setdefault(sname, {"kl": [], "top1": [], "kl_a8": [], "top1_a8": []})
                r["kl"] += kl.tolist(); r["top1"] += t1.astype(int).tolist()
                r["kl_a8"] += kla.tolist(); r["top1_a8"] += ta.astype(int).tolist()
            print(sname, wi, "%.0fs" % (time.time() - t0), {v: (round(float(np.mean(res[v][sname]["kl"])), 4), round(float(np.mean(res[v][sname]["kl_a8"])), 5)) for v in VARS}, flush=True)
    summ = {v: {s: dict(kl=float(np.mean(res[v][s]["kl"])), top1=float(np.mean(res[v][s]["top1"])),
                       kl_a8=float(np.mean(res[v][s]["kl_a8"])), top1_a8=float(np.mean(res[v][s]["top1_a8"])),
                       kl_a8_p99=float(np.percentile(res[v][s]["kl_a8"], 99)), n=len(res[v][s]["kl"]))
                for s in SETS} for v in VARS}
    json.dump(dict(variants=VARS, sets=list(SETS), positions=f"{P0}..127", summary=summ), open(f"{HERE}/ynarrow.json", "w"), indent=1)
    for v in VARS: print(v, summ[v])
