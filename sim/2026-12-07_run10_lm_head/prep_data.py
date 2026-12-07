"""Run 10 text set for the LM-head study (extends the Run-7 recipe; the Run-7 eval/calib windows are kept as they were).
wiki : WikiText-2 raw test split, first ~131 KB (public GitHub copy, sha256 c102257d...; see README) -> Qwen3 tokenizer
       -> 128-token windows. Windows 0-7  = Run-7 eval set (kept)
                             windows 8-23 = Run-7 calibration set (used here for the static hot-column list)
                             windows 24-55 = NEW eval windows (32 x 128 tokens), disjoint from calibration
code : numpy lib/_function_base_impl.py source -> windows 0-11 (0-3 = Run-7 code set; 4-11 new)
usage (repo root): python3 sim/2026-12-07_run10_lm_head/prep_data.py   -> work/data/run10_seqs.npz, data_info.json"""
import numpy as np, os, json, hashlib
from tokenizers import Tokenizer
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json")
wt = open(f"{ROOT}/work/data/wikitext2_test_head.txt", encoding="utf-8").read()
import numpy.lib._function_base_impl as fb
ct = open(fb.__file__, encoding="utf-8").read()
w = np.array(tok.encode(wt).ids); c = np.array(tok.encode(ct).ids)
win = lambda a, n, o=0: a[o * 128:(o + n) * 128].reshape(n, 128)
np.savez(f"{ROOT}/work/data/run10_seqs.npz", wiki=win(w, 56), code=win(c, 12))
info = {"wiki_tokens_total": int(len(w)), "code_tokens_total": int(len(c)),
        "wiki_sha256": hashlib.sha256(wt.encode()).hexdigest(),
        "code_file": "numpy/lib/_function_base_impl.py (numpy " + np.__version__ + ")",
        "code_sha256": hashlib.sha256(ct.encode()).hexdigest(),
        "sets": {"wiki_eval": "windows 0-7 + 24-55 (40 x 128 tokens)", "calib": "wiki windows 8-23 (hot-column statistics only)",
                 "code": "windows 0-11 (12 x 128 tokens)"}}
json.dump(info, open(f"{HERE}/data_info.json", "w"), indent=1); print(info)
