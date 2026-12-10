"""BitSieve A3 vector unit (VU): bit-exact golden model of the element ops (Run 15, 2026-12-10 AM).

Every function is the reference for one VU block of A3 §3.1 / §7.4 (spec text: A3 §7.5, added in Run 15). Numbers follow
the rules below exactly, so the RTL (Xilinx Floating-Point operators in RNE + flush-to-zero mode, DSP48E2 integer MACs and
three small SFU ROMs) can be compared bit for bit.

Number rules [spec]
  * Element format: IEEE fp32, round-to-nearest-even on every op, results with |r| < 2^-126 flushed to a signed zero (FTZ),
    no FMA (a*b+c = two roundings), no inf/NaN in normal operation. Inputs are never denormal (every producer flushes).
  * int -> fp32: RNE. fp32 -> int: RNE (ties to even), then clip.
  * Sums of n elements use the E = 16 lane order (vsum): lane l adds elements l, l+16, l+32, ... left to right
    (zero padded to a multiple of 16); then a 4-level tree, level k adds lane i and lane i + 2^(3-k)... (halves: 8, 4, 2, 1).
  * SFUs (ROM + one fp32 correction): rcp (256 x fp32 ROM + 1 Newton step), rsqrt (2 x 128 x fp32 ROM + 1 Newton step),
    exp2 for t <= 0 (256 x fp32 ROM of 2^(k/256) + linear term d*ln2).
  * Integer MAC array (M = 128): INT8 x INT8 (QK) and UINT8 x INT8 (AV) products, exact int32 accumulation.
Ops
  vsum, vmax_abs, rcp, rsqrt, exp2, q8 (INT8 quantiser of x for the engine / q for QK), q8_kv (+ FP16 scale for the KV cache),
  final_scale (engine y_int -> fp32), rmsnorm, rope, silu_mul, resid_add, attn_head (online softmax in blocks of BS positions,
  QK on INT8, P*s_v re-quantised to UINT8 per block for the AV MACs).
All functions are vectorised over leading axes; the same code produces the study numbers and the test vectors.
"""
import numpy as np

F32 = np.float32
TINY = F32(2.0 ** -126)
INV127 = F32(1.0 / 127.0)
INV255 = F32(1.0 / 255.0)
LN2 = F32(np.log(2.0))
NLOG2E = F32(-1.0 / np.log(2.0))                       # -log2(e)
EPS = F32(1e-6)                                         # Qwen3 rms_norm_eps
HD = 128
KSCL = F32(1.0 / np.log(2.0) / np.sqrt(HD))             # log2(e)/sqrt(d_head): scores come out in log2 units
BS_DEFAULT = 256                                        # online-softmax block (A3 §3.1, Run 11)

# element-format hook (study variants only; the spec is fp32): R(x) rounds an fp32 result to the element format
def _r_fp32(a):
    a = np.asarray(a, F32)
    return np.where(np.abs(a) < TINY, np.copysign(F32(0), a), a).astype(F32)

def _r_bf16(a):
    a = _r_fp32(a); u = a.view(np.uint32).astype(np.uint64)
    u = ((u + 0x7FFF + ((u >> 16) & 1)) >> 16) << 16
    return u.astype(np.uint32).view(F32)

def _r_fp16(a):
    with np.errstate(over="ignore"):
        return _r_fp32(np.asarray(a, F32).astype(np.float16).astype(F32))

FMT = {"fp32": _r_fp32, "bf16": _r_bf16, "fp16": _r_fp16}
R = _r_fp32                                             # current element rounding (set_format)
OPT = {"exp_bits": 8, "exp_lin": True, "p_u8": True, "q_int": True, "kv_int": True, "ksm": False}   # study knobs; spec = defaults


def set_format(name="fp32", **opt):
    global R
    R = FMT[name]; OPT.update({"exp_bits": 8, "exp_lin": True, "p_u8": True, "q_int": True, "kv_int": True, "ksm": False}); OPT.update(opt)


def ftz(a): return _r_fp32(a)
def fmul(a, b): return R(np.multiply(np.asarray(a, F32), np.asarray(b, F32), dtype=F32))
def fadd(a, b): return R(np.add(np.asarray(a, F32), np.asarray(b, F32), dtype=F32))
def fsub(a, b): return R(np.subtract(np.asarray(a, F32), np.asarray(b, F32), dtype=F32))
def i2f(n): return R(np.asarray(n, np.int64).astype(np.float64).astype(F32))       # int64 (|n| < 2^53) -> fp32 RNE
def f2i(a): return np.rint(np.asarray(a, F32)).astype(np.int64)                     # RNE, ties to even
def ldexp(a, n): return _r_fp32(np.ldexp(np.asarray(a, F32), np.asarray(n, np.int64)).astype(F32))
def bits(a): return np.asarray(a, F32).view(np.uint32)
def from_bits(u): return np.asarray(u, np.uint32).view(F32)


def vsum(v):
    """lane-ordered sum over the last axis (E = 16 lanes, then a halving tree)."""
    v = np.asarray(v, F32); n = v.shape[-1]; p = (-n) % 16
    if p: v = np.concatenate([v, np.zeros(v.shape[:-1] + (p,), F32)], -1)
    acc = v[..., 0:16]
    for k in range(1, v.shape[-1] // 16): acc = fadd(acc, v[..., 16 * k:16 * k + 16])
    for h in (8, 4, 2, 1): acc = fadd(acc[..., :h], acc[..., h:2 * h])
    return acc[..., 0]


def vmax_abs(v): return np.abs(np.asarray(v, F32)).max(-1)


# ------------------------------------------------------------------ SFU ROMs (fp32 words)
def rom_rcp():
    i = np.arange(256); return F32(1.0 / (1.0 + (i + 0.5) / 256.0))
def rom_rsqrt():
    k = np.arange(128); m = 1.0 + (k + 0.5) / 128.0
    return np.concatenate([1.0 / np.sqrt(m), 1.0 / np.sqrt(2.0 * m)]).astype(F32)
def rom_exp2(bits_=8):
    return F32(2.0 ** (np.arange(2 ** bits_) / 2.0 ** bits_))
ROM_RCP, ROM_RSQRT = rom_rcp(), rom_rsqrt()
ROM_EXP2 = {b: rom_exp2(b) for b in (6, 8, 10)}


def _ef(a):
    u = bits(a).astype(np.int64); return ((u >> 23) & 0xFF) - 127, u & 0x7FFFFF


def rcp(a):
    """1/a for a > 0 normal: r0 = ROM[frac[22:15]] * 2^-e, then r1 = r0 * (2 - a*r0)."""
    a = np.asarray(a, F32); e, f = _ef(a)
    r0 = ldexp(ROM_RCP[f >> 15], -e)
    return fmul(r0, fsub(F32(2.0), fmul(a, r0)))


def rsqrt(a):
    """1/sqrt(a) for a > 0 normal: odd = e mod 2, r0 = ROM[odd*128 + frac[22:16]] * 2^-((e-odd)/2),
    then r1 = r0 * (1.5 - (0.5*a)*(r0*r0))."""
    a = np.asarray(a, F32); e, f = _ef(a); odd = e % 2
    r0 = ldexp(ROM_RSQRT[odd * 128 + (f >> 16)], -((e - odd) // 2))
    return fmul(r0, fsub(F32(1.5), fmul(fmul(a, F32(0.5)), fmul(r0, r0))))


def exp2(t):
    """2^t for t <= 0: t < -126 -> +0; n = floor(t), f = t - n (exact), k = floor(256 f), d = f - k/256 (exact),
    y = ROM[k] * (1 + d*ln2), result = y * 2^n (FTZ)."""
    t0 = np.asarray(t, F32); b = OPT["exp_bits"]; sc = F32(2.0 ** b)
    bad = ~np.isfinite(t0); t = np.where(bad | (t0 < F32(-126.0)), F32(0), t0).astype(F32)   # non-finite only in study variants
    n = np.floor(t).astype(np.int64)
    f = fsub(t, i2f(n))
    k = np.floor(fmul(f, sc)).astype(np.int64)
    k = np.minimum(k, 2 ** b - 1)
    y = ROM_EXP2[b][k]
    if OPT["exp_lin"]:
        d = fsub(f, fmul(i2f(k), F32(1.0 / 2.0 ** b)))
        y = fmul(y, fadd(F32(1.0), fmul(d, LN2)))
    out = ldexp(y, n)
    out = np.where(t0 < F32(-126.0), F32(0.0), out)
    return np.where(bad & ~(t0 == -np.inf), F32(np.nan), out).astype(F32)


# ------------------------------------------------------------------ element ops
def q8(v):
    """INT8 quantiser (x for the engine, q for QK): m = max|v|, s = m*(1/127), k = rcp(m)*127, q = clip(rne(v*k), +-127).
    Returns (q int64, s fp32). m = 0 -> q = 0, s = 0."""
    v = np.asarray(v, F32); m = vmax_abs(v)[..., None]
    z = m == 0; ms = np.where(z, F32(1.0), m)
    s = np.where(z, F32(0), fmul(ms, INV127))
    k = fmul(rcp(ms), F32(127.0))
    q = np.clip(f2i(fmul(v, k)), -127, 127); q[np.broadcast_to(z, q.shape)] = 0
    return q, s[..., 0]


def q8_kv(v):
    """KV-cache quantiser: as q8, the stored scale is FP16 (RNE of s); the dequantiser uses that FP16 value."""
    q, s = q8(v); return q, s.astype(np.float16)


def final_scale(y_int, s_x, S):
    """engine y_int (36 b) -> fp32: c_i = (s_x * 2^-4) * S_i, y_i = fp32(y_int) * c_i."""
    c = fmul(fmul(np.asarray(s_x, F32)[..., None], F32(0.0625)), np.asarray(S, np.float16).astype(F32))
    return fmul(i2f(y_int), c)


def rmsnorm(h, g):
    """ss = vsum(h*h); a = ss*(1/d) + eps; r = rsqrt(a); y = (h*r)*g   (d = 1024 or 128: 1/d is exact)."""
    h = np.asarray(h, F32); d = h.shape[-1]
    ss = vsum(fmul(h, h)); a = fadd(fmul(ss, F32(1.0 / d)), EPS)
    r = rsqrt(a)[..., None]
    return fmul(fmul(h, r), np.asarray(g, F32))


def rope_table(n_pos, hd=HD, theta=1e6):
    """cos/sin rows per position (fp32, RNE from float64), 64 values each; stored in DDR, 512 B per position [spec]."""
    inv = 1.0 / theta ** (np.arange(0, hd, 2, dtype=np.float64) / hd)
    f = np.outer(np.arange(n_pos), inv)
    return np.cos(f).astype(F32), np.sin(f).astype(F32)


def rope(x, c, s):
    """rotate-half RoPE: o1 = x1*c - x2*s, o2 = x2*c + x1*s (x1 = x[:64], x2 = x[64:]); c, s broadcast over heads."""
    x = np.asarray(x, F32); h = x.shape[-1] // 2; x1, x2 = x[..., :h], x[..., h:]
    return np.concatenate([fsub(fmul(x1, c), fmul(x2, s)), fadd(fmul(x2, c), fmul(x1, s))], -1)


def silu_mul(g, u):
    """z = -|g|*log2e, e = exp2(z), r = rcp(1 + e); sig = r (g >= 0) or e*r (g < 0); out = (g*sig)*u."""
    g = np.asarray(g, F32); e = exp2(fmul(np.abs(g), NLOG2E)); r = rcp(fadd(F32(1.0), e))
    sig = np.where(g >= 0, r, fmul(e, r))
    return fmul(fmul(g, sig), np.asarray(u, F32))


def resid_add(h, y): return fadd(h, y)


# ------------------------------------------------------------------ attention (one decode step, all heads)
def attn_decode(q_int, s_q, K, sK, V, sV, BS=BS_DEFAULT, trace=None):
    """q_int (H, 128) int, s_q (H,) fp32; K, V (Hk, n, 128) int8 cache incl. the new position; sK, sV (Hk, n) fp16.
    Online softmax over blocks of BS positions, per head h (kv head h // (H/Hk)):
      cq = s_q*KSCL;  sc_p = (fp32(q.k_p) * sK_p) * cq                       (log2 units)
      per block: mb = max sc; m' = max(m, mb); alpha = exp2(m - m'); p = exp2(sc - m')
                 l = l*alpha + vsum(p);  w = p*sV_p;  wm = max w; sw = wm/255 (wm*INV255); kw = rcp(wm)*255
                 wq = clip(rne(w*kw), 0, 255);  acc_d = sum_p wq_p*V_pd (int);  o_d = o_d*alpha + fp32(acc_d)*sw
                 (first block: l = vsum(p), o = fp32(acc)*sw; wm = 0 -> the block adds nothing to o)
      out = o * rcp(l).   Returns (H, 128) fp32."""
    H = q_int.shape[0]; Hk, n, _ = K.shape; rep = H // Hk
    Kh = np.repeat(K, rep, 0); Vh = np.repeat(V, rep, 0)
    sKh = np.repeat(np.asarray(sK, np.float16).astype(F32), rep, 0); sVh = np.repeat(np.asarray(sV, np.float16).astype(F32), rep, 0)
    dot = np.einsum("hd,hnd->hn", q_int.astype(np.int64), Kh.astype(np.int64))
    cq = fmul(np.asarray(s_q, F32), KSCL)[:, None]
    sc = fmul(fmul(i2f(dot), sKh), cq)
    m = l = o = None
    for b0 in range(0, n, BS):
        sl = slice(b0, min(n, b0 + BS)); s_b = sc[:, sl]
        mb = s_b.max(1, keepdims=True)
        mn = mb if m is None else np.maximum(m, mb)
        p = exp2(fsub(s_b, mn)); lb = vsum(p)[:, None]
        w = fmul(p, sVh[:, sl])
        if OPT["p_u8"]:
            wm = w.max(1, keepdims=True); zz = wm == 0; wms = np.where(zz, F32(1), wm)
            sw = np.where(zz, F32(0), fmul(wms, INV255)); kw = fmul(rcp(wms), F32(255.0))
            wq = np.clip(f2i(fmul(w, kw)), 0, 255); wq[np.broadcast_to(zz, wq.shape)] = 0
            acc = np.einsum("hn,hnd->hd", wq, Vh[:, sl].astype(np.int64))
            ob = fmul(i2f(acc), sw)
        else:
            ob = R(np.einsum("hn,hnd->hd", w.astype(np.float64), Vh[:, sl].astype(np.float64)).astype(F32))
        if m is None: l, o = lb, ob
        else:
            al = exp2(fsub(m, mn)); l = fadd(fmul(l, al), lb); o = fadd(fmul(o, al), ob)
        if trace is not None: trace.append(dict(b0=b0, m=mn[:, 0].copy(), l=l[:, 0].copy()))
        m = mn
    return fmul(o, rcp(l))


def attn_prefill(q_int, s_q, K, sK, V, sV, BS=BS_DEFAULT):
    """Teacher-forced (causal) version of attn_decode for all T query positions at once; row t equals attn_decode with
    the cache cut at t (same ops, same order; masked positions give p = +0, which leaves every sum unchanged).
    q_int (H, T, 128), s_q (H, T); K, V (Hk, T, 128); sK, sV (Hk, T). Returns (H, T, 128)."""
    H, T, _ = q_int.shape; Hk = K.shape[0]; rep = H // Hk
    sKh = np.repeat(np.asarray(sK, np.float16).astype(F32), rep, 0); sVh = np.repeat(np.asarray(sV, np.float16).astype(F32), rep, 0)
    dot = np.matmul(q_int.reshape(Hk, rep * T, HD).astype(F32), K.astype(F32).transpose(0, 2, 1)).reshape(H, T, T)  # exact (< 2^24)
    cq = fmul(np.asarray(s_q, F32), KSCL)[:, :, None]
    dotf = i2f(dot.astype(np.int64)) if (OPT["q_int"] and OPT["kv_int"]) else R(dot.astype(F32))   # study: float q/K
    sc = fmul(fmul(dotf, sKh[:, None, :]), cq)
    tq = np.arange(T)[:, None]
    m = l = o = None
    for b0 in range(0, T, BS):
        b1 = min(T, b0 + BS); pos = np.arange(b0, b1)[None, :]; valid = pos <= tq            # (T, nb)
        act = (tq[:, 0] >= b0)                                                                # queries that see this block
        s_b = np.where(valid[None], sc[:, :, b0:b1], F32(-np.inf))
        mb = s_b.max(2, keepdims=True)
        if m is None: mn = mb
        else: mn = np.where(act[None, :, None], np.maximum(m, mb), m)
        with np.errstate(invalid="ignore"):
            p = np.where(valid[None], exp2(np.where(valid[None], fsub(s_b, mn), F32(0))), F32(0))
        pz = np.zeros(p.shape[:-1] + (BS,), F32); pz[..., :b1 - b0] = p; lb = vsum(pz)[..., None]
        w = fmul(p, sVh[:, None, b0:b1])
        Vb = np.repeat(V[:, b0:b1], rep, 0).astype(F32)                                       # (H, nb, 128)
        if OPT["p_u8"]:
            wm = w.max(2, keepdims=True); zz = wm == 0; wms = np.where(zz, F32(1), wm)
            sw = np.where(zz, F32(0), fmul(wms, INV255)); kw = fmul(rcp(wms), F32(255.0))
            wq = np.clip(f2i(fmul(w, kw)), 0, 255); wq = np.where(zz, 0, wq)
            acc = np.matmul(wq.astype(F32), Vb)                                               # exact (< 2^24)
            ob = fmul(i2f(acc.astype(np.int64)), sw)
        else:
            ob = R(np.matmul(w.astype(np.float64), Vb.astype(np.float64)).astype(F32))
        if m is None: l, o = lb, ob
        else:
            al = exp2(fsub(m, mn))
            l = np.where(act[None, :, None], fadd(fmul(l, al), lb), l)
            o = np.where(act[None, :, None], fadd(fmul(o, al), ob), o)
        m = mn
    return fmul(o, rcp(l))
