"""Day-2: tier-set study at equal bytes on GPT-2 124M (real weights, simulated datapath).
Tier sets (all activations INT8 per token, groups of G=128 along the input dim, LM head FP):
  T4S   {4-bit, skip}            4-bit sign-magnitude (= INT4, t in [-7,7])
  T42S  {4-bit, 2-bit, skip}     Day-1 sign-magnitude planes; 2-bit tier = {0, +-5.5}
  T84S  {8-bit, 4-bit, skip}     NESTED residual-nibble INT8: q4 = round(w/s4) (exactly INT4),
                                 residual r = round((w - s4*q4)/(s4/16)) in [-8,7]; 8-bit tier = s4*q4 + s4/16*r
  T84N  {8-bit, 4-bit, skip}     NAIVE two's-complement INT8, 4-bit tier = MSB nibble with midpoint (16h+8)
Selectors: 'hw' = Ckt-1 log-bin budget-exact scan on |x|; 'wina' = exact top-k on |x|*||W_j||;
           'hwc' = hardware log-bin with a per-column power-of-two norm offset (bin += 2*k_j, 21-bin histogram).
Bytes/col B = sum_tier bits * fraction (weights only; scales identical across formats)."""
import numpy as np, gpt2np, time, json, os, sys
G = 128
W = gpt2np.load(); seqs = np.load("eval_seqs.npy"); SKIP = 16
QC = {}; CN = {}
def quant(w, name):
    if name in QC: return QC[name]
    din, dout = w.shape; wg = w.reshape(din // G, G, dout)
    s4 = np.abs(wg).max(1, keepdims=True) / 7.0; s4[s4 == 0] = 1e-8
    t = np.clip(np.round(wg / s4), -7, 7)
    W4 = s4 * t
    W2 = s4 * np.sign(t) * np.where(np.abs(t) >= 4, 5.5, 0.0)
    r = np.clip(np.round((wg - W4) / (s4 / 16)), -8, 7)
    W8 = W4 + s4 / 16 * r                                   # nested residual INT8
    s8 = np.abs(wg).max(1, keepdims=True) / 127.0; s8[s8 == 0] = 1e-8
    t8 = np.clip(np.round(wg / s8), -128, 127)
    W8n = s8 * t8; W4n = s8 * (16 * np.floor(t8 / 16) + 8)  # naive MSB nibble + midpoint
    f = lambda a: a.reshape(din, dout).astype(np.float32)
    QC[name] = dict(W4=f(W4), W2=f(W2), W8=f(W8), W8n=f(W8n), W4n=f(W4n)); return QC[name]
def colnorm_k(w, name):
    if name not in CN:
        c = np.linalg.norm(w, axis=1); k = np.clip(np.round(np.log2(c / np.median(c))), -3, 3).astype(np.int64)
        CN[name] = (c.astype(np.float32), k)
    return CN[name]
def actq(x):
    sx = np.abs(x).max(1, keepdims=True) / 127.0; sx[sx == 0] = 1e-8
    return np.clip(np.round(x / sx), -127, 127), sx
def bins(v):
    e = np.floor(np.log2(np.maximum(v, 1))).astype(np.int64)
    m = np.where(e == 0, 1, (v.astype(np.int64) >> np.maximum(e - 1, 0)) & 1)
    return np.where(v == 0, 0, 2 * e + m)
def scan(bn, Ns, nb):
    """budget-exact top-down histogram scan with boundary-bin admit in column order; returns nested masks per N"""
    R, d = bn.shape
    cnt = np.zeros((R, nb), np.int64); np.add.at(cnt, (np.repeat(np.arange(R), d), bn.ravel()), 1)
    cd = np.cumsum(cnt[:, ::-1], 1); out = []
    for N in Ns:
        kf = (cd <= N).sum(1); b = nb - kf
        cum = np.where(kf > 0, cd[np.arange(R), np.maximum(kf - 1, 0)], 0); r = N - cum
        eq = bn == (b - 1)[:, None]; rank = np.cumsum(eq, 1)
        out.append((bn >= b[:, None]) | (eq & (rank <= r[:, None])))
    return out
def topk(score, Ns):
    o = np.argsort(-score, 1, kind="stable"); R, d = score.shape
    rk = np.empty_like(o); rk[np.arange(R)[:, None], o] = np.arange(d)[None]
    return [rk < N for N in Ns]
STATS = {}
def make_linear(tset, fhi=0.0, flo=0.0, sel="hw", only=None):
    """fhi = fraction of columns in the high tier, flo = fraction in the low tier (rest skipped)."""
    def lin(x, w, b, name):
        if tset == "fp": return x @ w + b
        q = quant(w, name); xq, sx = actq(x); xh = xq * sx
        if tset == "int4" or (only and only not in name): return xh @ q["W4"] + b
        if tset == "int8": return xh @ q["W8"] + b
        d = x.shape[1]; Nh = int(round(fhi * d)); Nt = int(round((fhi + flo) * d))
        v = np.abs(xq)
        if sel == "hw": mh, mt = scan(bins(v), (Nh, Nt), 15)
        elif sel == "wina": mh, mt = topk(v * colnorm_k(w, name)[0][None], (Nh, Nt))
        elif sel == "hwc":
            bn = bins(v); k = colnorm_k(w, name)[1]
            bn = np.where(v == 0, 0, np.clip(bn + 2 * k[None] + 6, 1, 20)); mh, mt = scan(bn, (Nh, Nt), 21)
        ml = mt & ~mh
        key = name.split(".", 3)[-1]; st = STATS.setdefault(key, [0, 0, 0]); st[0] += mh.sum(); st[1] += ml.sum(); st[2] += mh.size
        hi, lo = {"T4S": ("W4", None), "T42S": ("W4", "W2"), "T84S": ("W8", "W4"), "T84N": ("W8n", "W4n")}[tset]
        y = (xh * mh) @ q[hi] + b
        if lo: y += (xh * ml) @ q[lo]
        return y
    return lin
def logsoftmax(z): z = z - z.max(-1, keepdims=True); return z - np.log(np.exp(z).sum(-1, keepdims=True))
def run(linear, bs=6):
    return np.concatenate([logsoftmax(gpt2np.forward(seqs[i:i + bs], linear, None)[:, SKIP:-1]).astype(np.float32)
                           for i in range(0, len(seqs), bs)])
BITS = {"T4S": (4, 0), "T42S": (4, 2), "T84S": (8, 4), "T84N": (8, 4)}
def fracs(tset, B, r):
    """r = N_hi / N_nonskip. Solve hi*fh + lo*fl = B with fh = r*f, fl = (1-r)*f."""
    hi, lo = BITS[tset]; f = B / (hi * r + lo * (1 - r)) if tset != "T4S" else B / 4
    if tset == "T4S": return f, 0.0
    return r * f, (1 - r) * f
if __name__ == "__main__":
    OUT = "results_day2.json"
    res = json.load(open(OUT)) if os.path.exists(OUT) else {}
    t0 = time.time(); LPF = run(make_linear("fp")); print("fp", f"{time.time()-t0:.0f}s", flush=True)
    tgt = seqs[:, SKIP + 1:]
    def metrics(lp):
        P = np.exp(LPF); kl = (P * (LPF - lp)).sum(-1).mean()
        return float(kl), float((lp.argmax(-1) == LPF.argmax(-1)).mean()), float(np.exp(-np.take_along_axis(lp, tgt[..., None], -1).mean()))
    res["fp"] = dict(zip(("kl", "agree", "ppl"), metrics(LPF)), b=32)
    C = [("int4", "int4", 4.0, None, "hw", None), ("int8", "int8", 8.0, None, "hw", None)]
    for B in (4.0, 3.0, 2.5, 2.0, 1.5):
        if B < 4: C.append((f"T4S_B{B}", "T4S", B, None, "hw", None))
        if B < 4: C.append((f"T42S_B{B}_r0.5", "T42S", B, 0.5, "hw", None))
        for r in (0.25, 0.5):
            C.append((f"T84S_B{B}_r{r}", "T84S", B, r, "hw", None))
    C += [("T84S_B4.0_r0.1", "T84S", 4.0, 0.1, "hw", None), ("T84S_B3.0_r0.1", "T84S", 3.0, 0.1, "hw", None),
          ("T84N_B3.0_r0.25", "T84N", 3.0, 0.25, "hw", None)]
    for B in (3.0, 2.0):
        C += [(f"T4S_B{B}_wina", "T4S", B, None, "wina", None), (f"T4S_B{B}_hwc", "T4S", B, None, "hwc", None)]
    C += [("T84S_B3.0_r0.25_hwc", "T84S", 3.0, 0.25, "hwc", None)]
    for typ in ("attn.c_attn", "attn.c_proj", "mlp.c_fc", "mlp.c_proj"):
        C.append((f"only_{typ}_T4S_B2.0", "T4S", 2.0, None, "hw", typ))
    for name, tset, B, r, sel, only in C:
        if name in res: continue
        fh, fl = (0, 0) if tset in ("int4", "int8") else fracs(tset, B, r if r is not None else 1.0)
        if fh + fl > 1 + 1e-9: print("skip infeasible", name); continue
        STATS.clear(); t = time.time()
        kl, ag, ppl = metrics(run(make_linear(tset, fh, fl, sel, only)))
        hb, lb = BITS.get(tset, (0, 0))
        st = {k: round(float((hb * v[0] + lb * v[1]) / v[2]), 3) for k, v in STATS.items()}
        res[name] = dict(kl=kl, agree=ag, ppl=ppl, b=B, tset=tset, r=r, fhi=fh, flo=fl, skip=1 - fh - fl, sel=sel, only=only, beff=st)
        print(f"{name:26s} B={B:.2f} fh={fh:.3f} fl={fl:.3f} KL={kl:.4f} top1={ag*100:5.1f}% ppl={ppl:7.2f} {time.time()-t:.0f}s", flush=True)
        json.dump(res, open(OUT, "w"), indent=1)
    print("ALL DONE", flush=True)
