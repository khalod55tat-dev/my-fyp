"""Run 10 shared code: the tied Qwen3-0.6B LM head (151 936 x 1024) under the BitSieve datapath rules.

Same rules as Runs 6-7 (A3 §4, §6.1): INT8 per-token symmetric activation x, G = 128 groups along d_in per output row,
INT4 sign-magnitude t in [-7, 7] (RTN, s = max|w_group| / 7), nested residual r in [-8, 7] (W8 = s(t + r/16)),
column choice by the hardware Ckt-1 scan (run7lib.scan / bins = budget_masks_hw()).
Float group scales (as Run 7); the hardware s8 x FP16 format adds <= 1 % weight error (Run 8) and is ignored here.
"""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/sim/2026-12-06_run7_qwen3_perlayer")
G = 128; V = 151936; D = 1024

def load_embed(path=f"{ROOT}/models/qwen3-0.6b/model.safetensors", rows=None):
    """reads only model.embed_tokens.weight (BF16 -> fp32), shape (V, 1024)"""
    with open(path, "rb") as f:
        n = int.from_bytes(f.read(8), "little"); hdr = json.loads(f.read(n))
    v = hdr["model.embed_tokens.weight"]; a, b = v["data_offsets"]
    mm = np.memmap(path, np.uint8, "r", offset=8 + n)
    if rows: b = a + rows * D * 2
    u = np.frombuffer(mm[a:b], np.uint16).astype(np.uint32) << 16
    return np.ascontiguousarray(u.view(np.float32).reshape(-1, D))

def quant_rows(W):
    """per-row, per-128-column group RTN: returns W4 = s*t and dW = s*r/16 (so W8 = W4 + dW), plus clip stats"""
    Vr = W.shape[0]; wg = W.reshape(Vr, D // G, G)
    s = np.abs(wg).max(2, keepdims=True) / 7.0; s[s == 0] = 1e-8
    t = np.clip(np.round(wg / s), -7, 7)
    rr = np.round((wg - s * t) / (s / 16)); r = np.clip(rr, -8, 7)
    W4 = (s * t).reshape(Vr, D).astype(np.float32); dW = (s * r / 16).reshape(Vr, D).astype(np.float32)
    return W4, dW, dict(r_clip=float((rr != r).mean()), t_zero=float((t == 0).mean()))

def actq(x):
    sx = np.abs(x).max(1, keepdims=True) / 127.0; sx[sx == 0] = 1e-8
    xi = np.clip(np.round(x / sx), -127, 127); return xi, sx

def bits_of(v):
    import run7lib as R; return R.bins(v)

def scan(v, Ns):
    import run7lib as R; return R.scan(R.bins(v), Ns)

MENU = {"S2.0": ("S", 2.0, 0), "S2.5": ("S", 2.5, 0), "S3.0": ("S", 3.0, 0), "S3.5": ("S", 3.5, 0),
        "N3.0": ("N", 3.0, 0.05), "N3.5": ("N", 3.5, 0.10), "N4.0": ("N", 4.0, 0.15), "N5.0": ("N", 5.0, 0.30)}

def masks(xi, opt):
    """per-token column masks (hi, any) from the hardware scan for a budget option"""
    kind, B, r = MENU[opt]; v = np.abs(xi)
    if kind == "S":
        (m,) = scan(v, (int(round(B / 4 * D)),)); return np.zeros_like(m), m
    f = B / (4 + 4 * r); mh, ma = scan(v, (int(round(r * f * D)), int(round(f * D)))); return mh, ma
