"""Run 5: held-out (2-fold) validation of the Run-4 per-matrix byte allocator + footprint-capped allocation.
GPT-2 124M, real weights, simulated BitSieve datapath (same set-up as Run 4: INT8 per-token activations, G = 128,
LM head FP, hardware Ckt-1 log-bin budget scan). The 24 x 128 FP-sampled sequences are split into two halves:
H0 = sequences 0-11, H1 = sequences 12-23. Every run is done once on all 24 sequences and its KL / top-1 is
recorded per half, so a plan fitted on H0 can be tested on H1 and vice versa (2-fold cross-fitting).

Phase A  isolated type menu  (52 runs: 13 options x 4 types)
Phase B  per-layer probes     (48 runs: one matrix at {4,skip} 2 b)
Phase J  joint validation of plans fitted on H0, H1 (and on all 24 = Run-4 in-sample), uniform baselines,
         and footprint-capped plans (2-D exact multiple-choice knapsack: fetched bits <= B, stored bits <= cap).
usage: python3 r5_holdout.py A|B|J
"""
import numpy as np, json, os, sys, time, hashlib
import r4_mixed as R
R.MENU["N3.0"] = ("N84", 3.0, 0.05); R.BITS["N3.0"] = 3.0
OPTS = list(R.MENU)
STORE = {o: (8 if R.MENU[o][0] in ("N84", "int8") else 4) for o in OPTS}        # stored bits / weight
TY = R.TYPES; SH = R.SHORT
UNIT = {"attn.c_attn": 3, "attn.c_proj": 1, "mlp.c_fc": 4, "mlp.c_proj": 4}      # params / 589,824
HALF = {"h0": slice(0, 12), "h1": slice(12, 24), "all": slice(0, 24)}
def out_file(ph): return f"results_run5_{ph}.json"
def load_all():
    D = {}
    for ph in "ABJ":
        if os.path.exists(out_file(ph)): D.update(json.load(open(out_file(ph))))
    return D
def metrics_half(lp):
    P = np.exp(R.LPF); klr = (P * (R.LPF - lp)).sum(-1).mean(-1)           # per sequence
    t1r = (lp.argmax(-1) == R.LPF.argmax(-1)).mean(-1)
    m = {}
    for h, s in HALF.items():
        m[f"kl_{h}"] = float(klr[s].mean()); m[f"top1_{h}"] = float(t1r[s].mean())
    return m
def rec(RES, ph, key, cfg, start=0, **extra):
    if key in RES: return RES[key]
    t = time.time(); m = metrics_half(R.run(cfg, start)); m.update(extra); m["sec"] = round(time.time() - t, 1)
    RES[key] = m; json.dump(RES, open(out_file(ph), "w"), indent=1)
    print(f"{key:44s} KL h0={m['kl_h0']:.4f} h1={m['kl_h1']:.4f} all={m['kl_all']:.4f} {m['sec']}s", flush=True); return m
# ---------------- allocation ----------------
def cost(t, o): return int(round(R.BITS[o] * 2)) * UNIT[t]          # fetched, 0.5-bit units
def fcost(t, o): return (STORE[o] // 4) * UNIT[t]                  # stored, 4-bit units
def cap_of(B): return int(round(B * 2 * 144))
def fcap_of(cap_bits): return int(round(cap_bits / 4 * 144))
def mck2(items, cap, fcap):
    """exact 2-D multiple-choice knapsack: items = [[(c, f, value, label)]]; minimise sum value, sum c <= cap, sum f <= fcap"""
    INF = 1e18; dp = np.full((cap + 1, fcap + 1), INF); dp[0, 0] = 0.0; back = []
    for opts in items:
        nd = np.full_like(dp, INF); arg = np.full(dp.shape, -1, np.int8)
        for k, (c, f, v, _) in enumerate(opts):
            if c > cap or f > fcap: continue
            cand = np.full_like(dp, INF); cand[c:, f:] = dp[:cap + 1 - c, :fcap + 1 - f] + v
            b = cand < nd; nd[b] = cand[b]; arg[b] = k
        back.append(arg); dp = nd
    i, j = np.unravel_index(np.argmin(dp), dp.shape); best = dp[i, j]; ch = []
    for n in range(len(items) - 1, -1, -1):
        k = back[n][i, j]; ch.append(int(k)); i -= items[n][k][0]; j -= items[n][k][1]
    return float(best), ch[::-1]
def KLA(D, h, t, o): return D[f"A|{SH[t]}|{o}"][f"kl_{h}"]
def probe(D, h, l, t): return D[f"B|{l}|{SH[t]}|S2.0"][f"kl_{h}"]
def alloc_type(D, h, B, capb=8.0):
    items = [[(12 * cost(t, o), 12 * fcost(t, o), KLA(D, h, t, o), o) for o in OPTS] for t in TY]
    p, ch = mck2(items, cap_of(B), fcap_of(capb)); return p, {t: OPTS[k] for t, k in zip(TY, ch)}
def alloc_layer(D, h, B, capb=8.0):
    items, keys = [], []
    for l in range(12):
        for t in TY:
            s = np.array([probe(D, h, m, t) for m in range(12)]); w = probe(D, h, l, t) / s.sum()
            items.append([(cost(t, o), fcost(t, o), KLA(D, h, t, o) * w, o) for o in OPTS]); keys.append(f"{l}.{t}")
    p, ch = mck2(items, cap_of(B), fcap_of(capb)); return p, {k: OPTS[c] for k, c in zip(keys, ch)}
def stored_bits(cfg):
    tot = sum(R.PARAMS.values()) * 12
    return sum(R.PARAMS[k.split(".", 1)[1]] * STORE[o] for k, o in cfg.items()) / tot
def phash(cfg): return hashlib.md5(json.dumps(sorted(cfg.items())).encode()).hexdigest()[:10]
if __name__ == "__main__":
    ph = sys.argv[1]
    RES = json.load(open(out_file(ph))) if os.path.exists(out_file(ph)) else {}
    t0 = time.time(); R.LPF = R.run({}); print("fp ref", round(time.time() - t0, 1), "s", flush=True)
    if ph == "A":
        for o in OPTS:
            for t in TY: rec(RES, ph, f"A|{SH[t]}|{o}", R.full({t: o}), b=R.BITS[o])
    if ph == "B":
        R.build_cache()
        for l in range(12):
            for t in TY: rec(RES, ph, f"B|{l}|{SH[t]}|S2.0", {f"{l}.{t}": "S2.0"}, start=l)
    if ph == "J":
        D = load_all(); D.update(RES)
        for o in ("S2.0", "S2.5", "S3.0", "N3.0", "S3.5", "N3.5", "I4", "N4.0"):
            rec(RES, ph, f"U|{o}", R.full({t: o for t in TY}), b=R.BITS[o], store=STORE[o])
        jobs = []
        for B in (2.0, 2.5, 3.0, 3.5):
            for h in ("h0", "h1", "all"):
                jobs.append(("type", h, B, 8.0)); jobs.append(("layer", h, B, 8.0))
        for capb in (4.0, 4.5, 5.0, 5.5, 6.0):
            for h in ("h0", "h1"): jobs.append(("layer", h, 3.0, capb))
        for capb in (4.0, 5.0):
            for h in ("h0", "h1"): jobs.append(("layer", h, 3.5, capb))
        for kind, h, B, capb in jobs:
            p, a = (alloc_type if kind == "type" else alloc_layer)(D, h, B, capb)
            cfg = R.full(a) if kind == "type" else a
            key = f"J|{kind}|{h}|B{B}|cap{capb}"
            hid = phash(cfg); dup = [k for k, v in RES.items() if v.get("hash") == hid]
            if dup and key not in RES:
                RES[key] = dict(RES[dup[0]], pred=p, alias=dup[0]); json.dump(RES, open(out_file(ph), "w"), indent=1); continue
            rec(RES, ph, key, cfg, b=R.avg_bits(cfg), store=stored_bits(cfg), pred=p, assign=a, hash=hid)
    print("phase", ph, "done", round(time.time() - t0), "s", flush=True)
