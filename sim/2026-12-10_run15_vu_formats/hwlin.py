"""Run 15 shared code: Qwen3-0.6B forward pass with the A3 engine (N3.0, hardware weight format) and the A3 VU ops.

Engine (A3 §4, §6): hardware weight format of the Run-8 golden model (hw_scales: s8 per (row, group) x FP16 super-scale
S_i; RTN INT4 t + residual r), N3.0 nested budgets (budgets(M1, 3.0, 0.05)), hardware tier map (run7lib.scan == the
golden front-end, Run 8). y_int = sum_g s8 * sum_j x_j (16 t [any] + r [hi]):
  lin mode "approx": one fp32 matmul per plane set (operands are integers; float rounding ~1e-7 relative)  -> study
  lin mode "exact" : the same in float64 (all partial sums < 2^53, so y_int is exact)                     -> token case
VU: model/golden/vu_a3.py (bit-exact spec) or the "ideal" numpy fp32 VU of model/qwen3np.py (FP softmax / KV, as Runs 6-14).
"""
import sys, os, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model"); sys.path.insert(0, f"{ROOT}/model/golden"); sys.path.insert(0, f"{ROOT}/sim/2026-12-06_run7_qwen3_perlayer")
import qwen3np as Q, bitsieve_a3 as A, vu_a3 as V
from run7lib import bins as rbins, scan as rscan
F32 = np.float32
KSM = {}                     # layer -> (8, 128) fp32 per-channel K smoothing factors c (Run 15 fix candidate, A3 §7.5)
CAP = None                   # dict -> layer_spec stores max|k after RoPE| per (kv head, channel) (calibration pass)
HW = {}                      # name -> (t int8 (d_out,d_in), r int8, s8 uint8 (d_out,ng), S fp16 (d_out,))
CFG = {"B": 3.0, "rh": 0.05, "mode": A.M1}


def hw(name):
    if name not in HW:
        w = Q.W[name].T.astype(np.float64)                     # (d_out, d_in)
        s8, S, shw = A.hw_scales(w); t, r = A.quantise(w, shw)
        HW[name] = (t, r, s8, S)
    return HW[name]


def tiers(xq, d_in):
    """hardware tier map for each row of xq (T, d_in) int: 2 hi, 1 lo, 0 skip (N3.0)."""
    Nh, Na = A.budgets(CFG["mode"], CFG["B"], CFG["rh"], d_in)
    mh, ma = rscan(rbins(np.abs(xq)), (Nh, Na))
    return mh, ma


def y_int(xq, name, exact=False):
    t, r, s8, S = hw(name); d_out, d_in = t.shape; ng = d_in // A.G
    s8e = np.repeat(s8, A.G, 1)                                 # (d_out, d_in)
    dt = np.float64 if exact else F32
    Aw = (16 * t.astype(dt) * s8e).T; Rw = (r.astype(dt) * s8e).T
    mh, ma = tiers(xq, d_in)
    xa = (xq * ma).astype(dt); xh = (xq * mh).astype(dt)
    y = xa @ Aw + xh @ Rw
    return np.rint(y).astype(np.int64), S


def lin_spec(x, name, exact=False):
    """VU q8 -> engine (N3.0) -> VU final scale."""
    xq, sx = V.q8(x); yi, S = y_int(xq, name, exact)
    return V.final_scale(yi, sx, S)


def lin_fpw(x, name):
    return V.R((np.asarray(x, F32) @ Q.W[name]).astype(F32))


def lin_ideal(x, w, name):
    """for qwen3np.hidden (ideal fp32 VU): float INT8 quantiser + the same engine, float scale."""
    sx = np.abs(x).max(1, keepdims=True) / 127.0; sx[sx == 0] = 1e-8
    xq = np.clip(np.round(x / sx), -127, 127).astype(np.int64)
    yi, S = y_int(xq, name)
    return (yi.astype(np.float64) * (sx / 16.0) * S.astype(np.float64)[None]).astype(F32)


def layer_spec(h, l, rt, lin, BS=V.BS_DEFAULT, keep=None):
    """one decoder layer for all T positions of a sequence (teacher forcing), VU ops from vu_a3. h (T, 1024) fp32.
    rt = (cos, sin) rows (T, 64). keep: dict to receive the intermediates (token case)."""
    T = h.shape[0]; W = Q.W
    x = V.rmsnorm(h, W[f"{l}.input_layernorm"])
    y = lin(x, f"{l}.qkv")
    q = y[:, :2048].reshape(T, 16, 128); k = y[:, 2048:3072].reshape(T, 8, 128); v = y[:, 3072:].reshape(T, 8, 128)
    qn = V.rmsnorm(q, W[f"{l}.self_attn.q_norm"]); kn = V.rmsnorm(k, W[f"{l}.self_attn.k_norm"])
    c, s = rt[0][:, None, :], rt[1][:, None, :]
    qr = V.rope(qn, c, s); kr = V.rope(kn, c, s)
    if CAP is not None: CAP[l] = np.maximum(CAP.get(l, 0), np.abs(kr).max(0))
    if V.OPT.get("ksm") and l in KSM:                          # K smoothing: k' = k * (1/c), q' = q * c (exact fold)
        c = KSM[l]; kr = V.fmul(kr, V.F32(1.0) / c); qr = V.fmul(qr, np.repeat(c, 2, 0))
    qi, sq = V.q8(qr); ki, sk = V.q8_kv(kr); vi, sv = V.q8_kv(v)
    if not V.OPT["q_int"]: qi, sq = qr, np.ones(qr.shape[:2], F32)                       # study ablations only
    if not V.OPT["kv_int"]: ki, sk, vi, sv = kr, np.ones(kr.shape[:2], np.float16), v, np.ones(v.shape[:2], np.float16)
    att = V.attn_prefill(qi.transpose(1, 0, 2), sq.T, ki.transpose(1, 0, 2), sk.T, vi.transpose(1, 0, 2), sv.T, BS)
    a = att.transpose(1, 0, 2).reshape(T, 2048)
    yo = lin(a, f"{l}.o"); h1 = V.resid_add(h, yo)
    x2 = V.rmsnorm(h1, W[f"{l}.post_attention_layernorm"])
    gu = lin(x2, f"{l}.gu"); m = V.silu_mul(gu[:, :3072], gu[:, 3072:])
    yd = lin(m, f"{l}.down"); h2 = V.resid_add(h1, yd)
    if keep is not None:
        keep.update(x=x, qkv=y, qn=qn, kn=kn, qr=qr, kr=kr, qi=qi, sq=sq, ki=ki, sk=sk, vi=vi, sv=sv, att=a, yo=yo, h1=h1,
                    x2=x2, gu=gu, m=m, yd=yd, h2=h2)
    return h2


def hidden_spec(ids, lin, BS=V.BS_DEFAULT, upto=None, keep_layer=None, keep=None):
    T = len(ids); h = Q.W["embed"][ids].astype(F32); rt = V.rope_table(T)
    hs = []
    for l in range(Q.CFG["num_hidden_layers"] if upto is None else upto):
        if keep_layer == l: hs.append(h.copy())
        h = layer_spec(h, l, rt, lin, BS, keep if keep_layer == l else None)
    return h, hs


def logits_spec(h): return V.rmsnorm(h, Q.W["norm"]) @ Q.W["embed"].T
