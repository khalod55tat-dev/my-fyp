"""Energy-compacting basis for activation-steered fetch (architecture study 1, 29 Dec 2026): shared code.

Idea. BitSieve reads a weight column only as precisely as its activation is large. In the model's own basis the activation
energy is spread over many columns, so many columns must be read. The residual stream can be written in any orthogonal basis R
without changing the network (SliceGPT's invariance: RMSNorm commutes with a rotation once its gain is folded into the next
weights). With R = the principal axes of the activations the energy sits in few columns. LaRoSA / RoShift use this for top-K
skipping on GPUs; here it feeds a near-memory engine with nested {8, 4, skip} columns and a fixed byte budget.

Everything below is a pure re-parametrisation: FP outputs are identical (checked by selftest), only quantisation and the
column choice change. Consumers of the residual: qkv, gate;up (1 024 inputs), LM head.
  x_m = c_m * (R_l^T u),  W_m'' = diag(1/c_m) R_l^T diag(g) W_m,   u = h / rms(h), g = RMSNorm gain, c_m = column norm of W'
c_m makes |x_m[j]| the size of column j's contribution (WINA's score); it replaces the RMSNorm gain, so it costs nothing.
o: the input is made of v heads; any 128 x 128 rotation per kv head folds into W_v and W_o, the column gain into W_v's rows.
down: input SiLU(g)*u has no free rotation, but the column gain folds into W_up's rows.
Weights stored as (d_in, d_out), y = x @ W, as in model/qwen3np.py.
"""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model"); import qwen3np as Q
F = np.float32; G = 128; NL = 28; H = 1024; HD = 128; NQ = 16; NK = 8; FF = 3072; EPS = 1e-6; WK = f"{ROOT}/work/arch1"

def texts():
    """eval: the windows of Runs 15-17 (wiki 3 x 512, numpy code 512) + 512 tokens of technical notes (research/LOG.md), a text kind not used for calibration.
    calib: 40 x 512 wiki tokens after the eval windows and 12 x 512 code tokens from other files."""
    from tokenizers import Tokenizer
    import numpy.lib._function_base_impl as fb, numpy.ma.core as mc, argparse, pydoc
    tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json"); enc = lambda p: np.array(tok.encode(open(p, encoding="utf-8").read()).ids)
    w = enc(f"{ROOT}/work/data/wikitext2_test_head.txt"); c = enc(fb.__file__); c2 = np.concatenate([enc(mc.__file__)[:6 * 512], enc(argparse.__file__)[:6 * 512]])
    md = enc(f"{ROOT}/research/LOG.md")
    ev = {"wiki0": w[3072:3584], "wiki1": w[3584:4096], "wiki2": w[4096:4608], "code0": c[:512], "tech0": md[4096:4608]}
    n = min(40, (len(w) - 5120) // 512)
    cal = np.concatenate([w[5120:5120 + n * 512].reshape(n, 512), c2[:12 * 512].reshape(-1, 512)])
    return ev, cal

def urms(h): return h / np.sqrt((h * h).mean(-1, keepdims=True) + EPS)

def attn(qkv, l, B, T, cs):
    q = qkv[:, :2048].reshape(B, T, NQ, HD); k = qkv[:, 2048:3072].reshape(B, T, NK, HD); v = qkv[:, 3072:].reshape(B, T, NK, HD); cos, sin = cs
    q = Q._rot(Q.rms(q, Q.W[f"{l}.self_attn.q_norm"]).transpose(0, 2, 1, 3), cos, sin); k = Q._rot(Q.rms(k, Q.W[f"{l}.self_attn.k_norm"]).transpose(0, 2, 1, 3), cos, sin)
    v = v.transpose(0, 2, 1, 3); k = np.repeat(k, 2, 1); v = np.repeat(v, 2, 1)
    a = q @ k.transpose(0, 1, 3, 2) / np.sqrt(HD) + np.triu(np.full((T, T), -1e30, F), 1)
    a = np.exp(a - a.max(-1, keepdims=True)); a /= a.sum(-1, keepdims=True)
    return (a.astype(F) @ v).transpose(0, 2, 1, 3).reshape(B * T, 2048)

def silu_mul(gu): g, u = gu[:, :FF], gu[:, FF:]; return g / (1 + np.exp(-g)) * u

# ---------------- second moments of every matrix input on the calibration text
def collect(cal, bs=2):
    N, T = cal.shape; cs = Q.rope(T); S = {}; cnt = 0
    for i in range(0, N, bs):
        ids = cal[i:i + bs]; B = len(ids); h = Q.W["embed"][ids].reshape(B * T, H); keep = np.tile(np.arange(T) >= 1, B)      # position 0 = massive activations: left out of the basis
        def add(k, x): x = x[keep]; S[k] = S.get(k, 0) + (x.T @ x).astype(np.float64)
        for l in range(NL):
            u = urms(h); add(f"{l}.qkv", u); a = attn((u * Q.W[f"{l}.input_layernorm"]) @ Q.W[f"{l}.qkv"], l, B, T, cs)
            ak = a[keep].reshape(-1, NQ, HD)
            for g in range(NK): z = ak[:, 2 * g:2 * g + 2].reshape(-1, HD); S[f"{l}.o.{g}"] = S.get(f"{l}.o.{g}", 0) + (z.T @ z).astype(np.float64)
            h = h + a @ Q.W[f"{l}.o"]; u = urms(h); add(f"{l}.gu", u); m = silu_mul((u * Q.W[f"{l}.post_attention_layernorm"]) @ Q.W[f"{l}.gu"])
            S[f"{l}.down"] = S.get(f"{l}.down", 0) + (m[keep].astype(np.float64) ** 2).sum(0); h = h + m @ Q.W[f"{l}.down"]
        add("head", urms(h)); cnt += int(keep.sum())
    return {k: (v / cnt).astype(F) for k, v in S.items()}, cnt

def eig(M):
    w, V = np.linalg.eigh(np.asarray(M, np.float64)); o = np.argsort(-w); V = V[:, o]
    return (V * np.sign(V[np.abs(V).argmax(0), np.arange(len(w))])).astype(F), w[o]

# ---------------- quantisation (A3 rules) and the column choice (hardware scan)
def quant(w):
    din, dout = w.shape; wg = w.reshape(din // G, G, dout); s = np.abs(wg).max(1, keepdims=True) / 7; s[s == 0] = 1e-8
    t = np.clip(np.round(wg / s), -7, 7); r = np.clip(np.round((wg - s * t) * 16 / s), -8, 7)
    return (s * t).reshape(din, dout).astype(F), (s * (t + r / 16)).reshape(din, dout).astype(F)

def logbins(v, nb):
    e = np.floor(np.log2(np.maximum(v, 1))).astype(np.int64); m = np.where(e == 0, 1, (v.astype(np.int64) >> np.maximum(e - 1, 0)) & 1)
    return np.minimum(np.where(v == 0, 0, 2 * e + m), nb - 1)

def scan(bn, N, nb):
    """top-N columns by log-bin, boundary bin admitted in column order (A3 §6.1)"""
    R, d = bn.shape; cnt = np.zeros((R, nb), np.int64); np.add.at(cnt, (np.repeat(np.arange(R), d), bn.ravel()), 1)
    cd = np.cumsum(cnt[:, ::-1], 1); kf = (cd <= N).sum(1); b = nb - kf; cum = np.where(kf > 0, cd[np.arange(R), np.maximum(kf - 1, 0)], 0)
    eq = bn == (b - 1)[:, None]; return (bn >= b[:, None]) | (eq & (np.cumsum(eq, 1) <= (N - cum)[:, None]))

def actq(x, bits):
    m = 2 ** (bits - 1) - 1; s = np.abs(x).max(1, keepdims=True) / m; s[s == 0] = 1e-8; return np.clip(np.round(x / s), -m, m), s

def kl_stats(lp, lq, tgt):
    kl = (np.exp(lp) * (lp - lq)).sum(1); return kl, lp.argmax(1) == lq.argmax(1), -lq[np.arange(len(tgt)), tgt]

# ---------------- bases
class Bases:
    """R for the residual consumers, Rv for the value space, per basis kind. kinds: raw (today), own (gain only), glob, segN (one per
    N layers), layer, sub (one per matrix input). Statistics: activations + weights, each scaled to unit trace, equal weight."""
    def __init__(s, mix=1.0):
        s.S = np.load(f"{WK}/moments.npz"); s.mix = mix; s.c = {}; W = Q.W; nt = lambda X: X / np.trace(X); s.P = {}
        for l in range(NL):
            for g, nn in (("qkv", "input_layernorm"), ("gu", "post_attention_layernorm")):
                A = W[f"{l}.{g}"] * W[f"{l}.{nn}"][:, None]; s.P[(l, g)] = nt(s.S[f"{l}.{g}"]) + mix * nt(A @ A.T)
        A = W["embed"] * W["norm"][None]; s.P["head"] = nt(s.S["head"]) + mix * nt(A.T @ A)
    def R(s, kind, l, g):
        """basis (1024 x 1024, columns by falling variance) of consumer (l, g); l = 28 is the head"""
        if kind in ("raw", "own"): return None
        if l == NL: g = "head"
        if kind == "glob": key, ks = "glob", list(s.P)
        elif kind == "sub": key, ks = (kind, l, g), ["head" if l == NL else (l, g)]
        else:
            n = 1 if kind == "layer" else int(kind[3:]); a = l // n if l < NL else (NL - 1) // n
            if l == NL and n == 1: key, ks = (kind, "head"), ["head"]
            else: key = (kind, a); ks = [(i, q) for i in range(a * n, min(NL, a * n + n)) for q in ("qkv", "gu")] + (["head"] if a == (NL - 1) // n and n > 1 else [])
        if key not in s.c: s.c[key] = eig(sum(s.P[k] for k in ks))[0]
        return s.c[key]
    def Rv(s, l):
        """(8, 128, 128): basis of each kv head's value space, from the o input moments and W_o"""
        if ("v", l) not in s.c:
            Wo = Q.W[f"{l}.o"]; out = []; nt = lambda X: X / np.trace(X)
            for g in range(NK):
                m = sum(Wo[(2 * g + i) * HD:(2 * g + i + 1) * HD] @ Wo[(2 * g + i) * HD:(2 * g + i + 1) * HD].T for i in (0, 1)); out.append(eig(nt(s.S[f"{l}.o.{g}"]) + s.mix * nt(m))[0])
            s.c[("v", l)] = np.stack(out)
        return s.c[("v", l)]

class LayerW:
    """quantised, re-parametrised weights of layer l for one basis kind"""
    def __init__(s, B, kind, l, old=True):
        W = Q.W; s.kind = kind; rot = kind not in ("raw", "own"); s.R1 = B.R(kind, l, "qkv"); s.R2 = B.R(kind, l, "gu"); s.R3 = B.R(kind, l + 1, "qkv"); s.g1 = W[f"{l}.input_layernorm"]; s.g2 = W[f"{l}.post_attention_layernorm"]
        if kind == "raw": s.c1, s.c2, s.co, s.cd, s.Rv = s.g1, s.g2, None, None, None; wq, wo, wg, wd = W[f"{l}.qkv"], W[f"{l}.o"], W[f"{l}.gu"], W[f"{l}.down"]
        else:
            wq = W[f"{l}.qkv"] * s.g1[:, None]; wg = W[f"{l}.gu"] * s.g2[:, None]; wo = W[f"{l}.o"]; wd = W[f"{l}.down"]
            if rot: wq = s.R1.T @ wq; wg = s.R2.T @ wg; wo = wo @ s.R2; wd = wd @ s.R3; s.Rv = B.Rv(l); wq = wq.copy(); v = wq[:, 3072:].reshape(H, NK, HD); wq[:, 3072:] = np.einsum("igk,gkm->igm", v, s.Rv, optimize=True).reshape(H, 1024); wo = np.concatenate([s.Rv[i // 2].T @ wo[i * HD:(i + 1) * HD] for i in range(NQ)])
            else: s.Rv = None
            # column gains: |x_j| becomes the size of column j's contribution
            s.c1 = np.sqrt((wq * wq).sum(1)); wq = wq / s.c1[:, None]; s.c2 = np.sqrt((wg * wg).sum(1)); wg = wg / s.c2[:, None]
            n = (wo * wo).sum(1).reshape(NQ, HD); s.co = np.sqrt(n[0::2] + n[1::2]).reshape(-1); wo = wo / np.repeat(s.co.reshape(NK, HD), 2, 0).reshape(-1)[:, None]; wq[:, 3072:] *= s.co[None]
            s.cd = np.sqrt((wd * wd).sum(1)); wd = wd / s.cd[:, None]; wg[:, FF:] *= s.cd[None]
        s.fpw = {k: w.astype(F) for k, w in (("qkv", wq), ("o", wo), ("gu", wg), ("down", wd))}; s.q = {k: quant(w) for k, w in s.fpw.items()} if old else None
    def u1(s, h): u = urms(h); return (u if s.R1 is None else u @ s.R1) * s.c1
    def u2(s, h): u = urms(h); return (u if s.R2 is None else u @ s.R2) * s.c2

def gemv(x, w48, B, r, xb, nb=None):
    """nested {8, 4, skip} fetch at B bits per weight, fraction r of the fetched columns at 8 b; x quantised to xb bits (0 = none)"""
    d = x.shape[1]; nb = nb or (15 if xb == 8 else 2 * max(xb, 8) - 1)
    if xb: xi, sx = actq(x, xb); xh = (xi * sx).astype(F)
    else: xi, _ = actq(x, 16); xh = x
    if B >= 8: return xh @ w48[1]
    f = B / (4 + 4 * r); bn = logbins(np.abs(xi), 31 if not xb else nb); mh, mt = scan(bn, int(round(r * f * d)), nb if xb else 31), scan(bn, min(d, int(round(f * d))), nb if xb else 31)
    return (xh * mh) @ w48[1] + (xh * (mt & ~mh)) @ w48[0]

# ---------------- prefix code: 8 planes of +-1 digits; any leading b bits decode to the midpoint of their interval
def quant_prefix(w, alpha=1.0):
    """q8 in [-128, 127]; value of the leading b bits = ((q8 >> (8-b)) + 0.5) * 2^(8-b) * s, s = alpha*max/128 per 128-column group and row"""
    din, dout = w.shape; wg = w.reshape(din // G, G, dout); s = alpha * np.abs(wg).max(1, keepdims=True) / 128; s[s == 0] = 1e-8
    return np.clip(np.floor(wg / s), -128, 127).astype(np.int8).reshape(din, dout), s.astype(F)
def dec_prefix(q8, s, b):
    k = 8 - b; din, dout = q8.shape; v = ((q8 >> k).astype(F) + 0.5) * 2 ** k
    return (v.reshape(din // G, G, dout) * s).reshape(din, dout).astype(F)

def topn(v, N):
    """top-N per row by |x| code (ties in column order)"""
    m = np.zeros(v.shape, bool)
    if N > 0: np.put_along_axis(m, np.argsort(-v, 1, kind="stable")[:, :N], True, 1)
    return m

def ladder(v, B, ratios, bits):
    """one threshold, all tiers: precision of a column = f(|x| / theta). bits rises when |x| passes theta*ratios[i]; theta is the
    smallest value that keeps the row's bytes within B b/w. v: integer |x| codes (float array ok)"""
    R, d = v.shape; bud = B * d; out = np.zeros((R, d), np.int8); lo = np.full(R, 1e-3); hi = v.max(1).astype(np.float64) * 2 + 1; ra = np.array(ratios); sv = np.sort(v, 1)
    st = np.diff(np.concatenate([[0], bits])); 
    for _ in range(30):
        th = np.sqrt(lo * hi); c = np.zeros(R)
        for q, s in zip(ra, st): c += s * np.array([d - np.searchsorted(sv[i], th[i] * q, "left") for i in range(R)])
        ok = c <= bud; hi = np.where(ok, th, hi); lo = np.where(ok, lo, th)
    for q, b in zip(ra, bits): out[v >= (hi * q)[:, None]] = b
    return out

# ---------------- the hardware form of the ladder
STEP = (0, 3, 6, 10); BITS = (2, 4, 6, 8)          # a column's planes = f(its half-octave bin - cut): bins +0..2 -> 2 b, +3..5 -> 4 b, +6..9 -> 6 b, +10.. -> 8 b
def ladder_hw(v, B, nb, step=STEP):
    """v: integer |x| codes (R, d). One cut per row, found by one downward scan of the bin histogram; the planes left over go, in
    column order, to the columns that the next lower cut would upgrade. Unit = one 2-bit plane of one column. Returns bits, cut, bins."""
    bn = logbins(v, nb); R, d = v.shape; bud = int(B * d) // 2; cnt = np.zeros((R, nb + 24), np.int64); np.add.at(cnt, (np.repeat(np.arange(R), d), bn.ravel()), 1); cnt[:, 0] = 0   # x = 0 never fetched
    use = np.zeros((R, nb + 1), np.int64)                                         # planes at cut c
    for c in range(1, nb + 1): use[:, c] = sum(cnt[:, c + s:].sum(1) for s in step)
    use[:, 0] = 1 << 40; ok = use <= bud; cut = np.where(ok.any(1), ok.argmax(1), nb)  # lowest cut that fits
    rel = bn - cut[:, None]; pl = sum((rel >= s).astype(np.int8) for s in step); left = bud - use[np.arange(R), cut]
    up = np.zeros_like(rel, bool)
    for s in step: up |= rel == s - 1
    up &= bn > 0; up &= np.cumsum(up, 1) <= left[:, None]
    return ((pl + up) * 2).astype(np.int8), cut, bn

def tier_x(xi, bits, W8=7):
    """tier-coupled operand: each precision tier has its own shift so that its largest |x| fits an 8-bit signed operand"""
    v = np.abs(xi).astype(np.int64); out = np.zeros_like(xi)
    for b in BITS:
        m = bits == b; mx = np.where(m, v, 0).max(1); sh = np.maximum(0, np.ceil(np.log2(np.maximum(mx, 1) + 1)).astype(int) - W8); q = np.float64(2.0) ** sh[:, None]
        out = np.where(m, np.clip(np.round(xi / q), -127, 127) * q, out)
    return out

def quant_prefix_hw(w):
    """quant_prefix with the hardware scale format (A3 section 4): step s = S_i * s8, S_i = fp16 per row, s8 = 8 b per (row, group)"""
    din, dout = w.shape; wg = w.reshape(din // G, G, dout); s = np.abs(wg).max(1).astype(np.float64) / 128; m = s.max(0); m[m == 0] = 1e-8; S = (m / 255).astype(np.float16); S[S == 0] = np.float16(6e-8)
    s8 = np.clip(np.ceil(s / S.astype(np.float64)[None] - 1e-9), 1, 255); st = (S.astype(np.float64)[None] * s8).astype(F)[:, None]
    return np.clip(np.floor(wg / st), -128, 127).astype(np.int8).reshape(din, dout), st
