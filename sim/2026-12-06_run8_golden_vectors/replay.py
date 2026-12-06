"""Run 8 step 2: full-model golden replay on real Qwen3-0.6B weights and real activations (2 decode tokens).
For every one of the 112 stacked matrices and every mode point, the A3.1 golden model (model/golden/bitsieve_a3.py)
packs the DRAM image, runs the front-end, plans, dispatches to 4 slices, generates AXI bursts and replays every beat
through the lanes, the scale drain and the tile-end reduce. Checks (all must hold):
  (1) y_int == plain numpy int64 GEMV on the same quantised weights (A3 §10),
  (2) the tier map == budget_masks_hw() of the accuracy model (copied verbatim below) bit for bit,
  (3) BEATS_PLANNED == 16 * planned chunks (+ 64 per non-empty group for scales).
Also records widths (acc0/acc1/a/term/partial y/y), plan entries, AXI transactions, slice load balance, and the
effect of the hardware scale format (8-bit s8 x FP16 super-scale) vs the float scales used in Runs 6-7.
usage (repo root): python3 sim/2026-12-06_run8_golden_vectors/replay.py   (≈ 10 min on 2 CPUs) -> replay_results.json"""
import sys, os, json, time, numpy as np
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); sys.path.insert(0, HERE)
import bitsieve_a3 as A, wload
POINTS = {"N3.0": (A.M1, 3.0, 0.05), "N3.5": (A.M1, 3.5, 0.10), "S2.5": (A.M0, 2.5, 0.0), "D4": (A.M3, 4.0, 0.0)}
GROUPS = ("qkv", "o", "gu", "down")

def budget_masks_hw(v, N4, N24):   # verbatim from model/bitsieve_accuracy.py (the accuracy model used in Days 1-Run 7)
    R, d = v.shape; bn = bins(v)
    cnt = np.zeros((R, 15), np.int64); np.add.at(cnt, (np.repeat(np.arange(R), d), bn.ravel()), 1)
    cd = np.cumsum(cnt[:, ::-1], 1)
    out = []
    for N in (N4, N24):
        kf = (cd <= N).sum(1); b = 15 - kf
        cum = np.where(kf > 0, cd[np.arange(R), np.maximum(kf - 1, 0)], 0); r = N - cum
        eq = bn == (b - 1)[:, None]; rank = np.cumsum(eq, 1)
        out.append((bn >= b[:, None]) | (eq & (rank <= r[:, None])))
    c2, c1 = out[0], out[1] | out[0]
    return c2, c1 & ~c2
def bins(v):
    e = np.floor(np.log2(np.maximum(v, 1))).astype(np.int64)
    m = np.where(e == 0, 1, (v.astype(np.int64) >> np.maximum(e - 1, 0)) & 1)
    return np.where(v == 0, 0, 2 * e + m)

def job(name):
    acts = np.load(f"{ROOT}/work/run8/acts.npz")
    l, g = name.split("."); w = wload.matrix(int(l), g); d_out, d_in = w.shape
    s8, S, shw = A.hw_scales(w); t, r = A.quantise(w, shw)
    # scale-format check vs float scales (Runs 6-7): weight-error energy of the INT4 and nested grids
    sf = np.abs(w.reshape(d_out, d_in // 128, 128)).max(2) / 7.0; sf[sf == 0] = 1e-8
    tf, rf = A.quantise(w, sf)
    def err(sc, tt, rr, nested):
        q = tt.astype(np.float64) + (rr / 16.0 if nested else 0)
        return float((((q.reshape(d_out, -1, 128) * sc[:, :, None]).reshape(d_out, d_in) - w) ** 2).sum() / (w ** 2).sum())
    sc_chk = dict(int4_hw=err(shw, t, r, False), int4_float=err(sf, tf, rf, False),
                  n8_hw=err(shw, t, r, True), n8_float=err(sf, tf, rf, True),
                  r_clip_hw=float((np.abs(16 * (w.reshape(d_out, -1, 128) / shw[:, :, None] - t.reshape(d_out, -1, 128))) > 8.5).mean()))
    out = dict(name=name, shape=[d_out, d_in], scale_check=sc_chk, runs=[])
    imgs = {}
    for pname, (mode, B, rh) in POINTS.items():
        if mode not in imgs: imgs[mode] = A.pack_image(t, r, s8, mode)
        img, lay = imgs[mode]
        Nh, Na = A.budgets(mode, B, rh, d_in)
        for k in range(acts[name].shape[0]):
            x = acts[name][k].astype(np.float64); sx = np.abs(x).max() / 127
            xi = np.clip(np.round(x / sx), -127, 127).astype(np.int64)
            fe = A.front_end(xi, Nh, Na, mode)
            ok_tier = True
            if mode != A.M3:
                c2, c1 = budget_masks_hw(np.abs(xi)[None], Nh if mode == A.M1 else Na, Na)
                ref = np.where(c2[0], 2, np.where(c1[0], 1, 0)) if mode == A.M1 else np.where(c2[0] | c1[0], 1, 0)
                ok_tier = bool((ref == fe["tiers"]).all())
            t0 = time.time(); y, info = A.run_matrix(img, lay, mode, fe["tiers"], xi, S=4); dt = time.time() - t0
            yr = A.reference_int(t, r, s8, xi, fe["tiers"])
            st = info["stats"]; n0 = int((fe["tiers"] > 0).sum()); n1 = int((fe["tiers"] == 2).sum())
            ng_used = len(info["units"])
            exp_beats = lay["n_tiles"] * (32 * n0 + (32 * n1 if mode == A.M1 else 0) + 64 * ng_used)
            # float path: VU scaling vs dequantised GEMV on the same hardware grid, and vs FP x @ W
            yf = A.to_float(y, S, sx)
            hi = (fe["tiers"] == 2); lo = (fe["tiers"] == 1)
            Wd4 = (t.reshape(d_out, -1, 128) * shw[:, :, None]).reshape(d_out, d_in)
            Wd8 = ((t + r / 16.0).reshape(d_out, -1, 128) * shw[:, :, None]).reshape(d_out, d_in)
            xh = xi * sx
            ydq = Wd8 @ (xh * hi) + Wd4 @ (xh * lo)
            yfp = w @ x
            busy = info["busy"]; imb = float((busy.max(1) / busy.mean(1)).mean())
            out["runs"].append(dict(point=pname, tok=k, N_hi=Nh, N_any=Na, bit_exact=bool((y == yr).all()), tier_ok=ok_tier,
                                    beats_ok=bool(st["beats"] == exp_beats), beats=st["beats"], axi_txn=st["axi_txn"],
                                    entries=st["entries"], units=st["units"], max_acc0=st["max_acc0"], max_acc1=st["max_acc1"],
                                    max_a=st["max_a"], max_term=st["max_term"], max_ypart=st["max_ypart"], max_y=st["max_y"],
                                    float_vs_deq=float(np.abs(yf - ydq).max() / (np.abs(ydq).max() + 1e-30)),
                                    rel_err_vs_fp=float(np.linalg.norm(yf - yfp) / np.linalg.norm(yfp)),
                                    slice_imbalance=imb, slice_busy=busy.sum(0).tolist(), sec=round(dt, 2)))
    return out

if __name__ == "__main__":
    names = [f"{l}.{g}" for l in range(28) for g in GROUPS]
    t0 = time.time(); res = []
    with Pool(2) as p:
        for i, o in enumerate(p.imap(job, names)):
            res.append(o); bad = [r for r in o["runs"] if not (r["bit_exact"] and r["tier_ok"] and r["beats_ok"])]
            print(f"{i+1}/112 {o['name']} {'OK' if not bad else 'FAIL ' + str(bad[:1])} {time.time()-t0:.0f}s", flush=True)
    json.dump(res, open(f"{HERE}/replay_results.json", "w"))
    print("done", time.time() - t0)
