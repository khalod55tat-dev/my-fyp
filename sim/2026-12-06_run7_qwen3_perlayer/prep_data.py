"""Run 7 text set (same recipe as Run 6; prep_data.py of Run 6 was not pushed, so it is rebuilt here).
wiki : WikiText-2 raw test split, first ~131 KB (public GitHub copy, see README) -> Qwen3 tokenizer -> 128-token windows
       eval windows 0-7 (H0 = 0-3 fit, H1 = 4-7 held-out); calibration windows 8-23 (activations for the proxy + GPTQ Hessians)
code : numpy lib/_function_base_impl.py source -> 4 x 128-token windows (domain-shift set)
usage: python3 prep_data.py   (writes work/data/run7_seqs.npz, data_info.json)"""
import numpy as np, os, json, hashlib
from tokenizers import Tokenizer
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json")
wt = open(f"{ROOT}/work/data/wikitext2_test_head.txt", encoding="utf-8").read()
import numpy.lib._function_base_impl as fb
ct = open(fb.__file__, encoding="utf-8").read()
w = np.array(tok.encode(wt).ids); c = np.array(tok.encode(ct).ids)
win = lambda a, n, o=0: a[o * 128:(o + n) * 128].reshape(n, 128)
np.savez(f"{ROOT}/work/data/run7_seqs.npz", wiki=win(w, 8), calib=win(w, 16, 8), code=win(c, 4))
info = {"wiki_tokens_total": int(len(w)), "code_tokens_total": int(len(c)),
        "wiki_sha256": hashlib.sha256(wt.encode()).hexdigest(), "code_file": "numpy/lib/_function_base_impl.py (numpy " + np.__version__ + ")",
        "eval_wiki": "windows 0-7 (tokens 0-1023)", "calib": "windows 8-23 (tokens 1024-3071)", "code": "windows 0-3"}
json.dump(info, open(os.path.join(os.path.dirname(__file__), "data_info.json"), "w"), indent=1); print(info)
