"""Run 13 step 3: the two-pass LM head without a row-major copy (follow-up (c): A7-Lite) and its cost on both boards.

Idea (block refine): pass 2 re-reads the top-K rows from the SAME column-major bit planes as pass 1. In the A3 layout (§5)
beat b of a column chunk holds rows 64b..64b+63, so one 16-B beat of P0, P1, R0, R1 per column = 64 complete rows at INT8.
A "block refine" descriptor lists the distinct 64-row blocks that contain top-K rows; the AGU reads beat b of every
column's 4 planes (4 x 1024 reads of 16 B = 64 KB per block, + 8 x 64 B of s8), and the ordinary lanes compute the 64 rows
(dense M1, all columns hi). No extra storage. When most blocks of a tile are hit, read the whole tile (1 MB, 256-B chunks).
Quality: refined values from the uniform-S planes (variant A7T in sampling.py) [meas there].

Inputs : rows of the hardware top-K per position (work/run13/samp_<cfg>.pkl from sampling.py) [meas];
         pass-1 / one-pass head times on both boards from the Run-9 cycle model (`model/cycle/bitsieve_cycle.py`, A7LITE and
         KV260 nominal configs) on real per-token head plans (golden front-end, N3.0 layers h) [sim];
         block-read time [est]: A7-Lite DDR3-800 x16, MIG 4:1 at 100 MHz, one BL8 (16 B) per UI command:
           optimistic 10 ns per 16-B read (bus-bound), nominal 13.75 ns (one 30-ns activate per 2-KB page = 8 reads),
           pessimistic 40 ns (every read a row miss); tile reads at 96.3 % of 1.6 GB/s (Run 3).
         KV260: a 16-B read still moves a 64-B DDR4 burst; nominal 4x bytes at 84.5 % of 19.2 GB/s [est].
usage (repo root): python3 sim/2026-12-09_run13_head_sampling/a7_head.py   -> a7_results.json  (~2 min)"""
import os, sys, json, pickle, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/sim/2026-12-07_run9_cycle_model"); import common as M
A, C = M.A, M.C
r9 = json.load(open(f"{ROOT}/sim/2026-12-07_run9_cycle_model/results.json"))
PEN = json.load(open(f"{ROOT}/sim/2026-12-07_run9_cycle_model/calib.json"))["pen_ns"]
D, NT, V = 1024, 149, 151936
out = dict(notes=__doc__.split("\n")[0])
# ---- pass-1 / one-pass head times [sim] on 8 real positions (N3.0 layers)
h = np.load(f"{ROOT}/work/run13/h_N3.0.npz")["h"][[40, 100, 160, 220, 300, 420, 560, 700]]
CFG = {"A7-Lite": dict(C.A7LITE), "KV260": M.cfg(eta=0.845, pen_ns=PEN, L_ns=300)}
def tiers_for(var, xi):
    if var == "I8n": return np.full(D, 2, np.uint8), A.M1
    if var == "I4": return np.ones(D, np.uint8), A.M3
    Nh, Na = A.budgets(A.M1, 3.0, 0.05, D); return A.front_end(xi.astype(np.int8), Nh, Na, A.M1)["tiers"], A.M1
head = {}
for bn, cfg in CFG.items():
    head[bn] = {}
    for var in ("I8n", "I4", "N3.0"):
        ms = []
        for x in h:
            xi = np.clip(np.round(x / (np.abs(x).max() / 127)), -127, 127).astype(np.int64)
            t, mode = tiers_for(var, xi); pg = C.matrix_units(t, mode, NT)
            T, _ = C.token([(pg, D, NT, var)], cfg); ms.append(T / cfg["f"] * 1e3)
        head[bn][var] = float(np.mean(ms)); print(bn, var, round(head[bn][var], 3), flush=True)
out["head_ms_sim"] = head
# ---- block / tile statistics of the real top-K rows [meas]
T_RD = {"opt": 10e-9, "nom": 13.75e-9, "pess": 40e-9}
BLK_B = 4 * 1024 * 16 + 8 * 64                     # 4 planes x 1024 columns x 16 B + s8 of 64 rows x 8 groups
TILE_B = 1024 * 1024 + 8 * 1024                    # N0 + N1 of one tile + s8
stats = {}
for cfg in ("FP", "N3.0"):
    R = pickle.load(open(f"{ROOT}/work/run13/samp_{cfg}.pkl", "rb"))
    for K in (32, 128):
        rows = R[f"rows{K}"]; nb, nt, lo = [], [], []
        a7 = {k: [] for k in T_RD}; kv = []
        for rr in rows:
            blk = np.unique(rr // 64); til = np.unique(rr // 1024); nb.append(len(blk)); nt.append(len(til))
            lo.append(float((rr < 32768).mean()))
            per_tile = np.bincount(blk // 16, minlength=NT)[til]
            for k, tr in T_RD.items():
                tb = 4 * 1024 * tr + 8 * 30e-9                           # one block: 4096 16-B reads + 8 scale reads
                tt = TILE_B / (0.963 * 1.6e9)
                a7[k].append(sum(min(n * tb, tt) for n in per_tile) * 1e3)
            kv.append(len(blk) * BLK_B * 4 / (0.845 * 19.2e9) * 1e3)        # 16-B reads waste 3/4 of each 64-B burst [est]
        stats[f"{cfg}|K{K}"] = dict(blocks_mean=float(np.mean(nb)), blocks_p99=float(np.percentile(nb, 99)), blocks_max=int(max(nb)),
                                    tiles_mean=float(np.mean(nt)), tiles_max=int(max(nt)), frac_rows_below_32768=float(np.mean(lo)),
                                    MB_mean=float(np.mean(nb)) * BLK_B / 1e6,
                                    a7_p2_ms={k: dict(mean=float(np.mean(v)), p99=float(np.percentile(v, 99))) for k, v in a7.items()},
                                    kv_blockrefine_ms=float(np.mean(kv)),
                                    kv_rowcopy_ms_run10=(300e-9 + K * 1034 / (0.845 * 19.2e9) + K * 1024 / 128 / 250e6) * 1e3)
        print(cfg, K, json.dumps(stats[f"{cfg}|K{K}"]), flush=True)
out["blocks"] = stats
# ---- per-token totals [sim + est]: layers from Run 9 (A7-Lite E5, KV260 E1 nominal), Qwen3-0.6B for comparison only
a7L = r9["E5"]["N3.0"]["ms"]; kvL = r9["E1"]["nominal"]["N3.0"]["ms_mean"]
s = stats["N3.0|K128"]
out["tok_s"] = {
    "A7-Lite|N3.0 layers + INT8 head (A3.1)": 1e3 / (a7L + head["A7-Lite"]["I8n"]),
    "A7-Lite|N3.0 layers + INT4 head": 1e3 / (a7L + head["A7-Lite"]["I4"]),
    "A7-Lite|N3.0 layers + N3.0 screen + block refine K128 (nom)": 1e3 / (a7L + head["A7-Lite"]["N3.0"] + s["a7_p2_ms"]["nom"]["mean"]),
    "A7-Lite|... (pess)": 1e3 / (a7L + head["A7-Lite"]["N3.0"] + s["a7_p2_ms"]["pess"]["mean"]),
    "A7-Lite|... K32 (nom)": 1e3 / (a7L + head["A7-Lite"]["N3.0"] + stats["N3.0|K32"]["a7_p2_ms"]["nom"]["mean"]),
    "KV260|N3.0 layers + two-pass head, row copy (Run 10)": 1e3 / (kvL + head["KV260"]["N3.0"] + s["kv_rowcopy_ms_run10"]),
    "KV260|N3.0 layers + two-pass head, block refine": 1e3 / (kvL + head["KV260"]["N3.0"] + s["kv_blockrefine_ms"]),
}
out["layers_ms_run9"] = {"A7-Lite N3.0": a7L, "KV260 N3.0 nominal": kvL}
out["footprint_MB"] = {"row_major_copy": V * 1034 / 1e6, "block_refine_extra": 0.0}
json.dump(out, open(f"{HERE}/a7_results.json", "w"), indent=1); print(json.dumps(out["tok_s"], indent=1))
