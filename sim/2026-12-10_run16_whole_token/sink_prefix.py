"""Run 16 E5 (fix candidate for E4): a fixed 'sink' prefix whose KV-cache rows are precomputed offline.
E4 found that the first positions of a sequence have very high KL under every quantised weight format (position 0: N3.0 ~1-2.5,
dense INT4 2.3-3.4), while FP weights + the §7.5 VU are exact (KL ~1e-3): the weight quantisation of the first token's
massive activations (Sun et al. 2024) is the cause. PrefixQuant / CushionCache prepend fixed tokens whose KV is computed
once. BitSieve version [spec candidate]: prepend n_p fixed tokens; their 28 x (K, V) cache rows are computed OFFLINE with FP
weights (the VU ops at spec, INT8 cache + K smoothing, the same format as every other row), stored in the DRAM image, and
the PS starts every prompt at position n_p. No datapath change; DRAM cost n_p x 28 x 2 x 8 x (128 + 2) B = 58 KB per token.
Emulation: lin = FP weights for the prefix rows, N3.0 engine for every other row (rows are independent in every matrix).
Scores [meas, real Qwen3-0.6B, teacher forcing, KL per position of the ORIGINAL text positions]:
  vs FP without prefix (the model we approximate) and vs FP with the same prefix (what the hardware is meant to compute).
Texts: E1 prompts + FP continuations, the first 64 tokens of the four Run-15 windows.
usage: python3 sim/2026-12-10_run16_whole_token/sink_prefix.py  (~6 min) -> sink_prefix.json"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
R15 = f"{ROOT}/sim/2026-12-10_run15_vu_formats"; sys.path.insert(0, R15)
import hwlin as H, importlib.util as IU
S15 = IU.module_from_spec(IU.spec_from_file_location('study15', f'{R15}/study.py')); S15.__spec__.loader.exec_module(S15)
from hwlin import Q, V
NP = 64
PREFIXES = {"none": [], "eot": [151643], "nl": [198], "eot_nl": [151643, 198]}


def lsm(z): return Q.logsoftmax(np.asarray(z, np.float32))


def spec_h(ids, n_p):
    def lin(x, name):
        y = H.lin_spec(x, name)
        if n_p: y[:n_p] = H.lin_fpw(x[:n_p], name)
        return y
    S15.ksm(1.0); V.set_format("fp32", ksm=True)
    with np.errstate(all="ignore"): h, _ = H.hidden_spec(ids, lin)
    V.set_format("fp32"); return V.rmsnorm(h, Q.W["norm"])


if __name__ == "__main__":
    t00 = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b")
    wt = json.load(open(f"{HERE}/whole_token.json"))["prompts"]
    texts = [(k, np.array(p["prompt_ids"] + p["fp_tokens"])) for k, p in wt.items()] + [(n, ids[:NP]) for n, ids in S15.windows()]
    res = {}
    for name, ids in texts:
        f0 = lsm(Q.hidden(ids[None])[0][:-1] @ Q.W["embed"].T); res[name] = {}
        for pk, pre in PREFIXES.items():
            n_p = len(pre); full = np.array(pre + ids.tolist())
            fp = lsm(Q.hidden(full[None])[0][n_p:-1] @ Q.W["embed"].T)
            hw = lsm(spec_h(full, n_p)[n_p:-1] @ Q.W["embed"].T)
            res[name][pk] = dict(kl_vs_fp_noprefix=(np.exp(f0) * (f0 - hw)).sum(-1).tolist(),
                                 kl_vs_fp_sameprefix=(np.exp(fp) * (fp - hw)).sum(-1).tolist(),
                                 kl_fp_prefix_vs_fp=(np.exp(f0) * (f0 - fp)).sum(-1).tolist(),
                                 top1_vs_fp_noprefix=(hw.argmax(-1) == f0.argmax(-1)).astype(int).tolist())
            print(name, pk, np.round(res[name][pk]["kl_vs_fp_noprefix"][:6], 3), round(time.time() - t00), flush=True)
        json.dump(res, open(f"{HERE}/sink_prefix.json", "w"))
    print("done", round(time.time() - t00))
