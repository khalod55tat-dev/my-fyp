"""Run 17 E3: per-token budget boost for the FIRST token of a sequence (BACKLOG idea "first-token weight error", Run 16).
Run 16 E4 found KL at position 0 is 5-7x that of later positions under every weight format, with the VU exact there.
The per-token budget is already a descriptor field (A3 §7.1 w7), so the first token can be run at a higher budget at the
cost of one token's extra bytes. Variants (position 0 only; positions >= 1 stay at N3.0; VU §7.5 + K smoothing; FP head):
  N3.0 (spec, = Run-16 B3_spec_ksm10), N4.0, N5.0, N8 (M1 at B 8 = all columns hi = full INT8 weights), FPW0 (position 0 with
  FP weights, the limit). KL(FP || variant) and top-1 per position 0..63 on the Run-16 E4 texts [meas, real Qwen3-0.6B].
usage (repo root): python3 sim/2026-12-11_run17_head_screen/boost.py  (~10 min) -> boost.json"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
R15 = f"{ROOT}/sim/2026-12-10_run15_vu_formats"; sys.path.insert(0, R15)
import hwlin as H, importlib.util as IU
S15 = IU.module_from_spec(IU.spec_from_file_location('study15', f'{R15}/study.py')); S15.__spec__.loader.exec_module(S15)
from hwlin import Q, V, A
NP = 64
BOOST = {"N3.0": None, "N4.0": (A.M1, 4.0, 0.15), "N5.0": (A.M1, 5.0, 0.30), "N8": (A.M1, 8.0, 1.0), "FPW0": "fpw"}
CUR = {"b": None}
_tiers = H.tiers


def tiers_boost(xq, d_in):
    mh, ma = _tiers(xq, d_in); b = CUR["b"]
    if b is None or isinstance(b, str) or xq.shape[0] < 2: return mh, ma
    mode, B, rh = b; Nh, Na = A.budgets(mode, B, rh, d_in)
    h0, a0 = H.rscan(H.rbins(np.abs(xq[:1])), (Nh, Na)); mh = mh.copy(); ma = ma.copy(); mh[0] = h0[0]; ma[0] = a0[0]
    return mh, ma


def lin_boost(x, name, exact=False):
    y = H.lin_spec(x, name, exact)
    if CUR["b"] == "fpw": y = y.copy(); y[0] = H.lin_fpw(x[:1], name)[0]
    return y


if __name__ == "__main__":
    t00 = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b"); S15.ksm(1.0); H.tiers = tiers_boost
    wt = json.load(open(f"{ROOT}/sim/2026-12-10_run16_whole_token/whole_token.json"))["prompts"]
    texts = [(k, np.array(p["prompt_ids"] + p["fp_tokens"])) for k, p in wt.items()] + [(n, ids[:NP]) for n, ids in S15.windows()]
    res = {}
    for name, ids in texts:
        hf = Q.hidden(ids[None])[0]; lf = Q.logsoftmax((hf[:-1] @ Q.W["embed"].T).astype(np.float32)).astype(np.float64)
        res[name] = dict(n=int(len(ids) - 1))
        for v, b in BOOST.items():
            CUR["b"] = b; V.set_format("fp32", ksm=True)
            with np.errstate(all="ignore"): h, _ = H.hidden_spec(ids, lin_boost, BS=256)
            L = Q.logsoftmax((V.rmsnorm(h, Q.W["norm"])[:-1] @ Q.W["embed"].T).astype(np.float32)).astype(np.float64)
            kl = (np.exp(lf) * (lf - L)).sum(1); res[name][v] = dict(kl=kl.tolist(), top1=(L.argmax(1) == lf.argmax(1)).astype(int).tolist())
        CUR["b"] = None
        print(name, {v: [round(res[name][v]["kl"][0], 3), round(float(np.mean(res[name][v]["kl"][1:4])), 3), round(float(np.mean(res[name][v]["kl"][4:])), 3)] for v in BOOST}, round(time.time() - t00), flush=True)
        json.dump(res, open(f"{HERE}/boost.json", "w"), indent=1)
    print("done", round(time.time() - t00))
