"""Run 7: Qwen3-0.6B validation part 2 - per-layer x type allocation with the full option menu, + GPTQ-rounded planes.

Inputs: proxy.json and work/run7_gptq_t.npz from calib.py (calibration windows, disjoint from the eval windows).
Eval text: wiki windows 0-7 (H0 = 0-3 fit, H1 = 4-7 held-out) + 4 code windows (domain shift), as Run 6.
Phases (results are cached in results_run7.json, so the script can be resumed):
  U   uniform baselines on the new windows (RTN): I4, S2.5, S3.0, S3.5, N3.0, N3.5, N4.0
  P   measured block probes, scored on H0 only: 7 blocks of 4 layers x 4 groups, each at S2.0, everything else FP
  L   per-layer x type plans: KL model pred[l,g,o] = c[block,g] * e[l,g,o], c fitted from the P probes;
      exact 2-D multiple-choice knapsack (fetched <= B, stored <= cap) over 112 matrices x 9 options;
      B in {2.5, 3.0, 3.5} uncapped (KV260) and B = 3.0 with a 5 b/w cap (A7-Lite); + Run-6 per-type comparators
  Q   GPTQ-rounded planes: dense INT4, uniform N3.0, and the per-layer B = 3.0 plan with GPTQ t
usage: python3 study.py U P L Q
"""
import sys, json, time, numpy as np
from run7lib import *
OUT = "results_run7.json"
RES = json.load(open(OUT)) if os.path.exists(OUT) else {}
NL = 28; BLK = 4
def save(): json.dump(RES, open(OUT, "w"), indent=1)
def rec(key, cfg, n=None, **extra):
    if key in RES: return RES[key]
    t = time.time()
    if n is None: m = metrics(cfg)
    else:
        seq, lpf = STATE["SEQ"], STATE["LPF"]; STATE["SEQ"], STATE["LPF"] = seq[:n], lpf[:n]
        m = metrics(cfg, {"h0": slice(0, n)}); STATE["SEQ"], STATE["LPF"] = seq, lpf
    m.update(extra); m["sec"] = round(time.time() - t, 1); m["quant"] = QUANT["mode"]
    RES[key] = m; save()
    print(f"{key[:70]:70s} " + " ".join(f"{k}={v:.4f}" for k, v in m.items() if k.startswith("kl_")) +
          (f" pplw={m['ppl_wiki']:.2f}" if "ppl_wiki" in m else "") + f" {m['sec']}s", flush=True); return m

def kl_model(PX):
    """per-matrix predicted KL for every option: c[block, g] * e[l, g, o]"""
    pred = {}
    for g in GROUPS:
        for b in range(NL // BLK):
            Ls = range(b * BLK, (b + 1) * BLK)
            c = RES[f"P|b{b}|{g}|S2.0"]["kl_h0"] / sum(PX[f"{l}.{g}"]["S2.0"] for l in Ls)
            for l in Ls: pred[f"{l}.{g}"] = {o: c * PX[f"{l}.{g}"][o] for o in PMENU}
    return pred

def alloc_layer(pred, B, capb=8.0, menu=PMENU):
    names = [f"{l}.{g}" for l in range(NL) for g in GROUPS]
    items = [[(int(round(MENU[o][1] * 2)) * UNIT[n.split(".")[1]], (STORE[o] // 4) * UNIT[n.split(".")[1]], pred[n][o])
              for o in menu] for n in names]
    tot = sum(UNIT.values()) * NL
    p, ch = mck2(items, int(round(B * 2 * tot)), int(capb / 4 * tot + 1e-9))
    return p, {n: menu[k] for n, k in zip(names, ch)}

def plan_summary(cfg):
    out = {}
    for g in GROUPS:
        out[g] = [cfg[f"{l}.{g}"] for l in range(NL)]
    return out

if __name__ == "__main__":
    phases = sys.argv[1:]
    Q.load(f"{ROOT}/models/qwen3-0.6b"); D = np.load(f"{ROOT}/work/data/run7_seqs.npz")
    seq = np.concatenate([D["wiki"][:8], D["code"][:4]]).astype(np.int64)
    t0 = time.time(); nll = build_ref(seq)
    RES["FP"] = {f"ppl_{k}": float(np.exp(nll[s].mean())) for k, s in SETS.items()}; save()
    print("fp ref", round(time.time() - t0, 1), "s", RES["FP"], flush=True)
    PX = json.load(open("proxy.json"))["e"]
    for ph in phases:
        if ph == "U":
            for o in ("I4", "N3.0", "S3.0", "S2.5", "N3.5", "S3.5", "N4.0"):
                rec(f"U|{o}", full({g: o for g in GROUPS}), b=MENU[o][1], store=STORE[o])
        if ph == "P":
            for b in range(NL // BLK):
                for g in GROUPS:
                    cfg = {f"{l}.{g}": "S2.0" for l in range(b * BLK, (b + 1) * BLK)}
                    rec(f"P|b{b}|{g}|S2.0", cfg, n=4)
        if ph == "L":
            pred = kl_model(PX)
            for B, capb in ((3.0, 8.0), (2.5, 8.0), (3.5, 8.0), (3.0, 5.0)):
                p, cfg = alloc_layer(pred, B, capb)
                rec(f"L|layer|B{B}|cap{capb}", cfg, b=fetch_bits(cfg), store=stored_bits(cfg), pred=p, plan=plan_summary(cfg))
            # Run-6 per-type comparators on the new windows
            for key, a in (("T|B2.5|cap8.0", {"qkv": "N3.0", "o": "S2.0", "gu": "S2.0", "down": "N3.0"}),
                           ("T|B3.0|cap5.0", {"qkv": "S3.0", "o": "S3.0", "gu": "S3.0", "down": "N3.0"})):
                cfg = full(a); rec(key, cfg, b=fetch_bits(cfg), store=stored_bits(cfg),
                                   pred=float(sum(pred[n][o] for n, o in cfg.items())), assign=a)
            for o in ("I4", "N3.0", "S3.0", "S2.5", "N3.5", "S3.5", "N4.0"):          # additive prediction of the uniform points
                if f"U|{o}" in RES: RES[f"U|{o}"]["pred"] = float(sum(pred[f"{l}.{g}"][o] for l in range(NL) for g in GROUPS))
            save()
        if ph == "Q":
            T = np.load(f"{ROOT}/work/run7_gptq_t.npz"); GPTQ_T.update({k.replace("_", "."): T[k] for k in T.files}); del T
            QUANT["mode"] = "gptq"; QC.clear()
            rec("G|I4", full({g: "I4" for g in GROUPS}), b=4.0, store=4)
            rec("G|N3.0", full({g: "N3.0" for g in GROUPS}), b=3.0, store=8)
            cfg = {k: v for k, v in zip([f"{l}.{g}" for l in range(NL) for g in GROUPS],
                                        [RES["L|layer|B3.0|cap8.0"]["plan"][g][l] for l in range(NL) for g in GROUPS])}
            rec("G|L|layer|B3.0|cap8.0", cfg, b=fetch_bits(cfg), store=stored_bits(cfg))
            rec("G|S3.0", full({g: "S3.0" for g in GROUPS}), b=3.0, store=4)
            QUANT["mode"] = "rtn"; QC.clear()
        print("phase", ph, "done", round(time.time() - t0), "s", flush=True)
