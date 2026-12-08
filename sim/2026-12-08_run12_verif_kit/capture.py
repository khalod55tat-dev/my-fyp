"""Run 12 step 1: real Qwen3-0.6B data for the verification kit (FP layers, numpy model `model/qwen3np.py`).
 - LM-head input h (final RMSNorm output) at every second position of WikiText-2 eval windows 24-31 (Run-10 windows,
   disjoint from the Run-7 calibration windows 8-23) and code windows 4-7 -> 768 positions.
 - Layer-13 q (after q_norm + RoPE) and K / V caches (after k_norm + RoPE) of wiki window 24 (128 positions) for the
   STREAM-mode vector case.
usage (repo root): python3 sim/2026-12-08_run12_verif_kit/capture.py   -> work/run12/{h.npz, kv13.npz}, capture_info.json"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model"); import qwen3np as Q
from tokenizers import Tokenizer
tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json")
wt = open(f"{ROOT}/work/data/wikitext2_test_head.txt", encoding="utf-8").read()
import numpy.lib._function_base_impl as fb
ct = open(fb.__file__, encoding="utf-8").read()
w = np.array(tok.encode(wt).ids); c = np.array(tok.encode(ct).ids)
wiki = w[24 * 128:32 * 128].reshape(8, 128); code = c[4 * 128:8 * 128].reshape(4, 128)
Q.load(f"{ROOT}/models/qwen3-0.6b"); t0 = time.time()
H = []
for ids in (wiki, code):
    for i in range(0, len(ids), 2):
        H.append(Q.hidden(ids[i:i + 2])[:, 1::2]); print("h", len(H), round(time.time() - t0), flush=True)
H = np.concatenate(H, 0).reshape(-1, 1024).astype(np.float32)
nxt = np.concatenate([np.concatenate([wiki[:, 2::2], np.full((8, 1), -1)], 1), np.concatenate([code[:, 2::2], np.full((4, 1), -1)], 1)], 0).reshape(-1)
os.makedirs(f"{ROOT}/work/run12", exist_ok=True)
np.savez(f"{ROOT}/work/run12/h.npz", h=H, next_ids=nxt, src=np.array([0] * 512 + [1] * 256))
# layer-13 q / K / V of wiki window 24 (all 128 positions)
L = 13; ids = wiki[:1]; x = Q.W["embed"][ids]; cs = Q.rope(128, 128, Q.CFG["rope_theta"])
for l in range(L): x = Q.block(x, l, Q.dense, cs)
h = Q.rms(x, Q.W[f"{L}.input_layernorm"]).reshape(128, 1024); qkv = h @ Q.W[f"{L}.qkv"]
q = qkv[:, :2048].reshape(1, 128, 16, 128); k = qkv[:, 2048:3072].reshape(1, 128, 8, 128); v = qkv[:, 3072:].reshape(128, 8, 128)
q = Q._rot(Q.rms(q, Q.W[f"{L}.self_attn.q_norm"]).transpose(0, 2, 1, 3), *cs)[0]      # (16, 128, 128)
k = Q._rot(Q.rms(k, Q.W[f"{L}.self_attn.k_norm"]).transpose(0, 2, 1, 3), *cs)[0]      # (8, 128, 128)
np.savez(f"{ROOT}/work/run12/kv13.npz", q=q.astype(np.float32), k=k.astype(np.float32), v=v.transpose(1, 0, 2).astype(np.float32))
json.dump(dict(model="Qwen3-0.6B BF16 (repo release), FP layers", wiki_windows="24-31 (every 2nd position, 512)",
               code_windows="4-7 of numpy/lib/_function_base_impl.py (every 2nd position, 256)",
               wiki_sha256="c102257d05f5463cdb99682d95349571610f5be71da53d1f13b168239978466c",
               kv="layer 13, wiki window 24, q after q_norm+RoPE (16 heads), K after k_norm+RoPE, V (8 kv heads), 128 positions",
               seconds=round(time.time() - t0)), open(f"{HERE}/capture_info.json", "w"), indent=1)
print("done", round(time.time() - t0))
