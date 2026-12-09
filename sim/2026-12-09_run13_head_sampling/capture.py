"""Run 13 step 1: LM-head inputs h (final RMSNorm output, 1024-d) on real Qwen3-0.6B for the sampling study.
Same text and positions as Run 12 (so results line up): WikiText-2 eval windows 24-31 (Run-10 windows, disjoint from the
Run-7 calibration windows 8-23) and numpy-source code windows 4-7, every second position (1, 3, ..., 127) -> 768 positions.
Layer configs: FP (isolates the head) and uniform nested N3.0 (thesis point; Run-7 datapath `run7lib.py`: INT8 per-token x,
G = 128, RTN sign-magnitude + residual, hardware Ckt-1 scan).
usage (repo root): python3 sim/2026-12-09_run13_head_sampling/capture.py FP|N3.0   -> work/run13/h_<cfg>.npz"""
import sys, os, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/sim/2026-12-06_run7_qwen3_perlayer"); import run7lib as R
Q = R.Q
from tokenizers import Tokenizer
cfgname = sys.argv[1]
tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json")
wt = open(f"{ROOT}/work/data/wikitext2_test_head.txt", encoding="utf-8").read()
import numpy.lib._function_base_impl as fb
ct = open(fb.__file__, encoding="utf-8").read()
w = np.array(tok.encode(wt).ids); c = np.array(tok.encode(ct).ids)
wiki = w[24 * 128:32 * 128].reshape(8, 128); code = c[4 * 128:8 * 128].reshape(4, 128)
ids = np.concatenate([wiki, code], 0)
Q.load(f"{ROOT}/models/qwen3-0.6b")
cfg = {} if cfgname == "FP" else R.full({g: cfgname for g in R.GROUPS})
lin = R.make_linear(cfg)
t0 = time.time(); H = []
for i in range(0, len(ids), 2):
    H.append(Q.hidden(ids[i:i + 2], lin)[:, 1::2]); print(cfgname, i, round(time.time() - t0), flush=True)
H = np.concatenate(H, 0).reshape(-1, 1024).astype(np.float32)
nxt = np.concatenate([ids[:, 2::2], np.full((12, 1), -1)], 1).reshape(-1)
os.makedirs(f"{ROOT}/work/run13", exist_ok=True)
np.savez(f"{ROOT}/work/run13/h_{cfgname}.npz", h=H, next_ids=nxt, src=np.array([0] * 512 + [1] * 256), ids=ids)
print("done", round(time.time() - t0))
