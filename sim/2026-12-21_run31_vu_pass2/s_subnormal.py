"""Run 31 side check [meas, real weights]: the per-row FP16 super-scales S_i of the Qwen3-0.6B head (and of the layer
matrices) - how many are fp16 subnormals, and what an exponent-offset fp16 (S * 2^10 stored, all normal) would change
in weight-error energy (sum (w - q*s_hw)^2 / sum w^2) on the INT8 row copy (q = 16 t + r). Output: s_subnormal.json.
usage (repo root): python3 sim/2026-12-21_run31_vu_pass2/s_subnormal.py"""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model"); sys.path.insert(0, f"{ROOT}/model/golden")
import qwen3np as Q, bitsieve_a3 as A
SUBN = 6.103515625e-05


def scales(w, off):
    """hw_scales with S stored as fp16(S * 2^off) / 2^off (off = 0: A3 as written)."""
    d_out, d_in = w.shape; s = np.abs(w.reshape(d_out, d_in // 128, 128)).max(2) / 7.0
    smax = s.max(1); smax[smax == 0] = 1e-8
    S = ((smax / 255.0) * 2.0 ** off).astype(np.float16).astype(np.float64) / 2.0 ** off
    S[S == 0] = 6e-8
    s8 = np.clip(np.ceil(s / S[:, None] - 1e-9), 1, 255)
    return S, S[:, None] * s8


def err(w, s_hw):
    t, r = A.quantise(w, s_hw); q = (16 * t.astype(np.float64) + r) / 16.0
    wq = (q.reshape(w.shape[0], -1, 128) * s_hw[:, :, None]).reshape(w.shape)
    return float(((w - wq) ** 2).sum()), float((w ** 2).sum())


Q.load(f"{ROOT}/models/qwen3-0.6b"); out = {}
mats = {"head (embed)": Q.W["embed"]}                     # (vocab, d) = (d_out, d_in)
for L in (0, 13, 27):
    for g in ("qkv", "o", "gu", "down"): mats[f"{L}.{g}"] = Q.W[f"{L}.{g}"].T   # qwen3np stores (d_in, d_out)
rng = np.random.default_rng(31)
for nm, W in mats.items():
    rows = np.sort(rng.choice(W.shape[0], min(16384, W.shape[0]), replace=False)); w = W[rows].astype(np.float64)
    if w.shape[1] % 128: continue
    S0, h0 = scales(w, 0); S1, h1 = scales(w, 10)
    e0, n = err(w, h0); e1, _ = err(w, h1)
    out[nm] = dict(rows=int(len(rows)), shape=list(W.shape), S_min=float(S0.min()), S_max=float(S0.max()),
                   subnormal_frac=float((S0 < SUBN).mean()), err_energy_fp16=e0 / n, err_energy_offset10=e1 / n,
                   rel_change=(e1 - e0) / e0)
    print(nm, out[nm], flush=True)
json.dump(out, open(f"{HERE}/s_subnormal.json", "w"), indent=1)
