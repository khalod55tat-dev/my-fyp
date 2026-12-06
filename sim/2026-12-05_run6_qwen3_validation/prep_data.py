"""Run 6 data prep: tokenise the text sources with the Qwen3 tokenizer and cut 128-token windows.
wiki : first ~131 KB of the WikiText-2 *raw* test split (public copy, see README; the full split is ~1.3 MB)
code : Python source of the installed numpy package (a different domain, real text) -> domain-shift test
Output: work/data/run6_seqs.npz with wiki (12,128) and code (6,128) int32 token ids (not committed)."""
import numpy as np, os, sys, glob, hashlib, json
from tokenizers import Tokenizer
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json")
wiki = "\n".join(l.rstrip() for l in open(f"{ROOT}/work/data/prose32k.txt", encoding="utf-8").read().split("\n"))
import numpy as _np
files = sorted(glob.glob(os.path.join(os.path.dirname(_np.__file__), "lib", "_*_impl.py")))[:6]
code = "\n".join(open(f, encoding="utf-8").read() for f in files)
def windows(text, n, T=128):
    ids = np.array(tok.encode(text).ids, np.int32); step = (len(ids) - T) // n
    return np.stack([ids[i * step:i * step + T] for i in range(n)]), len(ids)
w, nw = windows(wiki, 12); c, nc = windows(code, 6)
np.savez(f"{ROOT}/work/data/run6_seqs.npz", wiki=w, code=c)
info = dict(wiki_tokens=nw, code_tokens=nc, code_files=[os.path.basename(f) for f in files],
            wiki_sha256=hashlib.sha256(open(f"{ROOT}/work/data/prose32k.txt", "rb").read()).hexdigest())
json.dump(info, open("data_info.json", "w"), indent=1); print(info)
print(repr(tok.decode(w[0][:40].tolist()))); print(repr(tok.decode(c[1][:40].tolist())))
