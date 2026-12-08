"""Run 11 step 1: engine time of every matrix of a decode token, from the Run-9 cycle-level model on real Qwen3-0.6B plans
(work/run9/acts.npz, 8 decode positions of 2 prompts; make it with sim/2026-12-07_run9_cycle_model/capture.py), nominal DRAM
(calib.json). Each matrix is simulated from t0 = 0, so its total and per-tile reduce-end times can be placed in the token
timeline of bitsieve_vu.py. Engine variants:
  base = A3.1 as in Run 9; pf = descriptor prefetched during the VU step; pfhf = pf + histogram filled by the VU quantise pass.
usage (repo root): python3 sim/2026-12-08_run11_vu_token/engine.py <point> [<point> ...] -> engine_<point>.json"""
import os, sys, json, time
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/sim/2026-12-07_run9_cycle_model"); import common as M
PEN = json.load(open(f"{ROOT}/sim/2026-12-07_run9_cycle_model/calib.json"))["pen_ns"]
VAR = {"base": {}, "pf": dict(desc_prefetch=True), "pfhf": dict(desc_prefetch=True, hist_fused=True)}
for point in sys.argv[1:]:
    out = {}; t0 = time.time()
    for tok in range(8):
        mats, nb = M.layer_mats(point, tok)
        for vn, kw in VAR.items():
            cfg = M.cfg(eta=0.845, pen_ns=PEN, L_ns=300, **kw); lay = []
            for pg, d_in, nt, lab in mats:
                r = M.C.sim_matrix(pg, d_in, nt, cfg, t0=0.0)
                l, g = lab.split(".")
                if g == "qkv": lay.append({})
                lay[-1][g] = dict(total=r["t_done"], red_end=r["red_end"], fe=r["t_first_issue"])
            out.setdefault(vn, []).append(lay)
        out.setdefault("MB", []).append(nb / 1e6)
        print(point, tok, round(time.time() - t0), flush=True)
    json.dump(out, open(f"{HERE}/engine_{point}.json", "w"))
