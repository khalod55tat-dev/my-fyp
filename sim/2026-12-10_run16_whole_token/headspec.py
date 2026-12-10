"""Run 16 shared code: the A3 two-pass LM head, bit-exact (A3 §4 head rule, §6.6, §7.4 step 7).

Head = tied embedding W (151 936 x 1024) of Qwen3-0.6B.
  screen planes  : ONE super-scale Su for the whole matrix (Run 12 head rule), s8u per (row, group), RTN t / residual r
  row-major copy : per-row S_i, s8 per (row, group), q = 16 t + r (INT8), 1 034 B per row (pass 2)
Pass 1 (engine, M1 N3.0): y_int_i = sum_g s8u_ig * sum_j x_j (16 t_ij [any] + r_ij [hi])      (36-b reduce output)
Tracker : the K rows with the largest {y_int + 2^35, ~row} (golden topk_reference / topk_tracker; ties -> lower row)
Pass 2 (VU): y2_i = sum_g s8_ig * sum_j q_ij x_j (exact int), z_i = final_scale(y2_i, s_x, S_i) (A3 §7.5 fp32 rules)
Greedy (VU): token = argmax_i z_i over the K refined rows, ties -> lower row id.
Merged logits (for KL only; the hardware never has them): screen logit fp32(y_int)*((s_x/16)*Su) outside the K rows.
All integer sums are done in float32 on integer operands; every partial sum is < 2^24, so they are exact
(bound: 128 * (16*7 + 8) * 127 < 2^24 for the screen, 128 * 127 * 127 < 2^24 for pass 2)."""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model"); sys.path.insert(0, f"{ROOT}/model/golden")
import qwen3np as Q, bitsieve_a3 as A, vu_a3 as V
F32 = np.float32; NV, D, NG, G = 151936, 1024, 8, 128
HQ = {}


def build():
    """quantise the head once (cached in work/run16/head_q.npz, ~0.6 GB, git-ignored)."""
    if HQ: return HQ
    f = f"{ROOT}/work/run16/head_q.npz"
    if os.path.exists(f):
        d = np.load(f); HQ.update({k: d[k] for k in d.files}); return HQ
    E = Q.W["embed"]; ch = 8192                                             # row chunks (memory)
    sg = np.concatenate([np.abs(E[r:r + ch].astype(np.float64).reshape(-1, NG, G)).max(2) / 7.0 for r in range(0, NV, ch)])
    Su = np.float16(sg.max() / 255.0); s8u = np.clip(np.ceil(sg / np.float64(Su) - 1e-9), 1, 255).astype(np.uint8); del sg
    q8 = np.zeros((NV, D), np.int8); s8 = np.zeros((NV, NG), np.uint8); S = np.zeros(NV, np.float16)
    tu = np.zeros((NV, D), np.int8); ru = np.zeros((NV, D), np.int8)
    for r in range(0, NV, ch):                                              # same functions as the layers (Run 8)
        sl = slice(r, min(NV, r + ch)); W = E[sl].astype(np.float64)
        s8[sl], S[sl], shw = A.hw_scales(W); t, rr = A.quantise(W, shw)
        q8[sl] = (16 * t.astype(np.int16) + rr).astype(np.int8)
        tu[sl], ru[sl] = A.quantise(W, np.float64(Su) * s8u[sl])
    os.makedirs(os.path.dirname(f), exist_ok=True)
    np.savez(f, q8=q8, s8=s8, S=S, tu=tu, ru=ru, s8u=s8u, Su=np.array([Su]))
    HQ.update(q8=q8, s8=s8, S=S, tu=tu, ru=ru, s8u=s8u, Su=np.array([Su])); return HQ


def budgets(): return A.budgets(A.M1, 3.0, 0.05, D)


def tiers_hw(xq):
    """golden front-end tier map (2 hi, 1 lo, 0 skip) for each row of xq (n, 1024)."""
    Nh, Na = budgets()
    return np.stack([A.front_end(x.astype(np.int8), Nh, Na, A.M1)["tiers"] for x in np.atleast_2d(xq)])


def screen(xq, tiers, rows=slice(None), chunk=16384):
    """pass-1 y_int (n_rows, n) int64 for the columns xq (n, 1024) with tier maps (n, 1024)."""
    h = build(); xq = np.atleast_2d(xq).astype(np.int64); tiers = np.atleast_2d(tiers)
    xa = (xq * (tiers > 0)).astype(F32); xh = (xq * (tiers == 2)).astype(F32)
    tu, ru, s8u = h["tu"][rows], h["ru"][rows], h["s8u"][rows]
    n = tu.shape[0]; y = np.zeros((n, xq.shape[0]), np.int64)
    for r0 in range(0, n, chunk):
        sl = slice(r0, min(n, r0 + chunk))
        T16 = 16 * tu[sl].astype(F32); R = ru[sl].astype(F32)
        for g in range(NG):
            c = slice(G * g, G * g + G)
            a = T16[:, c] @ xa[:, c].T + R[:, c] @ xh[:, c].T
            y[sl] += s8u[sl, g:g + 1].astype(np.int64) * np.rint(a).astype(np.int64)
    return y


def pass2(xq, rows):
    """exact INT8 recomputation of the given rows for one column xq (1024,) -> y2 int64 (len(rows),)."""
    h = build(); q = h["q8"][rows].astype(np.int64).reshape(len(rows), NG, G)
    return (q * np.asarray(xq, np.int64).reshape(NG, G)).sum(2).__mul__(h["s8"][rows].astype(np.int64)).sum(1)


def pass2_all(xq, chunk=16384):
    """full INT8 head (all rows) for columns xq (n, 1024): y (NV, n) int64 (reference point, not the hardware)."""
    h = build(); xq = np.atleast_2d(xq).astype(F32); y = np.zeros((NV, xq.shape[0]), np.int64)
    for r0 in range(0, NV, chunk):
        sl = slice(r0, min(NV, r0 + chunk)); Qm = h["q8"][sl].astype(F32)
        for g in range(NG):
            c = slice(G * g, G * g + G)
            y[sl] += h["s8"][sl, g:g + 1].astype(np.int64) * np.rint(Qm[:, c] @ xq[:, c].T).astype(np.int64)
    return y


def greedy(z, rows):
    """VU greedy pick over the K refined logits: max z (fp32), ties -> lower row id."""
    o = np.lexsort((rows, -np.asarray(z, np.float64)))[0]; return int(rows[o])


def two_pass(hn, K=128, y=None, tracker=False):
    """hn: final-normed h (1024,) fp32 (VU output). Returns the full head record of one token."""
    h = build(); xq, sx = V.q8(hn); tr = tiers_hw(xq)[0]
    if y is None: y = screen(xq, tr)[:, 0]
    rows, _ = A.topk_reference(y, None, K)
    st = None
    if tracker:
        rows_t, _, st = A.topk_tracker(y, None, K, fifo_depth=8, cyc_per_tile=None)
        assert (rows_t == rows).all(), "tracker != reference"
    y2 = pass2(xq, rows); z = V.final_scale(y2, sx, h["S"][rows])
    return dict(xq=xq, sx=sx, tiers=tr, y=y, rows=rows, y2=y2, z=z, token=greedy(z, rows), tracker=st)


def merged(rec):
    """screen logits fp32 with the K refined logits written in (for KL against the FP model only)."""
    h = build(); m = V.final_scale(rec["y"], rec["sx"], np.full(NV, h["Su"][0], np.float16)).astype(np.float64)
    m[rec["rows"]] = rec["z"]; return m
