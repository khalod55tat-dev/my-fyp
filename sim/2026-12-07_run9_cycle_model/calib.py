"""Run 9 step 2: calibrate the DRAM run-start penalty (row-miss proxy) of the cycle model against Run 3 (Ramulator 2.1,
DDR4-2400 x64, bank-group map, C = 256 B): sparse-plan DRAM efficiency relative to dense = 1.29/1.333 = 0.9675 for
nested B = 3 (sep). We pick pen_ns so that the DRAM-only service time of the real N3.0 plans (8 tokens) is 1/0.9675 of the
byte-proportional time, relative to dense. Check value: Run 3 {4,skip} B = 2 -> 0.95 (we report S2.5 and S2.0).
usage (repo root): python3 sim/2026-12-07_run9_cycle_model/calib.py -> calib.json"""
import json, numpy as np, common as M
def counts(point, tok):
    mats, nb = M.layer_mats(point, tok); reads = starts = 0
    for pg, d, nt, _ in mats:
        for _, parts in pg:
            for rd in parts: reads += nt * len(rd); starts += nt * sum(rd)
    return reads, starts
R = 19.2e9 * 0.845 / 16 / 250e6; svc = 16 / R; cyc = 4.0
c = {p: np.mean([counts(p, t) for t in range(8)], 0) for p in ("D4", "N3.0", "S2.5", "S2.0", "N3.5")}
def eff(p, pen): r, s = c[p]; return (r * svc) / (r * svc + s * pen)
# solve eff(N3.0)/eff(D4) = 0.9675 for pen (cycles)
lo, hi = 0.0, 50.0
for _ in range(60):
    mid = (lo + hi) / 2
    if eff("N3.0", mid) / eff("D4", mid) > 0.9675: lo = mid
    else: hi = mid
pen_c = lo
out = dict(target_rel_eff_N3_0=0.9675, pen_cycles=pen_c, pen_ns=pen_c * cyc,
           runstarts_per_read={p: c[p][1] / c[p][0] for p in c},
           rel_eff_at_pen={p: eff(p, pen_c) / eff("D4", pen_c) for p in c},
           rel_eff_pessimistic_28ns={p: eff(p, 28 / cyc) / eff("D4", 28 / cyc) for p in c},
           run3_check="Run 3: {4,skip} B=2 rel. eff. 0.95 (Ramulator); compare S2.0 here")
json.dump(out, open(f"{M.HERE}/calib.json", "w"), indent=1); print(json.dumps(out, indent=1))
