"""Run 13 step 2b: the Gumbel-max tracker option in hardware integers.
For 64 real positions (FP layers, every 12th of the 768) and 16 draws each at T = 1.0 and 0.7:
  - noise in the y_int domain: n_i = round(g_i * T / c), c = s_x * S / 16 (logit per y LSB), g = -ln(-ln u), u = 16-bit PRNG;
    key_i = y_int_i + n_i (saturated to 36 b) -> golden top-K tracker (`topk_tracker`, ties -> lower row, FIFO 8,
    8-cycle inserts, tiles 6 443 cycles apart as Run 12) -> VU: argmax over the K rows of (z8_i / T + g_i)
  - checks: tracker rows == reference sort; sampled token == the full-INT8-head Gumbel sample argmax_i(z8_i/T + g_i);
    tracker load (candidates, inserts, FIFO, stalls) vs the Run-12 un-perturbed screen.
usage (repo root): python3 sim/2026-12-09_run13_head_sampling/gumbel_check.py -> gumbel_check.json (~15 min)"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
sys.path.insert(0, f"{ROOT}/sim/2026-12-07_run10_lm_head"); import headlib as HL
t0 = time.time(); V, D, NG = 151936, 1024, 8
W = HL.load_embed()
def qch(Wm, shw, f):
    out = np.empty(Wm.shape, np.float32)
    for a in range(0, len(Wm), 8192):
        tt, rr = A.quantise(Wm[a:a + 8192], shw[a:a + 8192]); out[a:a + 8192] = f(tt.astype(np.float32), rr.astype(np.float32))
    return out
s8, S, s_hw = A.hw_scales(W); Q8 = qch(W, s_hw, lambda tt, rr: 16 * tt + rr); del s_hw
sg = np.abs(W.reshape(V, NG, 128)).max(2) / 7.0
Su = np.float16(sg.max() / 255.0); s8u = np.clip(np.ceil(sg / np.float64(Su) - 1e-9), 1, 255).astype(np.uint8); del sg
shu = np.float64(Su) * s8u; T16u = qch(W, shu, lambda tt, rr: 16 * tt); R32u = qch(W, shu, lambda tt, rr: rr); del shu, W
H = np.load(f"{ROOT}/work/run13/h_FP.npz")["h"][::12][:64]
Nh, Na = A.budgets(A.M1, 3.0, 0.05, D); rng = np.random.default_rng(1313)
res = dict(draws=0, rows_equal_ref=0, same_as_I8={}, load={}, noise_max_abs_int=0)
def gs(Mx, xin, sc, cols_use=None):
    y = np.zeros(V, np.int64)
    for g in range(NG):
        c = slice(128 * g, 128 * g + 128); y += sc[:, g].astype(np.int64) * np.rint(Mx[:, c] @ xin[c].astype(np.float32)).astype(np.int64)
    return y
L = {}
for p, h in enumerate(H):
    sx = np.abs(h).max() / 127.0; xi = np.clip(np.rint(h / sx), -127, 127).astype(np.int64)
    fe = A.front_end(xi.astype(np.int8), Nh, Na, A.M1); use = (fe["tiers"] > 0) * xi; hi = (fe["tiers"] == 2) * xi
    y = np.zeros(V, np.int64)
    for g in range(NG):
        c = slice(128 * g, 128 * g + 128)
        y += s8u[:, g].astype(np.int64) * np.rint(T16u[:, c] @ use[c].astype(np.float32) + R32u[:, c] @ hi[c].astype(np.float32)).astype(np.int64)
    z8 = sx * S.astype(np.float64) * gs(Q8, xi, s8) / 16.0; c = sx * float(Su) / 16.0
    if p % 8 == 0:
        _, _, st = A.topk_tracker(y, None, 128, c_ins=8, fifo_depth=8, cyc_per_tile=6443); L.setdefault("plain K128", []).append(st)
    for T in (1.0, 0.7):
        for dr in range(16):
            u = (rng.integers(0, 65536, V) + 0.5) / 65536.0; g = -np.log(-np.log(u))
            n = np.rint(g * T / c).astype(np.int64); res["noise_max_abs_int"] = max(res["noise_max_abs_int"], int(np.abs(n).max()))
            key = np.clip(y + n, -(1 << 35), (1 << 35) - 1)
            ref = int(np.argmax(z8 / T + g))
            for K in (32, 128):
                if dr == 0 and p % 8 == 0:
                    rows, _, st = A.topk_tracker(key, None, K, c_ins=8, fifo_depth=8, cyc_per_tile=6443)
                    rr, _ = A.topk_reference(key, None, K); res["rows_equal_ref"] += int((rows == rr).all())
                    L.setdefault(f"gumbel T{T} K{K}", []).append(st)
                else:
                    rows = np.argpartition(-key, K)[:K]
                tok = int(rows[np.argmax(z8[rows] / T + g[rows])])
                res["same_as_I8"].setdefault(f"T{T} K{K}", []).append(int(tok == ref))
            res["draws"] += 1
    print(p, round(time.time() - t0), flush=True)
res["same_as_I8"] = {k: dict(frac=float(np.mean(v)), n=len(v)) for k, v in res["same_as_I8"].items()}
res["load"] = {k: {m: dict(mean=float(np.mean([s[m] for s in v])), max=int(max(s[m] for s in v))) for m in ("candidates", "inserts", "max_fifo", "stall_cycles", "exposed")}
               for k, v in L.items()}
res["tracker_runs_checked"] = sum(len(v) for k, v in L.items() if k.startswith("gumbel"))
json.dump(res, open(f"{HERE}/gumbel_check.json", "w"), indent=1); print(json.dumps(res, indent=1))
