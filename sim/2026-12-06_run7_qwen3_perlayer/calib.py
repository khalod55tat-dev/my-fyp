"""Run 7 phase C: one FP pass over the calibration windows (WikiText-2 windows 8-23, disjoint from the eval windows).
For every one of the 112 matrices (28 layers x {qkv, o, gate;up, down}) it records
  * proxy  e[l,g,o] = sum ||Y_o - Y_fp||^2 / sum ||Y_fp||^2  for every allocator option o (BitSieve datapath incl. INT8 x),
  * the GPTQ Hessian H = X^T X of the matrix input,
then runs GPTQ (same group scales, sign-magnitude t in [-7,7]) for every matrix.
Writes proxy.json (committed) and work/run7_gptq_t.npz (int8, git-ignored).
usage: python3 calib.py [n_calib_windows=16]"""
import sys, time, json, numpy as np
from run7lib import *
NCAL = int(sys.argv[1]) if len(sys.argv) > 1 else 16
Q.load(f"{ROOT}/models/qwen3-0.6b")
cal = np.load(f"{ROOT}/work/data/run7_seqs.npz")["calib"][:NCAL].astype(np.int64)
NUM = {}; DEN = {}; H = {}
def cap(x, w, name):
    y = x @ w; xq = actq(x)
    d = DEN.get(name, 0.0) + float((y.astype(np.float64) ** 2).sum()); DEN[name] = d
    e = NUM.setdefault(name, {o: 0.0 for o in PMENU})
    for o in PMENU:
        e[o] += float(((apply(x, w, name, o, xq) - y).astype(np.float64) ** 2).sum())
    if name not in H: H[name] = np.zeros((x.shape[1], x.shape[1]), np.float32)
    H[name] += x.T @ x
    return y
t0 = time.time()
for i in range(0, NCAL, BS):
    Q.hidden(cal[i:i + BS], cap); print("calib batch", i, round(time.time() - t0), "s", flush=True)
proxy = {n: {o: NUM[n][o] / DEN[n] for o in PMENU} for n in NUM}
json.dump({"n_calib_windows": NCAL, "tokens": NCAL * 128, "sec": round(time.time() - t0), "e": proxy},
          open("proxy.json", "w"), indent=0)
print("proxy done", round(time.time() - t0), "s", flush=True)
T = {}; QUANT["mode"] = "rtn"; clipf = {}
for n in list(H):
    T[n] = gptq_t(Q.W[n], H.pop(n))
    print("gptq", n, round(time.time() - t0), "s", flush=True)
np.savez(f"{ROOT}/work/run7_gptq_t.npz", **{k.replace(".", "_"): v for k, v in T.items()})
# how far GPTQ moves t from RTN, and how often the residual r would clip
for n, t in T.items():
    wg, s = scales(Q.W[n]); tr = np.clip(np.round(wg / s), -7, 7).reshape(t.shape)
    rr = np.round((wg - s * t.reshape(wg.shape)) / (s / 16))
    clipf[n] = {"t_changed": float((tr != t).mean()), "r_clip": float(((rr < -8) | (rr > 7)).mean())}
json.dump(clipf, open("gptq_stats.json", "w"), indent=0)
print("all done", round(time.time() - t0), "s", flush=True)
