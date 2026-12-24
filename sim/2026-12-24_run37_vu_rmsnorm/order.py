"""Run 37: does the sum order of RMSNorm matter numerically? (decides whether a faster vsum order is worth a spec change)

Compares, against a float64 reference, the A3 §7.5 lane order (16 lanes, then tree 8-4-2-1) with an interleaved order that
a 7-cycle fp32 adder can run at one beat per cycle for a single vector (16 lanes x 8 partial sums, tree over 128).
Inputs: the 12 real Qwen3-0.6B RMSNorm inputs of the Run-15 token vectors (h_in, h1 of layers 0 / 13 / 27, q / k heads)
and 2 000 random log-normal vectors of d = 1 024. Output: order.json (relative error of ss and max |dy| in ulp).
usage (repo root): python3 sim/2026-12-24_run37_vu_rmsnorm/order.py
"""
import json, os, sys
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import gen_vectors as gv
vu = gv.vu; F32 = np.float32


def vsum_inter(v, P=8):
    v = np.asarray(v, F32); n = v.shape[-1]; W = 16 * P; p = (-n) % W
    if p: v = np.concatenate([v, np.zeros(v.shape[:-1] + (p,), F32)], -1)
    acc = v[..., :W]
    for k in range(1, v.shape[-1] // W): acc = vu.fadd(acc, v[..., W * k:W * (k + 1)])
    h = W // 2
    while h: acc = vu.fadd(acc[..., :h], acc[..., h:2 * h]); h //= 2
    return acc[..., 0]


def norm(h, g, vs):
    d = h.shape[-1]; ss = vs(vu.fmul(h, h)); a = vu.fadd(vu.fmul(ss, F32(1.0 / d)), vu.EPS)
    return ss, vu.fmul(vu.fmul(h, vu.rsqrt(a)[..., None]), g)


def ulp_diff(a, b):
    ia = a.view(np.int32).astype(np.int64); ib = b.view(np.int32).astype(np.int64)
    ia = np.where(ia < 0, -(ia & 0x7FFFFFFF), ia); ib = np.where(ib < 0, -(ib & 0x7FFFFFFF), ib)
    return np.abs(ia - ib)


def study(h, g):
    ref = (h.astype(np.float64) ** 2).sum(-1)
    s1, y1 = norm(h, g, vu.vsum); s2, y2 = norm(h, g, vsum_inter)
    ok = ref > 0
    e1 = np.abs(s1[ok] / ref[ok] - 1); e2 = np.abs(s2[ok] / ref[ok] - 1)
    yref = h.astype(np.float64) / np.sqrt(ref[:, None] / h.shape[-1] + 1e-6) * g
    return dict(n=int(len(h)), ss_rel_err_spec_max=float(e1.max()), ss_rel_err_inter_max=float(e2.max()),
                ss_rel_err_spec_mean=float(e1.mean()), ss_rel_err_inter_mean=float(e2.mean()),
                ss_bits_differ_frac=float(np.mean(s1 != s2)), y_ulp_spec_vs_inter_max=int(ulp_diff(y1, y2).max()),
                y_relerr_spec_vs_f64_max=float(np.max(np.abs(y1 - yref) / (np.abs(yref) + 1e-30))),
                y_relerr_inter_vs_f64_max=float(np.max(np.abs(y2 - yref) / (np.abs(yref) + 1e-30))))


if __name__ == "__main__":
    out = {}
    rows = []
    for L in (0, 13, 27):
        D = os.path.join(gv.V15, f"token_L{L}_p299")
        rows += [(gv.rd32(f"{D}/h_in.hex"), gv.rd32(f"{D}/g_in.hex")), (gv.rd32(f"{D}/h1.hex"), gv.rd32(f"{D}/g_post.hex"))]
    out["real_d1024"] = study(np.stack([r[0] for r in rows]), rows[0][1] * 0 + 1)
    rng = np.random.default_rng(3737)
    h = (np.exp(rng.normal(0, 1.0, (2000, 1024))) * rng.choice([-1, 1], (2000, 1024))).astype(F32)
    out["random_d1024"] = study(h, np.ones(1024, F32))
    json.dump(out, open(os.path.join(H, "order.json"), "w"), indent=1); print(json.dumps(out, indent=1))
