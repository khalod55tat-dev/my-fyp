"""Run 8 step 5: slice load balance of the group dispatcher (A3 §6.3) on real Qwen3-0.6B activations (2 tokens).
Unit = one scale group's beats (SC + N0 + N1 runs), from the golden front-end + planner (no replay needed).
Policies (4 slices, busy = max(beats, 256) per unit):
  P0 per-tile barrier   : A3.1 as written; all slices wait at every tile end, then reduce.
  P1 matrix barrier     : slices take the next unit of the NEXT tile when free (needs a second partial-y buffer per slice);
                          wait only at matrix end (unavoidable: the next matrix needs this output).
  P2 P1 + LPT from tile 1: tile 0 in group order (plan still streaming), later tiles largest-unit-first (plan known).
Efficiency = (total busy / 4) / makespan, summed over all 112 matrices of one token.
usage (repo root): python3 sim/2026-12-06_run8_golden_vectors/balance.py -> balance.json"""
import sys, os, json, heapq, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
acts = np.load(f"{ROOT}/work/run8/acts.npz")
SHAPE = {"qkv": (4096, 1024), "o": (1024, 2048), "gu": (6144, 1024), "down": (1024, 3072)}
POINTS = {"N3.0": (A.M1, 3.0, 0.05), "N3.5": (A.M1, 3.5, 0.10), "S2.5": (A.M0, 2.5, 0.0)}
S = 4
def sched(costs_by_tile, barrier_tile, lpt):
    free = [0] * S; t_end = 0
    if barrier_tile:
        for c in costs_by_tile:
            free = [t_end] * S
            for u in c:
                s = int(np.argmin(free)); free[s] += u
            t_end = max(free)
        return t_end
    seq = []
    for k, c in enumerate(costs_by_tile): seq += (sorted(c, reverse=True) if (lpt and k > 0) else list(c))
    for u in seq:
        s = int(np.argmin(free)); free[s] += u
    return max(free)
out = {}
for p, (mode, B, rh) in POINTS.items():
    res = {k: [0, 0, 0, 0] for k in ("all", "qkv", "o", "gu", "down")}
    for tok in (0, 1):
        for l in range(28):
            for g in ("qkv", "o", "gu", "down"):
                d_out, d_in = SHAPE[g]; x = acts[f"{l}.{g}"][tok].astype(np.float64)
                xi = np.clip(np.round(x / (np.abs(x).max() / 127)), -127, 127).astype(np.int64)
                Nh, Na = A.budgets(mode, B, rh, d_in); fe = A.front_end(xi, Nh, Na, mode)
                us = A.units(A.plan(fe["tiers"], mode)); c = [max(A.unit_beats(u), 256) for u in us]
                tiles = [c] * (d_out // 1024); ideal = sum(c) * len(tiles) / S
                m = [sched(tiles, True, False), sched(tiles, False, False), sched(tiles, False, True)]
                for key in ("all", g):
                    res[key][0] += ideal
                    for i in range(3): res[key][i + 1] += m[i]
    out[p] = {k: dict(P0_tile_barrier=v[0] / v[1], P1_matrix_barrier=v[0] / v[2], P2_lpt=v[0] / v[3]) for k, v in res.items()}
json.dump(out, open(f"{HERE}/balance.json", "w"), indent=1)
for p, v in out.items():
    print(p, {k: {a: round(b, 4) for a, b in d.items()} for k, d in v.items()})
