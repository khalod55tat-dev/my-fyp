"""Run 15 E2: does the bit-exact VU spec (A3 §7.5) cost quality? Qwen3-0.6B, real weights, teacher forcing.
Text: WikiText-2 (first 131 KB, public copy, sha256 c102257d...) tokens 3072-4607 = 3 windows of 512 tokens (disjoint from the
Run-7 calibration tokens 1024-3071) + numpy source tokens 0-511 (code). 512-token windows so the online softmax runs 2 blocks.
Reference: the FP model (model/qwen3np.py, fp32, FP weights). Scored positions 16..510 of each window (KL(FP || variant), top-1).
Variants (engine = N3.0, hardware weight format, fp32-emulated integer GEMV; LM head FP on the VU-normed h):
  A_ideal    N3.0 + ideal VU (numpy fp32 norm/RoPE/softmax/SiLU, FP K/V, exact exp)  = the setting of Runs 6-14
  B_spec     N3.0 + VU spec: fp32 RNE/FTZ ops, SFU ROMs, INT8 q and KV (FP16 scales), UINT8 P*s_v, blocks of 256
  C_fpw      FP weights (fp32 x, no INT8) + VU spec  -> the VU's own error
  D_exp6     spec, exp2 ROM 64 entries without the linear term
  E_bs32     spec, online-softmax blocks of 32 positions (stress test of the block rescale)
  F_pfp      spec, P*s_v kept in fp32 for AV (fp MACs instead of UINT8)
  G_bf16     spec, every element op rounded to bf16
  H_fp16     spec, every element op rounded to fp16
  ablations on FP weights (where does C_fpw's error come from?):
  C1_fpw_kvfp  FP weights + spec, but q, K, V not quantised and P*V in fp32 (only norm/RoPE/SFU/exp2/sum-order effects left)
  C2_fpw_qfp   FP weights + spec, q kept fp32 (K/V INT8, P UINT8 as spec)
  fix candidate (needs kcal.py first): per-channel K smoothing c = kmax^alpha folded into q
  C3_fpw_ksm05 / C4_fpw_ksm10   FP weights + spec + K smoothing alpha 0.5 / 1.0
  B2_spec_ksm05 / B3_spec_ksm10 N3.0 + spec + K smoothing alpha 0.5 / 1.0
usage: python3 sim/2026-12-10_run15_vu_formats/study.py   (~35 min on 2 CPUs, peak ~5.8 GB) -> study_results.json"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import hwlin as H
from hwlin import Q, V
from tokenizers import Tokenizer
SKIP = 16
VARIANTS = ["A_ideal", "B_spec", "C_fpw", "D_exp6", "E_bs32", "F_pfp", "G_bf16", "H_fp16", "C1_fpw_kvfp", "C2_fpw_qfp", "C3_fpw_ksm05", "C4_fpw_ksm10", "B2_spec_ksm05", "B3_spec_ksm10"]
OUTF = f"{HERE}/study_results.json"

def windows():
    tok = Tokenizer.from_file(f"{H.ROOT}/models/qwen3-0.6b/tokenizer.json")
    w = np.array(tok.encode(open(f"{H.ROOT}/work/data/wikitext2_test_head.txt", encoding="utf-8").read()).ids)
    import numpy.lib._function_base_impl as fb
    c = np.array(tok.encode(open(fb.__file__, encoding="utf-8").read()).ids)
    return [("wiki0", w[3072:3584]), ("wiki1", w[3584:4096]), ("wiki2", w[4096:4608]), ("code0", c[0:512])]

def ksm(alpha):
    km = np.load(f"{H.ROOT}/work/run15/kmax.npy").astype(np.float64); c = np.maximum(km, 1e-3) ** alpha
    c = c / np.exp(np.log(c).mean(-1, keepdims=True))
    H.KSM.clear(); H.KSM.update({l: c[l].astype(np.float32) for l in range(28)})

def run_variant(v, ids):
    V.set_format("fp32")
    if v == "A_ideal": return Q.hidden(ids[None], H.lin_ideal)[0]
    BS = 256; lin = H.lin_spec
    if v.startswith("C"): lin = H.lin_fpw
    if v == "C1_fpw_kvfp": V.set_format("fp32", q_int=False, kv_int=False, p_u8=False)
    if v == "C2_fpw_qfp": V.set_format("fp32", q_int=False)
    if "ksm" in v: ksm(0.5 if v.endswith("05") else 1.0); V.set_format("fp32", ksm=True)
    if v == "D_exp6": V.set_format("fp32", exp_bits=6, exp_lin=False)
    if v == "E_bs32": BS = 32
    if v == "F_pfp": V.set_format("fp32", p_u8=False)
    if v == "G_bf16": V.set_format("bf16")
    if v == "H_fp16": V.set_format("fp16")
    with np.errstate(all="ignore"):
        h, _ = H.hidden_spec(ids, lin, BS)
        out = V.rmsnorm(h, Q.W["norm"])
    V.set_format("fp32"); return out

def lsm(h): return Q.logsoftmax((h @ Q.W["embed"].T).astype(np.float32))

if __name__ == "__main__":
    Q.load(f"{H.ROOT}/models/qwen3-0.6b")
    res = json.load(open(OUTF)) if os.path.exists(OUTF) else {}
    for name, ids in windows():
        if name in res and all(v in res[name] or v == "H_fp16" for v in VARIANTS): continue
        t0 = time.time(); hf = Q.hidden(ids[None])[0]
        pos = np.arange(SKIP, len(ids) - 1)
        ref = [lsm(hf[p0:min(p0 + 128, len(ids) - 1)]) for p0 in range(SKIP, len(ids) - 1, 128)]
        nll_fp = -np.concatenate([r[np.arange(len(r)), ids[p0 + 1:p0 + 1 + len(r)]] for r, p0 in zip(ref, range(SKIP, len(ids) - 1, 128))])
        res.setdefault(name, {})["FP"] = dict(nll=nll_fp.tolist())
        print(name, "FP", round(time.time() - t0), flush=True)
        for v in VARIANTS:
            if v in res[name]: continue
            if v == "H_fp16" and name not in ("wiki0", "wiki1"): continue      # overflows (NaN) on both: not repeated
            t0 = time.time(); h = run_variant(v, ids)
            kl, t1, nll = [], [], []
            for r, p0 in zip(ref, range(SKIP, len(ids) - 1, 128)):
                hh = h[p0:p0 + len(r)]
                if not np.isfinite(hh).all():
                    kl += [float("nan")] * len(r); t1 += [0] * len(r); nll += [float("nan")] * len(r); continue
                lp = lsm(hh); kl += (np.exp(r) * (r - lp)).sum(-1).tolist()
                t1 += (lp.argmax(-1) == r.argmax(-1)).astype(int).tolist()
                nll += (-lp[np.arange(len(r)), ids[p0 + 1:p0 + 1 + len(r)]]).tolist()
            res[name][v] = dict(kl=kl, top1=t1, nll=nll, sec=round(time.time() - t0, 1))
            print(name, v, "KL %.4f top1 %.3f (%ds)" % (np.nanmean(kl), np.mean(t1), time.time() - t0), flush=True)
            json.dump(res, open(OUTF, "w"))
    print("done")
