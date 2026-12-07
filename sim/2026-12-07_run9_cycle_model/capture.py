"""Run 9 step 1: real Qwen3-0.6B activations at the inputs of all 112 linear groups, for the cycle-level model.
Same method as Run 8 capture.py (FP forward of model/qwen3np.py), but 8 decode positions from two prompts:
  P0 = the Run-8 English paragraph (last 4 positions), P1 = a short Python snippet (last 4 positions).
Writes work/run9/acts.npz (git-ignored): key "<layer>.<group>" -> (8, d_in) float32, and capture_info.json.
usage (repo root): python3 sim/2026-12-07_run9_cycle_model/capture.py"""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model"); import qwen3np as Q
from tokenizers import Tokenizer
PROMPTS = [("The memory wall limits how fast a small language model can generate text on an embedded board. "
            "Each new token needs every weight to be read from DRAM once, so the number of bytes moved per token "
            "sets the speed. A near-memory engine can read fewer bits for the inputs that matter least."),
           ("def moving_average(x, k):\n    out = []\n    s = 0.0\n    for i, v in enumerate(x):\n        s += v\n"
            "        if i >= k:\n            s -= x[i - k]\n        out.append(s / min(i + 1, k))\n    return out\n")]
K = 4
tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json"); Q.load(f"{ROOT}/models/qwen3-0.6b")
acts, info = {}, dict(prompts=PROMPTS, positions_per_prompt=K, n_tokens=[])
for p in PROMPTS:
    ids = np.array([tok.encode(p).ids]); info["n_tokens"].append(int(ids.shape[1])); cur = {}
    def lin(x, w, name):
        cur[name] = x[-K:].astype(np.float32).copy(); return x @ w
    Q.hidden(ids, lin)
    for k, v in cur.items(): acts.setdefault(k, []).append(v)
acts = {k: np.concatenate(v, 0) for k, v in acts.items()}
os.makedirs(f"{ROOT}/work/run9", exist_ok=True); np.savez(f"{ROOT}/work/run9/acts.npz", **acts)
info["matrices"] = len(acts); info["tokens_total"] = 2 * K
json.dump(info, open(f"{HERE}/capture_info.json", "w"), indent=1); print({k: info[k] for k in ("n_tokens", "matrices", "tokens_total")})
