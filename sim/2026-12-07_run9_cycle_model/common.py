"""Run 9 shared set-up: real per-token plans for Qwen3-0.6B from the A3.1 golden model (front-end + planner) and
the cycle-level engine model (model/cycle/bitsieve_cycle.py)."""
import sys, os, json, ast, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); sys.path.insert(0, f"{ROOT}/model/cycle")
import bitsieve_a3 as A, bitsieve_cycle as C
SHAPE = {"qkv": (4096, 1024), "o": (1024, 2048), "gu": (6144, 1024), "down": (1024, 3072)}
GROUPS = ("qkv", "o", "gu", "down")
MENU = {"S2.0": (A.M0, 2.0, 0.0), "S2.5": (A.M0, 2.5, 0.0), "S3.0": (A.M0, 3.0, 0.0), "S3.5": (A.M0, 3.5, 0.0),
        "N3.0": (A.M1, 3.0, 0.05), "N3.5": (A.M1, 3.5, 0.10), "N4.0": (A.M1, 4.0, 0.15), "N5.0": (A.M1, 5.0, 0.30),
        "I4": (A.M3, 4.0, 0.0), "D4": (A.M3, 4.0, 0.0)}
def run7_plan():
    r = json.load(open(f"{ROOT}/sim/2026-12-06_run7_qwen3_perlayer/results_run7.json"))
    p = r["F2|floor|B3.5"]["plan"]; return ast.literal_eval(p) if isinstance(p, str) else p
POINTS = ["D4", "N3.0", "N3.5", "S2.5", "P3.5"]       # P3.5 = Run-7 per-layer 3.5 b/w plan (low-bit floor)
_acts = None
def acts():
    global _acts
    if _acts is None: _acts = np.load(f"{ROOT}/work/run9/acts.npz")
    return _acts
def opt_for(point, l, g, plan=None):
    if point == "P3.5": return (plan or run7_plan())[g][l]
    return point
def layer_mats(point, tok, half=(), plan=None):
    """Per-token list of (per_group, d_in, n_tiles, label) for the 112 layer matrices, plus bytes fetched."""
    a = acts(); mats = []; nbytes = 0
    for l in range(28):
        for g in GROUPS:
            d_out, d_in = SHAPE[g]; nt = d_out // 1024
            mode, B, rh = MENU[opt_for(point, l, g, plan)]
            x = a[f"{l}.{g}"][tok].astype(np.float64)
            xi = np.clip(np.round(x / (np.abs(x).max() / 127)), -127, 127).astype(np.int64)
            Nh, Na = A.budgets(mode, B, rh, d_in); fe = A.front_end(xi, Nh, Na, mode)
            pg = C.matrix_units(fe["tiers"], mode, nt, half=(g in half))
            nbytes += nt * 256 * sum(len(rd) for _, parts in pg for rd in parts)
            mats.append((pg, d_in, nt, f"{l}.{g}"))
    return mats, nbytes
def lm_head(kind):
    """Tied LM head, 151 936 rows -> 149 tiles (last tile padded), d_in 1024. kind: 'int8' (M1, all hi) or 'int4' (M3)."""
    d_in = 1024
    if kind == "int8": tiers, mode = np.full(d_in, 2, np.uint8), A.M1
    else: tiers, mode = np.ones(d_in, np.uint8), A.M3
    pg = C.matrix_units(tiers, mode, 149)
    return (pg, d_in, 149, f"lm_{kind}"), 149 * 256 * sum(len(rd) for _, parts in pg for rd in parts)
def cfg(**kw):
    c = dict(C.KV260); c.update(kw); return c
