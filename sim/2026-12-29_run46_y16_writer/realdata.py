"""Run 46 step 1 [meas, real weights]: what the fp16 Y writer does to real Qwen3-0.6B matrix outputs.
Every linear layer of Qwen3-0.6B runs on the hardware path: x -> q8 (A3 §7.5) -> N3.0 front-end tiers (golden) -> y_int
(exact integer GEMV = the engine, bit-exact since Run 8) -> final scale. Pass A returns the fp32 z to the model (= the host
VU today); pass B returns fp16(z) (= the Y writer, A4 Y packet). Attention, norms, SiLU, residual stay FP (numpy model).
Prompts: the Run-19 'en' and 'code' prompts, every position (incl. position 0, the massive-activation token).
Measured per matrix: max |z|, rows over the fp16 range (saturated), fp16 subnormal rows, rows flushed to 0, fp16 relative
error, |y_int| bits; per position: KL(pass A || pass B), KL(pass A || pass C) with C = fp32 + a random last-bit flip (control: how much any
1-ulp change moves the quantised model), and KL(FP model || pass A / B / C) of the next-token distribution.
Writes realdata.json. usage (repo root or here): python3 realdata.py   (~10 min, 2 CPUs, ~4 GB)"""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model"); sys.path.insert(0, f"{ROOT}/model/golden")
import qwen3np as Q, bitsieve_a3 as A, vu_a3 as V
from tokenizers import Tokenizer
PROMPTS = {
 "en": ("The memory wall limits how fast a small language model can generate text on an embedded board. "
        "Each new token needs every weight to be read from DRAM once, so the number of bytes moved per token "
        "sets the speed. A near-memory engine can read fewer bits for the inputs that matter least."),
 "code": ("def moving_average(xs, k):\n    \"\"\"Return the k-point moving average of a list of numbers.\"\"\"\n"
          "    out = []\n    s = sum(xs[:k])\n    out.append(s / k)\n    for i in range(k, len(xs)):\n"
          "        s += xs[i] - xs[i - k]\n        out.append(s / k)\n    return out\n"),
}
t0 = time.time()
tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json"); Q.load(f"{ROOT}/models/qwen3-0.6b")
QC = {}
def qmat(name):
    if name not in QC:
        Wt = Q.W[name].T.astype(np.float64)                         # (d_out, d_in)
        s8, S, shw = A.hw_scales(Wt); t, r = A.quantise(Wt, shw)
        QC[name] = (t, r, s8, S)
    return QC[name]

STATS = {}; MODE = {"out": "fp32"}; RNG = np.random.default_rng(46)
def hw_linear(x, w, name):
    t, r, s8, S = qmat(name); d_out, d_in = t.shape; ng = d_in // A.G
    xq, sx = V.q8(x.astype(np.float32))                             # per token: int8 q, fp32 s_x
    Nh, Na = A.budgets(A.M1, 3.0, 0.05, d_in)
    tiers = np.stack([A.front_end(xq[i].astype(np.int64), Nh, Na, A.M1)["tiers"] for i in range(len(xq))])
    use = (tiers > 0); hi = (tiers == 2)
    xu = (xq * use).astype(np.float64).reshape(-1, ng, A.G); xh = (xq * hi).astype(np.float64).reshape(-1, ng, A.G)
    T16 = (16.0 * t).reshape(d_out, ng, A.G); R = r.astype(np.float64).reshape(d_out, ng, A.G)
    y = np.zeros((len(xq), d_out), np.int64)
    for g in range(ng):
        P = xu[:, g, :] @ T16[:, g, :].T + xh[:, g, :] @ R[:, g, :].T
        y += np.rint(P).astype(np.int64) * s8[:, g].astype(np.int64)[None]
    sx = np.asarray(sx, np.float32).reshape(-1)
    z = V.final_scale(y, sx, S)                                    # (T, d_out) fp32
    y16 = A.f32_to_f16_sat(z)
    zb = y16.view(np.float16).astype(np.float32)
    if MODE["out"] == "fp32":
        az = np.abs(z.astype(np.float64)); e16 = (y16 >> 10) & 0x1F; m16 = y16 & 0x3FF
        nz = az > 0; norm = (e16 > 0) & nz
        rel = np.abs(zb.astype(np.float64) - z) / np.where(nz, az, 1)
        k = name.split(".")[1]
        st = STATS.setdefault(name, dict(group=k, rows=0, max_abs_z=0.0, over=0, sub=0, flushed=0, rel_max_normal=0.0,
                                         rel_mean_normal=0.0, n_normal=0, yint_bits=0, max_pos0=0.0, max_pos_rest=0.0))
        st["rows"] += int(z.size); st["max_abs_z"] = max(st["max_abs_z"], float(az.max()))
        st["over"] += int((az > 65504).sum()); st["sub"] += int(((e16 == 0) & (m16 != 0)).sum())
        st["flushed"] += int((nz & ((y16 & 0x7FFF) == 0)).sum())
        if norm.any():
            st["rel_max_normal"] = max(st["rel_max_normal"], float(rel[norm & (az <= 65504)].max()))
            st["rel_mean_normal"] += float(rel[norm & (az <= 65504)].sum()); st["n_normal"] += int((norm & (az <= 65504)).sum())
        st["yint_bits"] = max(st["yint_bits"], int(np.abs(y).max()).bit_length() + 1)
        st["max_pos0"] = max(st["max_pos0"], float(az[0].max()) if MODE.get("pos0") else st["max_pos0"])
        st["max_pos_rest"] = max(st["max_pos_rest"], float(az[1:].max()) if MODE.get("pos0") else float(az.max()))
        return z
    if MODE["out"] == "noise":                                     # control: fp32 with a random last-bit flip (Run-40 style)
        u = z.view(np.uint32) ^ RNG.integers(0, 2, z.shape).astype(np.uint32)
        return np.where(z == 0, z, u.view(np.float32))
    return zb

def logits(h): return h @ Q.W["embed"].T
def kl(lp, lq): return (np.exp(lp) * (lp - lq)).sum(-1)
out = dict(prompts={}, matrices=None)
for p, text in PROMPTS.items():
    ids = np.array([tok.encode(text).ids]); T = ids.shape[1]
    lfp = Q.logsoftmax(logits(Q.hidden(ids)[0]).astype(np.float64))
    MODE.update(out="fp32", pos0=True); la = Q.logsoftmax(logits(Q.hidden(ids, hw_linear)[0]).astype(np.float64))
    MODE.update(out="fp16"); lb = Q.logsoftmax(logits(Q.hidden(ids, hw_linear)[0]).astype(np.float64))
    MODE.update(out="noise"); lc = Q.logsoftmax(logits(Q.hidden(ids, hw_linear)[0]).astype(np.float64))
    kab = kl(la, lb); kfa = kl(lfp, la); kfb = kl(lfp, lb); kac = kl(la, lc); kfc = kl(lfp, lc)
    out["prompts"][p] = dict(n_tokens=int(T), kl_A_B_mean=float(kab.mean()), kl_A_B_max=float(kab.max()),
                             kl_FP_A_mean=float(kfa.mean()), kl_FP_B_mean=float(kfb.mean()),
                             kl_FP_A_mean_pos1=float(kfa[1:].mean()), kl_FP_B_mean_pos1=float(kfb[1:].mean()),
                             top1_A_eq_B=float((la.argmax(-1) == lb.argmax(-1)).mean()),
                             kl_A_C_mean=float(kac.mean()), kl_A_C_max=float(kac.max()), kl_FP_C_mean=float(kfc.mean()),
                             top1_A_eq_C=float((la.argmax(-1) == lc.argmax(-1)).mean()), kl_A_B_per_pos=[float(v) for v in kab])
    print(p, {k: v for k, v in out["prompts"][p].items() if k != "kl_A_B_per_pos"}, f"{time.time()-t0:.0f}s", flush=True)
for st in STATS.values():
    st["rel_mean_normal"] = st["rel_mean_normal"] / max(st["n_normal"], 1)
out["matrices"] = STATS
tot = {k: sum(s[k] for s in STATS.values()) for k in ("rows", "over", "sub", "flushed", "n_normal")}
tot["max_abs_z"] = max(s["max_abs_z"] for s in STATS.values()); tot["rel_max_normal"] = max(s["rel_max_normal"] for s in STATS.values())
tot["yint_bits_max"] = max(s["yint_bits"] for s in STATS.values())
top = sorted(STATS.items(), key=lambda kv: -kv[1]["max_abs_z"])[:8]
tot["largest"] = [(k, round(v["max_abs_z"], 1), round(v["max_pos0"], 1), round(v["max_pos_rest"], 1)) for k, v in top]
out["totals"] = tot; out["seconds"] = time.time() - t0
print(json.dumps(tot, indent=1))
json.dump(out, open(f"{HERE}/realdata.json", "w"), indent=1)
