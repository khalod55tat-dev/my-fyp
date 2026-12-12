"""Run 19 step 1: real Qwen3-0.6B activations (FP forward) at the inputs of all 112 linear groups, for the RTL
front-end / planner sweep. Two prompts (English = the Run-8 prompt, code = a short Python function), last 2 positions each.
Writes work/run19/acts.npz (git-ignored): key "<p>.<layer>.<group>" -> (2, d_in) float32, and capture_info.json.
usage (repo root): python3 sim/2026-12-12_run19_rtl_frontend/capture.py   (~1 min)"""
import sys, os, json, numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, f"{ROOT}/model"); import qwen3np as Q
from tokenizers import Tokenizer
PROMPTS = {
 "en": ("The memory wall limits how fast a small language model can generate text on an embedded board. "
        "Each new token needs every weight to be read from DRAM once, so the number of bytes moved per token "
        "sets the speed. A near-memory engine can read fewer bits for the inputs that matter least."),
 "code": ("def moving_average(xs, k):\n    \"\"\"Return the k-point moving average of a list of numbers.\"\"\"\n"
          "    out = []\n    s = sum(xs[:k])\n    out.append(s / k)\n    for i in range(k, len(xs)):\n"
          "        s += xs[i] - xs[i - k]\n        out.append(s / k)\n    return out\n"),
}
tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json"); Q.load(f"{ROOT}/models/qwen3-0.6b")
acts, info = {}, {}
for p, text in PROMPTS.items():
    ids = np.array([tok.encode(text).ids]); cur = {}
    def lin(x, w, name):
        cur[name] = x[-2:].astype(np.float32).copy(); return x @ w
    Q.hidden(ids, lin)
    for k, v in cur.items(): acts[f"{p}.{k}"] = v
    info[p] = dict(n_tokens=int(ids.shape[1]), positions=[int(ids.shape[1]) - 2, int(ids.shape[1]) - 1], matrices=len(cur))
os.makedirs(f"{ROOT}/work/run19", exist_ok=True); np.savez(f"{ROOT}/work/run19/acts.npz", **acts)
info["prompts"] = PROMPTS
json.dump(info, open(os.path.join(os.path.dirname(__file__), "capture_info.json"), "w"), indent=1)
print({k: v for k, v in info.items() if k != "prompts"}, len(acts))
