"""Run 40 E1c: is the E1 spread a link-format effect or the sensitivity of the A8 forward to any tiny change?
[meas, real Qwen3-0.6B weights]. Two wiki + one code window, positions 4..127.
  FP-fp16 / FP-bf16 / FP-int8u : FP weights, FP activations, only y narrowed (no INT8 x) -> KL(FP || variant)
  A8-jit                       : A8 with y·(1 + e), e uniform in ±2^-24 (fp32 last-bit noise)  -> KL(A8 || variant)
  A8-fp16 per position         : KL(A8 || all-fp16) by position bucket (4-15, 16-63, 64-127)
usage (repo root): python3 sim/2026-12-26_run40_nm3_a4/ydiag.py -> ydiag.json"""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import ynarrow as Y
Q = Y.Q; rng = np.random.default_rng(40)
def jit(y): return (y * (1 + rng.uniform(-2**-24, 2**-24, y.shape))).astype(np.float32)
V = {"FP-fp16": lambda x, w, n: Y.f16(x @ w), "FP-bf16": lambda x, w, n: Y.bf16(x @ w), "FP-int8u": lambda x, w, n: Y.int8u(x @ w),
     "A8-jit": lambda x, w, n: jit(Y.a8(x) @ w), "A8-fp16": Y.make("all-fp16")}
res = {k: [] for k in V}; pos = {k: [] for k in V}
for ids in (Y.SETS["wiki"][0:1], Y.SETS["wiki"][1:2], Y.SETS["code"][0:1]):
    ref = Y.lsm(Q.hidden(ids)[0])[Y.P0:]; a8 = Y.lsm(Q.hidden(ids, Y.make("A8"))[0])[Y.P0:]
    for k, f in V.items():
        lp = Y.lsm(Q.hidden(ids, f)[0])[Y.P0:]; base = ref if k.startswith("FP") else a8
        kl = (np.exp(base) * (base - lp)).sum(-1); res[k] += [float(kl.mean())]; pos[k].append(kl.tolist())
        print(k, round(float(kl.mean()), 5), flush=True)
P = np.arange(Y.P0, 128)
buck = {k: {b: float(np.mean([np.mean(np.array(p)[(P >= lo) & (P <= hi)]) for p in pos[k]])) for b, (lo, hi) in
            {"4-15": (4, 15), "16-63": (16, 63), "64-127": (64, 127)}.items()} for k in V}
json.dump(dict(mean={k: float(np.mean(v)) for k, v in res.items()}, per_window=res, by_position=buck), open(f"{HERE}/ydiag.json", "w"), indent=1)
print(json.dumps(buck, indent=1))
