"""Run 8 step 1: capture real Qwen3-0.6B activations (FP forward) at the inputs of all 112 linear groups.
Prompt: a fixed English paragraph (below), 2 decode positions (the last two tokens).
Writes work/run8/acts.npz (git-ignored): key "<layer>.<group>" -> (2, d_in) float32.
usage (repo root): python3 sim/2026-12-06_run8_golden_vectors/capture.py"""
import sys, os, numpy as np, json
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, f"{ROOT}/model"); import qwen3np as Q
from tokenizers import Tokenizer
PROMPT = ("The memory wall limits how fast a small language model can generate text on an embedded board. "
          "Each new token needs every weight to be read from DRAM once, so the number of bytes moved per token "
          "sets the speed. A near-memory engine can read fewer bits for the inputs that matter least.")
tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json")
ids = np.array([tok.encode(PROMPT).ids]); Q.load(f"{ROOT}/models/qwen3-0.6b")
acts = {}
def lin(x, w, name):
    acts[name] = x[-2:].astype(np.float32).copy(); return x @ w
h = Q.hidden(ids, lin)
nxt = int(np.argmax(h[0, -1] @ Q.W["embed"].T))
os.makedirs(f"{ROOT}/work/run8", exist_ok=True); np.savez(f"{ROOT}/work/run8/acts.npz", **acts)
info = dict(prompt=PROMPT, n_tokens=int(ids.shape[1]), positions=[int(ids.shape[1]) - 2, int(ids.shape[1]) - 1],
            next_token_fp=tok.decode([nxt]), matrices=len(acts))
json.dump(info, open(os.path.join(os.path.dirname(__file__), "capture_info.json"), "w"), indent=1); print(info)
