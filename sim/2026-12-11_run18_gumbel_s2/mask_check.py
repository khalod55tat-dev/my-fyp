"""Run 18 E3c: why faults F2 and F3 left every trace word unchanged. Prompt A, decode step 0 (position 4): run layers up
to the faulted one, then the faulted layer twice (clean / faulty) and compare the intermediate VU values bit for bit.
F2 (layer 5, rmsnorm lane 7 one ulp low) and F3 (layer 20 gate;up row 3 + x_0): expected to change the fp32 value but not
the INT8 vector the next engine pass sees (q8 absorbs it), hence h2 identical.
usage (repo root): python3 sim/2026-12-11_run18_gumbel_s2/mask_check.py (~1 min) -> mask_check.json"""
import sys, os, json, copy, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import trace_hash as TH
WT, V, Q, H, HS = TH.WT, TH.V, TH.Q, TH.H, TH.HS; F32 = np.float32
from tokenizers import Tokenizer
if __name__ == "__main__":
    ROOT = TH.ROOT; Q.load(f"{ROOT}/models/qwen3-0.6b"); tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json")
    km = np.load(f"{ROOT}/work/run15/kmax.npy").astype(np.float64); c = np.maximum(km, 1e-3); c = c / np.exp(np.log(c).mean(-1, keepdims=True))
    H.KSM.update({l: c[l].astype(F32) for l in range(28)}); V.set_format("fp32", ksm=True)
    ids = tok.encode("The capital of France is").ids; _, cache = WT.prefill(ids[:-1]); pos = len(ids) - 1
    h = Q.W["embed"][ids[-1]].astype(F32); clean = TH.make_eng(); out = {}
    for l in range(21):
        if l in (5, 20):
            kc, kf = {}, {}
            hc = WT.decode_layer(h, l, copy.deepcopy(cache), pos, (lambda x, n: clean(x, n)), kc)
            if l == 5:
                r0 = V.rmsnorm
                def rf(x, g):
                    o = np.array(r0(x, g), F32); b = o.reshape(-1).view(np.uint32); b[7] -= 1; return o
                V.rmsnorm = rf
                try: WT.decode_layer(h, l, copy.deepcopy(cache), pos, (lambda x, n: clean(x, n)), kf)
                finally: V.rmsnorm = r0
                keys = ["x", "xq", "sx", "qn", "kn", "qi", "x2", "x2q", "h2"]
            else:
                fe = TH.make_eng("F3"); WT.decode_layer(h, l, copy.deepcopy(cache), pos, (lambda x, n: fe(x, n)), kf)
                keys = ["yg_i", "gu", "m", "mq", "sm", "yd_i", "h2"]
            out[f"L{l}"] = {k: int((np.asarray(V.bits(kc[k]) if np.asarray(kc[k]).dtype == np.float32 else kc[k]) != np.asarray(V.bits(kf[k]) if np.asarray(kf[k]).dtype == np.float32 else kf[k])).sum()) for k in keys}
            print(l, out[f"L{l}"], flush=True)
        h = WT.decode_layer(h, l, cache, pos, (lambda x, n: clean(x, n)))
    json.dump(out, open(f"{HERE}/mask_check.json", "w"), indent=1)
