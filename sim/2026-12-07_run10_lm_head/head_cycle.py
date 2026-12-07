"""Run 10 step 3: LM-head time on the KV260 with the Run-9 cycle-level model (model/cycle/bitsieve_cycle.py, nominal DRAM
from sim/2026-12-07_run9_cycle_model/calib.json) and real per-token head plans (A3.1 golden front-end on the real INT8 head
input of 8 decode positions, N3.0 layers, wiki windows 0-7) -> ms per head variant and tok/s with Run 9's layer times.
Pass 2 of the two-pass head (top-K rows from a row-major INT8 copy, dot products on the 128-MAC VU) is an ESTIMATE:
  t_p2 = L_HP + K * 1034 B / (eta * 19.2 GB/s) + K * 1024 / 128 cycles  (no overlap with pass 1 assumed).
usage (repo root): python3 sim/2026-12-07_run10_lm_head/head_cycle.py  -> cycle_results.json  (~2-3 min)"""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/sim/2026-12-07_run9_cycle_model"); import common as M
A, C = M.A, M.C
r9 = json.load(open(f"{ROOT}/sim/2026-12-07_run9_cycle_model/results.json"))
PEN = json.load(open(f"{ROOT}/sim/2026-12-07_run9_cycle_model/calib.json"))["pen_ns"]
DRAM = {"nominal": dict(eta=0.845, pen_ns=PEN, L_ns=300), "pessimistic": dict(eta=0.845, pen_ns=28.0, L_ns=600)}
sys.path.insert(0, HERE); import headlib as H
# static hot-column lists, same rule as head.py (most frequent in the per-token top-k on calibration windows 8-23, FP layers)
_hf = np.load(f"{ROOT}/work/run10/h_FP.npz"); _w = list(_hf["wiki_win"])
_v = np.abs(H.actq(_hf["wiki_h"][[_w.index(w) for w in range(8, 24)]][:, 16:].reshape(-1, 1024))[0])
HOT = {k: np.argsort(-H.scan(_v, (k,))[0].mean(0))[:k] for k in (16, 64, 128)}
h = np.load(f"{ROOT}/work/run10/h_N3.0.npz")["wiki_h"][:2, [40, 100, 60, 120]].reshape(-1, 1024)   # 8 positions, windows 0-1
D = 1024; NT = 149
def tiers_for(var, xi):
    if var == "I4": return np.ones(D, np.uint8), A.M3
    if var == "I8n": return np.full(D, 2, np.uint8), A.M1
    if var.startswith("Hot"):
        t = np.ones(D, np.uint8); t[HOT[int(var[3:])]] = 2; return t, A.M1
    if var.startswith("Dyn"):
        fe = A.front_end(xi, int(round(float(var[3:]) / 100 * D)), D, A.M1); return fe["tiers"], A.M1
    mode, B, rh = M.MENU[var]; Nh, Na = A.budgets(mode, B, rh, D); return A.front_end(xi, Nh, Na, mode)["tiers"], mode
VARS = ["I8n", "I4", "Hot16", "Hot64", "Hot128", "Dyn6.25", "Dyn12.5", "Dyn25", "N3.0", "N3.5", "N4.0", "N5.0",
        "S2.0", "S2.5", "S3.0", "S3.5"]
out = {"positions": "wiki windows 0-1, positions 40/100/60/120, N3.0 layers", "dram": DRAM, "head": {}, "p2_est_ms": {}}
for dn, dk in DRAM.items():
    cfg = M.cfg(**dk); out["head"][dn] = {}
    for var in VARS:
        ms, mb = [], []
        for x in h:
            xi = np.clip(np.round(x / (np.abs(x).max() / 127)), -127, 127).astype(np.int64)
            t, mode = tiers_for(var, xi); pg = C.matrix_units(t, mode, NT)
            nb = NT * 256 * sum(len(rd) for _, parts in pg for rd in parts)
            T, _ = C.token([(pg, D, NT, var)], cfg); ms.append(T / cfg["f"] * 1e3); mb.append(nb / 1e6)
        out["head"][dn][var] = dict(ms=float(np.mean(ms)), MB=float(np.mean(mb)), ideal_ms=float(np.mean(mb)) / 16e3)
        print(dn, var, round(np.mean(ms), 3), round(np.mean(mb), 1), flush=True)
    out["p2_est_ms"][dn] = {K: (dk["L_ns"] * 1e-9 + K * 1034 / (0.845 * 19.2e9) + K * 1024 / 128 / 250e6) * 1e3 for K in (8, 32, 128, 512)}
LAY = {p: r9["E1"]["nominal"][p]["ms_mean"] for p in ("D4", "N3.0", "N3.5", "S2.5")}
out["layers_ms_run9_nominal"] = LAY
tok = {}
for p, lm in LAY.items():
    for var in VARS:
        tok[f"{p}|{var}"] = 1e3 / (lm + out["head"]["nominal"][var]["ms"])
        for K in (8, 32, 128, 512):
            tok[f"{p}|2P:{var}+{K}"] = 1e3 / (lm + out["head"]["nominal"][var]["ms"] + out["p2_est_ms"]["nominal"][K])
out["tok_s_nominal"] = tok
json.dump(out, open(f"{HERE}/cycle_results.json", "w"), indent=1); print("done")
