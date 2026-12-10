"""Run 16 E4: quality at the first positions of a sequence (short prompts = the board demo), which every earlier study
skipped (Runs 6-15 score positions >= 16). Which block causes it?
Text: the two E1 prompts (+ their greedy FP continuation, 21 tokens) and the first 64 positions of the four E3 windows.
Variants (all from Run-15 study.py, FP head): A_ideal (N3.0 + ideal VU, FP K/V), B3_spec_ksm10 (N3.0 + §7.5 VU + K smoothing),
C4_fpw_ksm10 (FP weights + §7.5 VU + K smoothing), C1_fpw_kvfp (FP weights, q/K/V unquantised), plus
D4 = dense INT4 (M0 4.0 b, same engine) + ideal VU and N4 = N4.0 (nested, B 4.0) + ideal VU as references.
KL(FP || variant) and top-1 per position [meas, real Qwen3-0.6B, teacher forcing].
usage: python3 sim/2026-12-10_run16_whole_token/early_pos.py  (~10 min) -> early_pos.json"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
R15 = f"{ROOT}/sim/2026-12-10_run15_vu_formats"; sys.path.insert(0, R15)
import hwlin as H, importlib.util as IU
S15 = IU.module_from_spec(IU.spec_from_file_location('study15', f'{R15}/study.py')); S15.__spec__.loader.exec_module(S15)   # Run-15 study.py (run7 also has a study.py)
from hwlin import Q, V, A
from tokenizers import Tokenizer
NP = 64


def lsm(z): return Q.logsoftmax(np.asarray(z, np.float32))


def run(v, ids):
    if v in ("D4", "N4"):
        H.CFG.update(B=4.0, mode=A.M0 if v == "D4" else A.M1, rh=0.05 if v == "N4" else 0.0);
        try: return Q.hidden(ids[None], H.lin_ideal)[0]
        finally: H.CFG.update(B=3.0, mode=A.M1, rh=0.05);
    return S15.run_variant(v, ids)


if __name__ == "__main__":
    t00 = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b"); tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json")
    wt = json.load(open(f"{HERE}/whole_token.json"))["prompts"]
    texts = [(k, np.array(p["prompt_ids"] + p["fp_tokens"])) for k, p in wt.items()]
    texts += [(n, ids[:NP]) for n, ids in S15.windows()]
    VAR = ["A_ideal", "B3_spec_ksm10", "C4_fpw_ksm10", "C1_fpw_kvfp", "D4", "N4"]
    res = {}
    for name, ids in texts:
        hf = Q.hidden(ids[None])[0]; lf = lsm(hf[:-1] @ Q.W["embed"].T); res[name] = dict(n=int(len(ids) - 1))
        for v in VAR:
            with np.errstate(all="ignore"): h = run(v, ids)
            lp = lsm(h[:-1] @ Q.W["embed"].T)
            res[name][v] = dict(kl=(np.exp(lf) * (lf - lp)).sum(-1).tolist(), top1=(lp.argmax(-1) == lf.argmax(-1)).astype(int).tolist())
            print(name, v, np.round(res[name][v]["kl"][:8], 3), round(time.time() - t00), flush=True)
        json.dump(res, open(f"{HERE}/early_pos.json", "w"))
    print("done", round(time.time() - t00))
