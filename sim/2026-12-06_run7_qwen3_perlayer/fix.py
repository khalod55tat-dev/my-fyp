"""Run 7 fix tests for the per-layer allocator (after the first per-layer plans lost to uniform nested at B >= 3).
F1 family-corrected KL model: pred[l,g,o] *= k_family, k = measured/predicted KL of the uniform points on H0 (fit half only).
F2 low-bit floor: at B >= 3 the menu drops S2.0 and S2.5 (no 50 % / 37.5 % column skipping in any matrix)
   (cf. the "low-bit cliff" / 3-bit floor in arXiv 2609.34866).
usage: python3 fix.py"""
import json, time, numpy as np
import study as S
from run7lib import *
S.RES.update(json.load(open(S.OUT)))
Q.load(f"{ROOT}/models/qwen3-0.6b"); D = np.load(f"{ROOT}/work/data/run7_seqs.npz")
seq = np.concatenate([D["wiki"][:8], D["code"][:4]]).astype(np.int64); build_ref(seq)
PX = json.load(open("proxy.json"))["e"]; pred = S.kl_model(PX); R = S.RES
fam = lambda o: "N" if o.startswith("N") else ("I" if o == "I4" else "S")
k = {"S": np.mean([R[f"U|{o}"]["kl_h0"] / R[f"U|{o}"]["pred"] for o in ("S2.5", "S3.0", "S3.5")]),
     "N": np.mean([R[f"U|{o}"]["kl_h0"] / R[f"U|{o}"]["pred"] for o in ("N3.0", "N3.5", "N4.0")]),
     "I": R["U|I4"]["kl_h0"] / R["U|I4"]["pred"]}
print("family factors", k, flush=True)
predc = {n: {o: v * k[fam(o)] for o, v in d.items()} for n, d in pred.items()}
FLOOR = [o for o in PMENU if o not in ("S2.0", "S2.5")]
for key, model, B, menu in (("F2|floor|B3.0", pred, 3.0, FLOOR), ("F1|famcorr|B3.0", predc, 3.0, PMENU),
                            ("F2|floor|B3.5", pred, 3.5, FLOOR), ("F12|both|B3.0", predc, 3.0, FLOOR)):
    p, cfg = S.alloc_layer(model, B, 8.0, menu)
    S.rec(key, cfg, b=fetch_bits(cfg), store=stored_bits(cfg), pred=p, plan=S.plan_summary(cfg), family_k=k)
print("fix done", flush=True)
