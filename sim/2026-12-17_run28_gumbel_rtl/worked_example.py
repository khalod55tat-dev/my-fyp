"""Run 28: worked example for Figure R28.1 from one real case (work/run28/real_en_p37_T1.0): screen ranking vs Gumbel-key
ranking (the keys are the ones the RTL produced bit-exactly). Writes worked_example.json."""
import os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
D = f"{ROOT}/work/run28/real_en_p37_T1.0"; M = json.load(open(f"{D}/case.json"))
rd = lambda f: np.array([((int(l, 16) & ((1 << 36) - 1)) ^ (1 << 35)) - (1 << 35) for l in open(f"{D}/{f}").read().split()], np.int64)
y, k = rd("y.hex"), rd("keys.hex"); n = k - y
from tokenizers import Tokenizer
tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json"); s = lambda r: tok.decode([int(r)])
oy = np.lexsort((np.arange(len(y)), -y)); ok = np.lexsort((np.arange(len(k)), -k)); ry = np.empty(len(y), int); ry[oy] = np.arange(len(y))
w = int(ok[0])
txt = (f"worked example [real, 'en' position 37, T = 1, GSCALE {M['GSCALE']}, GSH {M['GSH']}]\n"
       f"screen top 1: row {int(oy[0])} '{s(oy[0]).strip()}'  y = {int(y[oy[0]]):,}\n"
       f"Gumbel winner: row {w} '{s(w).strip()}'  y = {int(y[w]):,} (screen rank {int(ry[w]) + 1})\n"
       f"  n = {int(n[w]):+,}  → key = {int(k[w]):,}\n"
       f"key ranks 2, 3: '{s(ok[1]).strip()}' (screen rank {int(ry[ok[1]]) + 1}), '{s(ok[2]).strip()}' (rank {int(ry[ok[2]]) + 1})\n"
       f"max |n| on this screen {int(np.abs(n).max()):,} LSB (< 2^23)")
out = dict(text=txt, screen_top=[[int(r), s(r), int(y[r])] for r in oy[:5]], gumbel_top=[[int(r), s(r), int(y[r]), int(n[r]), int(ry[r]) + 1] for r in ok[:5]])
json.dump(out, open(f"{HERE}/worked_example.json", "w"), indent=1, ensure_ascii=False); print(txt); print(out["gumbel_top"])
