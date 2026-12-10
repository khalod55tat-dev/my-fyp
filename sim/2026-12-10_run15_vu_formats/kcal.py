"""Run 15 E2b: calibration of the per-channel K smoothing factors (fix candidate for the INT8 KV cache).
Pass: FP weights + VU spec over the Run-7 calibration tokens (WikiText-2 tokens 1024-3071 = 4 x 512, disjoint from the
study windows 3072-4607 and the code set); records max |k after RoPE| per (layer, kv head, channel).
c = max^alpha (alpha = 0.5 and 1.0), normalised so that the geometric mean over the 128 channels of each head is 1.
Hardware: k' = k * (1/c) before the KV quantiser, q' = q * c before the q quantiser -> q'.k' = q.k exactly in real arithmetic;
the tables (8 x 128 fp32 per layer for 1/c and c, 2 x 4 KB, 112 KB per model) are read with the layer's command list.
usage: python3 sim/2026-12-10_run15_vu_formats/kcal.py   (~2 min) -> work/run15/kmax.npy, kcal.json"""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import hwlin as H
from hwlin import Q, V
from tokenizers import Tokenizer
Q.load(f"{H.ROOT}/models/qwen3-0.6b")
tok = Tokenizer.from_file(f"{H.ROOT}/models/qwen3-0.6b/tokenizer.json")
w = np.array(tok.encode(open(f"{H.ROOT}/work/data/wikitext2_test_head.txt", encoding="utf-8").read()).ids)
H.CAP = {}
for i in range(4): H.hidden_spec(w[1024 + 512 * i:1024 + 512 * (i + 1)], H.lin_fpw)
km = np.stack([H.CAP[l] for l in range(28)]).astype(np.float32)          # (28, 8, 128)
os.makedirs(f"{H.ROOT}/work/run15", exist_ok=True); np.save(f"{H.ROOT}/work/run15/kmax.npy", km)
r = km.max(-1) / np.median(km, -1)
json.dump(dict(tokens="wiki 1024-3071 (4 x 512)", max_over_median_per_head=dict(median=float(np.median(r)), p90=float(np.percentile(r, 90)), max=float(r.max())),
               layer_max=[float(x) for x in km.max((1, 2))], kmax=km.round(3).tolist()), open(f"{HERE}/kcal.json", "w"))
print("max/median per head: median %.1f p90 %.1f max %.1f" % (np.median(r), np.percentile(r, 90), r.max()))
