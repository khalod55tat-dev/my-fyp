"""Run 42 E2: does the tile-height engine model reproduce the RTL? Fit the model's one free parameter (pipe = RTL cycles
per read outside the BFM) to the Run-41 RTL runs of the 7 real Qwen3-0.6B cases (tb_core41, nominal BFM: ARREADY 90 %,
RVALID 95 %, latency 40-160, 16 outstanding) and check the fit on the Run-41 runs with 32 / 64 outstanding reads.
Inputs: work/run41/real/<case>/tiers.hex (gen_vectors.py real of Run 41), RTL cycles from sim/2026-12-26_run41_tile_height.
Model: nm_cycle42.sim_matrix_h in bfm mode with ORD 1 (the bs_core dispatch order; ORD 0 shown too), mean of 8 BFM seeds. [sim]
usage (repo root): python3 sim/2026-12-27_run42_tile_followups/calib_bfm.py -> calib_bfm.json"""
import os, sys, json, csv, re, statistics as st
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, HERE); import nm_cycle42 as N42
sys.path.insert(0, f"{ROOT}/sim/2026-12-07_run9_cycle_model"); import common as M
A = N42.A; NC = N42.NC
T41 = f"{ROOT}/sim/2026-12-26_run41_tile_height"
V = json.load(open(f"{T41}/vectors_summary.json"))["real"]
rtl = {}
for r in csv.reader(open(f"{T41}/cycles.csv")):
    if "real" in r[1] and r[2] == "0" and r[3] == "0": rtl[os.path.basename(r[1])] = int(r[9])
rtl_out = {}
for l in open(f"{T41}/out_results.txt"):
    m = re.search(r"OUT (\d+) .*real/(\S+) PF.*jobs 1: (\d+) cycles", l)
    if m: rtl_out[(m.group(2), int(m.group(1)))] = int(m.group(3))
SEEDS = range(8)


def model(case, O, pipe, rv=0.95, ar=0.9, ordp=1):
    v = V[case]; d = f"{ROOT}/work/run41/real/{case}"
    tiers = np.array([int(l, 16) for l in open(f"{d}/tiers.hex") if not l.startswith("//")])[:v["d_in"]]
    mode = v["mode"]; h = v["h"]; pg = NC.matrix_units_h(tiers, mode, h)
    out = []
    for s in SEEDS:
        cfg = M.cfg(O=O, ord=ordp, bfm=dict(lmin=40, lmax=160, rv=rv, ar=ar, pipe=pipe, seed=s))
        out.append(N42.sim_matrix_h(pg, v["d_in"], v["n_tiles"], h, cfg)["t_done"])
    return st.mean(out)


if __name__ == "__main__":
    cases = sorted(rtl)
    fit = {}
    for pipe in range(0, 13, 2):
        e = [model(c, 16, pipe) / rtl[c] - 1 for c in cases]; fit[pipe] = dict(mae=st.mean(abs(x) for x in e), err=e)
        print("pipe", pipe, "MAE", round(fit[pipe]["mae"] * 100, 2), "%", flush=True)
    best = min(fit, key=lambda p: fit[p]["mae"])
    rows = []
    for c in cases:
        rows.append(dict(case=c, h=V[c]["h"], O=16, rtl=rtl[c], model=model(c, 16, best), model_ord0=model(c, 16, best, ordp=0)))
    for (c, O), cyc in sorted(rtl_out.items()):
        if O == 16: continue
        rows.append(dict(case=c, h=V[c]["h"], O=O, rtl=cyc, model=model(c, O, best)))
    for r in rows: r["err"] = r["model"] / r["rtl"] - 1; print(r, flush=True)
    # the Run-39 DDR configuration on the same cases (300 ns, shared DDR, O 16), for comparison
    for r in rows:
        v = V[r["case"]]; d = f"{ROOT}/work/run41/real/{r['case']}"
        tiers = np.array([int(l, 16) for l in open(f"{d}/tiers.hex") if not l.startswith("//")])[:v["d_in"]]
        pg = NC.matrix_units_h(tiers, v["mode"], v["h"])
        r["run39_model"] = N42.sim_matrix_h(pg, v["d_in"], v["n_tiles"], v["h"], M.cfg(O=r["O"]))["t_done"]
    json.dump(dict(fit={str(k): v for k, v in fit.items()}, best_pipe=best, rows=rows, seeds=len(SEEDS)),
              open(f"{HERE}/calib_bfm.json", "w"), indent=1)
    print("best pipe", best)
