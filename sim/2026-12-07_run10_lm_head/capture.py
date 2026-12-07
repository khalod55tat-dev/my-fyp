"""Run 10 step 1: capture the LM-head input h (final RMSNorm output, 1024-d) for every position of the Run-10 windows,
with the 28 layers run as FP, uniform nested N3.0 (thesis point) or dense INT4 (D4 baseline), using the Run-7 datapath
(`sim/2026-12-06_run7_qwen3_perlayer/run7lib.py`: INT8 per-token activations, G = 128, RTN sign-magnitude + residual,
hardware Ckt-1 scan). The head itself is NOT applied here; head.py evaluates every head variant on these h.
usage (repo root): python3 sim/2026-12-07_run10_lm_head/capture.py FP|N3.0|D4  -> work/run10/h_<cfg>.npz
FP captures wiki 0-55 + code 0-11; N3.0 / D4 capture the eval sets only (wiki 0-7, 24-55; code 0-11)."""
import sys, os, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/sim/2026-12-06_run7_qwen3_perlayer"); import run7lib as R
Q = R.Q
cfgname = sys.argv[1]
Q.load(f"{ROOT}/models/qwen3-0.6b")
seqs = np.load(f"{ROOT}/work/data/run10_seqs.npz")
cfg = {} if cfgname == "FP" else R.full({g: ("I4" if cfgname == "D4" else cfgname) for g in R.GROUPS})
lin = R.make_linear(cfg)
wid = list(range(56)) if cfgname == "FP" else list(range(8)) + list(range(24, 56))
out = {}; t0 = time.time()
for name, ids in (("wiki", seqs["wiki"][wid]), ("code", seqs["code"])):
    H = np.zeros((len(ids), 128, 1024), np.float32)
    for i in range(0, len(ids), 2):
        H[i:i + 2] = Q.hidden(ids[i:i + 2], lin)
        print(cfgname, name, i, round(time.time() - t0), flush=True)
    out[f"{name}_h"] = H; out[f"{name}_ids"] = ids; out[f"{name}_win"] = np.array(wid if name == "wiki" else list(range(12)))
os.makedirs(f"{ROOT}/work/run10", exist_ok=True)
np.savez(f"{ROOT}/work/run10/h_{cfgname}.npz", **out); print("done", round(time.time() - t0))
