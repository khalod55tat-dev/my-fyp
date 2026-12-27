"""Run 42 E4: when do 16 outstanding reads per port stop hiding the latency? Calibrated engine model (nm_cycle42, DDR mode,
ORD 1) on the real Qwen3-0.6B layer-13 o matrix (N3.0 tier map of the Run-41 vectors, one 1 024-row tile of d_in 2 048)
at h = 1 024 / 512 / 256 / 128 x O = 8 / 16 / 32 / 64 x HP read latency L = 200 ... 1 000 ns, plus the mean read length
per h. [sim]   usage (repo root): python3 sim/2026-12-27_run42_tile_followups/lat_sweep.py -> lat_sweep.json"""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, HERE); import nm_cycle42 as N42
sys.path.insert(0, f"{ROOT}/sim/2026-12-07_run9_cycle_model"); import common as M
A = N42.A; NC = N42.NC
d = f"{ROOT}/work/run41/real/en.13.o.t1.N3.0.hs0"
tiers = np.array([int(l, 16) for l in open(f"{d}/tiers.hex") if not l.startswith("//")])[:2048]
LS = [200, 300, 400, 500, 600, 800, 1000]; OS = [8, 16, 32, 64]; HS = [1024, 512, 256, 128]
out = dict(L=LS, O=OS, h=HS, cyc={}, mean_read_beats={})
for h in HS:
    pg = NC.matrix_units_h(tiers, A.M1, h)
    rd = [b for _, r in pg for _, b in r]; out["mean_read_beats"][h] = sum(rd) / len(rd) / 16
    for O in OS:
        for L in LS:
            cfg = M.cfg(O=O, L_ns=L, ord=1)
            out["cyc"][f"{h}|{O}|{L}"] = N42.sim_matrix_h(pg, 2048, 1024 // h, h, cfg)["t_done"]
json.dump(out, open(f"{HERE}/lat_sweep.json", "w"), indent=1)
for h in HS:
    print(h, round(out["mean_read_beats"][h], 1), [[round(out["cyc"][f"{h}|{O}|{L}"]) for L in LS] for O in (16, 32)])
