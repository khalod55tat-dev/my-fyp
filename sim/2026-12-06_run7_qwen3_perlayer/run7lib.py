"""Run 7 shared code: the BitSieve datapath model for Qwen3 (same rules as Run 6) + a pluggable quantiser (RTN or GPTQ).

Datapath rules (A3 §4, §6.1; identical to Run 6 `qwen3_study.py`):
  INT8 per-token symmetric activations; G = 128 weight groups along d_in; INT4 sign-magnitude t in [-7, 7];
  nested residual r in [-8, 7] (W8 = s*(t + r/16)); column choice = hardware Ckt-1 scan (15 log-bins, top-down,
  boundary-bin admit in column order); LM head (tied embedding) FP.
Quantiser (A3 §8, pluggable):
  RTN  : t = clip(round(w/s)), s = max|w_group|/7 (Run 6)
  GPTQ : same s, t chosen column-by-column with GPTQ error feedback (Frantar et al. 2022) on a calibration Hessian;
         r = clip(round(16*(w/s - t))) on the ORIGINAL weights, so the R planes still refine towards w.
"""
import sys, os, json, time, numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, f"{ROOT}/model"); import qwen3np as Q
G = 128; SKIP = 16; BS = 2
GROUPS = Q.GROUPS
UNIT = {"qkv": 4, "o": 2, "gu": 6, "down": 3}            # params per layer / 2^20
MENU = {"S2.0": ("T4S", 2.0, None), "S2.5": ("T4S", 2.5, None), "S3.0": ("T4S", 3.0, None), "S3.5": ("T4S", 3.5, None),
        "N3.0": ("N84", 3.0, 0.05), "N3.5": ("N84", 3.5, 0.1), "N4.0": ("N84", 4.0, 0.15), "N5.0": ("N84", 5.0, 0.3),
        "I4": ("int4", 4.0, None), "I8": ("int8", 8.0, None), "A8": ("a8", 16.0, None)}
STORE = {k: (8 if v[0] in ("N84", "int8") else 16 if v[0] == "a8" else 4) for k, v in MENU.items()}
PMENU = ["S2.0", "S2.5", "S3.0", "S3.5", "N3.0", "N3.5", "N4.0", "N5.0", "I4"]   # allocator menu (Run 7: full)
QC = {}; GPTQ_T = {}; QUANT = {"mode": "rtn"}; STATS = {}

def scales(w):
    din, dout = w.shape; wg = w.reshape(din // G, G, dout)
    s = np.abs(wg).max(1, keepdims=True) / 7.0; s[s == 0] = 1e-8
    return wg, s.astype(np.float32)

def quant(name, w):
    key = (QUANT["mode"], name)
    if key in QC: return QC[key]
    wg, s = scales(w)
    if QUANT["mode"] == "gptq": t = GPTQ_T[name].reshape(wg.shape).astype(np.float32)
    else: t = np.clip(np.round(wg / s), -7, 7)
    rr = np.round((wg - s * t) / (s / 16))
    r = np.clip(rr, -8, 7)
    QC[key] = (s, t.astype(np.int8), r.astype(np.int8), float((rr != r).mean())); return QC[key]

def deq(name, w, nested):
    s, t, r, _ = quant(name, w); din, dout = w.shape
    W4 = (s * t).reshape(din, dout)
    if not nested: return W4
    return W4, (s * (t + r / 16.0)).reshape(din, dout)

def actq(x):
    sx = np.abs(x).max(1, keepdims=True) / 127.0; sx[sx == 0] = 1e-8
    return np.clip(np.round(x / sx), -127, 127), sx

def bins(v):
    e = np.floor(np.log2(np.maximum(v, 1))).astype(np.int64)
    m = np.where(e == 0, 1, (v.astype(np.int64) >> np.maximum(e - 1, 0)) & 1)
    return np.where(v == 0, 0, 2 * e + m)

def scan(bn, Ns, nb=15):
    """hardware-exact Ckt-1 scan (identical to bitsieve_accuracy.budget_masks_hw)"""
    R, d = bn.shape
    cnt = np.zeros((R, nb), np.int64); np.add.at(cnt, (np.repeat(np.arange(R), d), bn.ravel()), 1)
    cd = np.cumsum(cnt[:, ::-1], 1); out = []
    for N in Ns:
        kf = (cd <= N).sum(1); b = nb - kf
        cum = np.where(kf > 0, cd[np.arange(R), np.maximum(kf - 1, 0)], 0); r = N - cum
        eq = bn == (b - 1)[:, None]; rank = np.cumsum(eq, 1)
        out.append((bn >= b[:, None]) | (eq & (rank <= r[:, None])))
    return out

def apply(x, w, name, opt, xq=None):
    if opt == "FP": return x @ w
    tset, B, r = MENU[opt]
    if xq is None: xq = actq(x)
    xi, sx = xq; xh = (xi * sx).astype(np.float32)
    if tset == "a8": return xh @ w
    if tset == "int4": return xh @ deq(name, w, False)
    if tset == "int8": return xh @ deq(name, w, True)[1]
    d = x.shape[1]; v = np.abs(xi)
    if tset == "T4S":
        N = int(round(B / 4 * d)); (m,) = scan(bins(v), (N,))
        return (xh * m) @ deq(name, w, False)
    f = B / (4 + 4 * r); mh, mt = scan(bins(v), (int(round(r * f * d)), int(round(f * d))))   # nested {8,4,skip}
    W4, W8 = deq(name, w, True)
    return (xh * mh) @ W8 + (xh * (mt & ~mh)) @ W4

def make_linear(cfg):
    return lambda x, w, name: apply(x, w, name, cfg.get(name, "FP"))

def full(assign): return {f"{l}.{g}": o for l in range(Q.CFG["num_hidden_layers"]) for g, o in assign.items()}

def fetch_bits(cfg, nl=28):
    tot = sum(UNIT.values()) * nl
    return sum(UNIT[k.split(".")[1]] * (MENU[o][1] if o != "FP" else 16) for k, o in cfg.items()) / tot

def stored_bits(cfg, nl=28):
    tot = sum(UNIT.values()) * nl
    return sum(UNIT[k.split(".")[1]] * (STORE[o] if o != "FP" else 16) for k, o in cfg.items()) / tot

# ---------------- GPTQ (numpy, lazy-batch, block = scale group) ----------------
def gptq_t(w, H, damp=0.01):
    """returns t (int8, shape (d_in, d_out)) for sign-magnitude INT4 with the fixed RTN group scales."""
    din, dout = w.shape; _, s = scales(w); s = s.reshape(din // G, dout)
    W = w.astype(np.float64).copy(); H = H.astype(np.float64).copy()
    dead = np.diag(H) == 0; H[dead, dead] = 1; W[dead] = 0
    H[np.diag_indices(din)] += damp * np.mean(np.diag(H))
    Hinv = np.linalg.cholesky(np.linalg.inv(H)).T          # upper Cholesky of H^-1
    T = np.zeros((din, dout), np.int8)
    for i1 in range(0, din, G):
        i2 = i1 + G; W1 = W[i1:i2].copy(); E1 = np.zeros_like(W1); Hi = Hinv[i1:i2, i1:i2]; sg = s[i1 // G]
        for i in range(G):
            q = np.clip(np.round(W1[i] / sg), -7, 7); T[i1 + i] = q
            e = (W1[i] - q * sg) / Hi[i, i]
            W1[i:] -= np.outer(Hi[i, i:], e); E1[i] = e
        W[i2:] -= Hinv[i1:i2, i2:].T @ E1
    return T

# ---------------- evaluation ----------------
SETS = {"h0": slice(0, 4), "h1": slice(4, 8), "wiki": slice(0, 8), "code": slice(8, 12)}
STATE = {"SEQ": None, "LPF": None}

def forward_lp(cfg, seq):
    lin = make_linear(cfg)
    for i in range(0, len(seq), BS):
        h = Q.hidden(seq[i:i + BS], lin)[:, SKIP:-1]
        yield i, Q.logsoftmax(h @ Q.W["embed"].T)

def build_ref(seq):
    STATE["SEQ"] = seq
    LPF = np.zeros((len(seq), 128 - SKIP - 1, Q.W["embed"].shape[0]), np.float16); nll = np.zeros(len(seq))
    for i, lp in forward_lp({}, seq):
        LPF[i:i + BS] = lp; nll[i:i + BS] = -np.take_along_axis(lp, seq[i:i + BS, SKIP + 1:, None], -1)[..., 0].mean(-1)
    STATE["LPF"] = LPF; return nll

def metrics(cfg, sets=SETS):
    seq, LPF = STATE["SEQ"], STATE["LPF"]; n = len(seq)
    kl = np.zeros(n); t1 = np.zeros(n); nll = np.zeros(n)
    for i, lp in forward_lp(cfg, seq):
        pf = LPF[i:i + BS].astype(np.float32)
        t1[i:i + BS] = (lp.argmax(-1) == pf.argmax(-1)).mean(-1)
        nll[i:i + BS] = -np.take_along_axis(lp, seq[i:i + BS, SKIP + 1:, None], -1)[..., 0].mean(-1)
        np.subtract(pf, lp, out=lp); np.exp(pf, out=pf); np.multiply(pf, lp, out=lp)
        kl[i:i + BS] = lp.sum(-1).mean(-1); del pf, lp
    m = {}
    for k, s in sets.items():
        m[f"kl_{k}"] = float(kl[s].mean()); m[f"top1_{k}"] = float(t1[s].mean()); m[f"ppl_{k}"] = float(np.exp(nll[s].mean()))
    return m

# ---------------- exact 2-D multiple-choice knapsack (Run 5 solver) ----------------
def mck2(items, cap, fcap):
    INF = 1e18; dp = np.full((cap + 1, fcap + 1), INF); dp[0, 0] = 0.0; back = []
    for opts in items:
        nd = np.full_like(dp, INF); arg = np.full(dp.shape, -1, np.int16)
        for k, (c, f, v) in enumerate(opts):
            if c > cap or f > fcap: continue
            cand = np.full_like(dp, INF); cand[c:, f:] = dp[:cap + 1 - c, :fcap + 1 - f] + v
            b = cand < nd; nd[b] = cand[b]; arg[b] = k
        back.append(arg); dp = nd
    i, j = np.unravel_index(np.argmin(dp), dp.shape); best = dp[i, j]; ch = []
    for n in range(len(items) - 1, -1, -1):
        k = back[n][i, j]; ch.append(int(k)); i -= items[n][k][0]; j -= items[n][k][1]
    return float(best), ch[::-1]
