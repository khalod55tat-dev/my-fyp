"""Run 6 sanity check of model/qwen3np.py: tied-embedding check, FP perplexity on the wiki/code windows, greedy continuation, timing."""
import sys, os, time, json, numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")); sys.path.insert(0, f"{ROOT}/model")
import qwen3np as Q
from tokenizers import Tokenizer
t = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b"); print("load", round(time.time() - t, 1), "s; lm_head == embed:", Q.W["tied_equal"], flush=True)
D = np.load(f"{ROOT}/work/data/run6_seqs.npz"); out = {"tied_equal": Q.W["tied_equal"]}
for dom in ("wiki", "code"):
    ids = D[dom][:3]; t = time.time(); h = Q.hidden(ids); lp = Q.logsoftmax(h @ Q.W["embed"].T)
    nll = -np.take_along_axis(lp[:, 16:-1], ids[:, 17:, None], -1).mean()
    out[f"ppl_{dom}_3seq"] = float(np.exp(nll)); out[f"sec_{dom}_3x128"] = round(time.time() - t, 1)
    print(dom, "PPL", round(float(np.exp(nll)), 2), "time", out[f"sec_{dom}_3x128"], "s", flush=True)
tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json")
ids = tok.encode("The capital of France is").ids
for _ in range(12):
    h = Q.hidden(np.array([ids])); ids.append(int((h[0, -1] @ Q.W["embed"].T).argmax()))
out["greedy"] = tok.decode(ids); print(out["greedy"])
json.dump(out, open("sanity.json", "w"), indent=1)
