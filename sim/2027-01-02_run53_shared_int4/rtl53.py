"""Real Qwen3-0.6B matrices with the tuned codes of tune53.py on the RTL (rtl/sf/bsf_engine, K = 4): dense 4 bits next to the steered ladder on the same four words.
Every run is checked bit for bit by tb_sf (plan words, read beats, every y). Cycles are compared with the engine model of speed53.py (same bench memory as model_vs_rtl.py).
x load taken off before the comparison with the model: d_in / 4 cycles for the steered runs, 32 for the fixed ones, which start after the first group. The steered runs use the new ladder steps (0, 2, 6, 10).   First: bash ../2026-12-29_arch1_rtl/sv/build.sh k4 -GK=4   usage: python3 rtl53.py -> rtl53.json, rtl53.txt"""
import os, sys, json, re, subprocess, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, f"{HERE}/../2026-12-29_arch1_rtl"); import gen_vectors as GV; import speed53 as SP
S = GV.S; ROOT = GV.ROOT; V = f"{ROOT}/work/run53/vec"; A = np.load(f"{ROOT}/work/arch1/acts.npz"); TB = f"{HERE}/../2026-12-29_arch1_rtl/sv/obj_k4/tb"; out = []; HARD = "+PAR=40 +PRV=55 +LMIN=5 +LMAX=300 +PY=50".split()
def s8_of(st): t = st[:, 0]; return np.round(t / (t.max(0) / 255)).astype(np.uint8).T                    # (rows, groups)

for l, g, rows in ((13, "qkv", 4096), (2, "qkv", 4096), (13, "gu", 6144), (5, "down", 1024), (24, "down", 1024), (20, "o", 1024)):
    z = np.load(f"{ROOT}/work/run53/{l}.{g}.npz"); d = z["d3"].shape[0]; x = np.round(A[f"{l}.{g}"][8:12].astype(np.float64) * 255 / 511).astype(np.int64)
    for nm, fix, bw in (("dense 4", 4, 0), ("steered 3.0", 0, 3.0), ("steered 3.7", 0, 3.7)):
        c = f"d{fix}" if fix else "s4"; q = z[c][:, :rows].T.astype(np.int64); u = (((q + 2 ** (fix - 1)) << (8 - fix)) if fix else q + 128).astype(np.uint8); n = f"{V}/l{l}_{g}_{nm.replace(' ', '')}"; GV.write(n, u, s8_of(z[f"st_{c}"])[:rows], x, 4, 9, int(bw * d) // 2, 0, None, bool(fix), not fix)
        r = []
        for p in ([], HARD): o = subprocess.run([TB, f"+CASE={n}", *p], capture_output=True, text=True).stdout; m = re.search(r": (\d+) cycles, first read (\d+), (\d+) beats.*-> (\w+)", o); r.append((int(m[1]), int(m[2]), int(m[3]), m[4]))
        nt = rows // 1024; pg = SP.fixed(d, 1024, fix) if fix else SP.P.reads(2 * S.front_end(x, int(bw * d) // 2, 22, None, S.NEAR)["planes"], 1024, "plane"); cy = SP.NC.sim_matrix_h(pg, d, nt, 1024, dict(SP.CF["none" if fix else "same"], ord=1))["t_done"]
        out.append(dict(case=f"{l}.{g}", fmt=nm, cycles=r[0][0], first=r[0][1], beats=r[0][2], ok=[a[3] for a in r], hostile=r[1][0], model=float(cy), x_load=32 if fix else d // 4)); print(out[-1], flush=True)
json.dump(out, open(f"{HERE}/rtl53.json", "w"), indent=0); L = [f"{o['case']:8s} {o['fmt']:12s} {o['cycles']:6d} cycles, first read {o['first']:4d}, {o['beats']:6d} beats, model without x load {o['model']:7.0f}, model / RTL {o['model'] / (o['cycles'] - o['x_load']):.3f}, slow memory {o['hostile']:6d}, {' '.join(o['ok'])}" for o in out]; open(f"{HERE}/rtl53.txt", "w").write("\n".join(L) + "\n"); print("\n".join(L))
