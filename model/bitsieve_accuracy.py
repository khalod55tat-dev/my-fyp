"""Day-1 validation: accuracy of BitSieve tiering on a real LLM (GPT-2 124M, real weights).
Metric: KL(P_fp || P_cfg), top-1 agreement and PPL on FP-sampled text (no tokenizer needed)."""
import numpy as np, gpt2np, time, json, sys
G = 128
W = gpt2np.load(); seqs = np.load("eval_seqs.npy"); SKIP = 16
QC = {}
MID = False
def qweights(w, name):
    """4-bit sign-magnitude weights t in [-7, 7], groups of G along the input dim.
    planes: S0 = {sign, m2}, S1 = {m1, m0}.  4-bit tier: s*t.
    2-bit tier (S0 only): 0 if |t| < 4 else sign*5.5   (symmetric, zero maps to zero: no coherent bias)
    MID=True reproduces the original offset-binary midpoint design (q = t+8, q_hat = 4*S0 + 2) for comparison."""
    key = (name, MID)
    if key in QC: return QC[key]
    din, dout = w.shape; wg = w.reshape(din // G, G, dout)
    s = np.abs(wg).max(1, keepdims=True) / 7.0; s[s == 0] = 1e-8
    t = np.clip(np.round(wg / s), -7, 7)
    W4 = (s * t).reshape(din, dout).astype(np.float32)
    if MID:
        q = t + 8; W2 = (s * (4 * (q // 4) + 2 - 8)).reshape(din, dout).astype(np.float32)
    else:
        W2 = (s * np.sign(t) * np.where(np.abs(t) >= 4, 5.5, 0.0)).reshape(din, dout).astype(np.float32)
    QC[key] = (W4, W2); return QC[key]
def actq(x):
    sx = np.abs(x).max(1, keepdims=True) / 127.0; sx[sx == 0] = 1e-8
    xq = np.clip(np.round(x / sx), -127, 127); return xq, sx
def bins(v):
    e = np.floor(np.log2(np.maximum(v, 1))).astype(np.int64)
    m = np.where(e == 0, 1, (v.astype(np.int64) >> np.maximum(e - 1, 0)) & 1)
    return np.where(v == 0, 0, 2 * e + m)
def budget_masks_hw(v, N4, N24):
    """hardware-exact budget-exact tiering (Ckt-1): log-bins, top-down scan, boundary-bin admit in column order"""
    R, d = v.shape; bn = bins(v)
    cnt = np.zeros((R, 15), np.int64); np.add.at(cnt, (np.repeat(np.arange(R), d), bn.ravel()), 1)
    cd = np.cumsum(cnt[:, ::-1], 1)                                  # count of bins >= 14-k
    out = []
    for N in (N4, N24):
        kf = (cd <= N).sum(1); b = 15 - kf
        cum = np.where(kf > 0, cd[np.arange(R), np.maximum(kf - 1, 0)], 0); r = N - cum
        eq = bn == (b - 1)[:, None]; rank = np.cumsum(eq, 1)
        out.append((bn >= b[:, None]) | (eq & (rank <= r[:, None])))
    c2, c1 = out[0], out[1] | out[0]
    return c2, c1 & ~c2
def budget_masks_topk(v, N4, N24):
    o = np.argsort(-v, 1, kind="stable"); R, d = v.shape
    rk = np.empty_like(o); rk[np.arange(R)[:, None], o] = np.arange(d)[None]
    return rk < N4, (rk >= N4) & (rk < N24)
def masks_random(v, N4, N24, rng):
    R, d = v.shape; rk = np.argsort(rng.random((R, d)), 1)
    return rk < N4, (rk >= N4) & (rk < N24)
STATS = {}
def make_linear(mode, f4=0, f24=0, sel="hw", seed=0):
    rng = np.random.default_rng(seed)
    def lin(x, w, b, name):
        if mode == "fp": return x @ w + b
        W4, W2 = qweights(w, name); xq, sx = actq(x); xh = xq * sx
        if mode == "int4": return xh @ W4 + b
        d = x.shape[1]; N4, N24 = int(round(f4 * d)), int(round(f24 * d))
        v = np.abs(xq)
        m4, m2 = {"hw": budget_masks_hw, "topk": budget_masks_topk}[sel](v, N4, N24) if sel != "rand" else masks_random(v, N4, N24, rng)
        key = name.split(".", 3)[-1]; st = STATS.setdefault(key, [0, 0, 0])
        st[0] += m4.sum(); st[1] += m2.sum(); st[2] += m4.size
        return (xh * m4) @ W4 + (xh * m2) @ W2 + b
    return lin
def lm_int4(x):
    W4, _ = qweights(W["transformer.wte.weight"].T.copy(), "lm_head"); xq, sx = actq(x); return (xq * sx) @ W4
def logsoftmax(z): z = z - z.max(-1, keepdims=True); return z - np.log(np.exp(z).sum(-1, keepdims=True))
def run(linear, lm_head, bs=6):
    out = []
    for i in range(0, len(seqs), bs): out.append(logsoftmax(gpt2np.forward(seqs[i:i + bs], linear, lm_head)[:, SKIP:-1]).astype(np.float32))
    return np.concatenate(out)
if __name__ == "__main__":
    t0 = time.time(); LPF = run(make_linear("fp"), None); print("fp", f"{time.time()-t0:.0f}s", flush=True)
    tgt = seqs[:, SKIP + 1:]
    def metrics(lp):
        P = np.exp(LPF); kl = (P * (LPF - lp)).sum(-1).mean()
        agree = (lp.argmax(-1) == LPF.argmax(-1)).mean()
        ppl = float(np.exp(-np.take_along_axis(lp, tgt[..., None], -1).mean()))
        return float(kl), float(agree), ppl
    import os
    res = json.load(open("results_day1.json")) if os.path.exists("results_day1.json") else {}
    res["fp"] = dict(zip(("kl", "agree", "ppl"), metrics(LPF)), b=32)
    cfgs = [("int4", "int4", 0, 0, "hw", 4.0)]
    for B in (3.0, 2.5, 2.0, 1.5):
        for r in (1.0, 0.5, 0.25, 0.0):
            f24 = B / (2 * (1 + r)); f4 = r * f24
            if f24 > 1.0 + 1e-9: continue
            cfgs.append((f"B{B}_r{r}", "bs", f4, f24, "hw", B))
    cfgs += [("B2.0_r0.5_topk", "bs", 1/3, 2/3, "topk", 2.0), ("B2.0_r0.5_rand", "bs", 1/3, 2/3, "rand", 2.0),
             ("B2.0_r1.0_rand", "bs", .5, .5, "rand", 2.0)]
    cfgs.append(("B2.0_r0.5_midpoint", "bs", 1/3, 2/3, "hw", 2.0))
    for name, mode, f4, f24, sel, B in cfgs:
        if name in res: continue                                   # resume
        MID = name.endswith("midpoint")
        STATS.clear(); t = time.time()
        lp = run(make_linear(mode, f4, f24, sel), None)   # LM head kept FP (GPT-2 LM head is outlier-sensitive; studied separately)
        kl, ag, ppl = metrics(lp)
        st = {k: round(float((4 * v[0] + 2 * v[1]) / v[2]), 3) for k, v in STATS.items()}
        res[name] = dict(kl=kl, agree=ag, ppl=ppl, b=B, f4=f4, f24=f24, sel=sel, beff_by_layer=st)
        print(f"{name:18s} b={B:.2f} KL={kl:.4f} agree={ag*100:5.1f}% ppl={ppl:6.2f}  {time.time()-t:.0f}s  {st}", flush=True)
        json.dump(res, open("results_day1.json", "w"), indent=1)
