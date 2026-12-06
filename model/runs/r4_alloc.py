"""Run 4 Phase C: byte-budget allocation across matrix types (C1) and across (layer, type) (C2),
validated by joint runs on GPT-2 124M (real weights, simulated datapath). Needs results_run4.json from r4_mixed.py A and B.
Exact multiple-choice knapsack (DP) on the additive-KL model. Cost unit = 0.5 bit x 589,824 weights (one c_proj at 0.5 b)."""
import json, sys, numpy as np, itertools
import r4_mixed as R
RES = R.RES
TY = R.TYPES; SH = R.SHORT; OPTS = list(R.MENU)
UNIT = {"attn.c_attn": 3, "attn.c_proj": 1, "mlp.c_fc": 4, "mlp.c_proj": 4}          # params / 589,824
def cost(t, o): return int(round(R.BITS[o] * 2)) * UNIT[t]
def KLA(t, o): return RES[f"A|{SH[t]}|{o}"]["kl"]
def probe(l, t): return RES[f"B|{l}|{SH[t]}|S2.0"]["kl"]
def mck(items, cap):
    """items: list of lists [(cost, value, label)], minimise sum value s.t. sum cost <= cap; exactly one choice per item"""
    INF = 1e18; dp = np.full(cap + 1, INF); dp[0] = 0.0; back = []
    for opts in items:
        nd = np.full(cap + 1, INF); arg = np.full(cap + 1, -1, int)
        for k, (c, v, _) in enumerate(opts):
            if c > cap: continue
            cand = np.full(cap + 1, INF); cand[c:] = dp[:cap + 1 - c] + v
            better = cand < nd; nd[better] = cand[better]; arg[better] = k
        back.append(arg); dp = nd
    c = int(np.argmin(dp)); best = dp[c]; choice = []
    for i in range(len(items) - 1, -1, -1):
        k = back[i][c]; choice.append(k); c -= items[i][k][0]
    return best, choice[::-1]
def cap_of(B): return int(round(B * 2 * 12 * 12))           # 12 layers x 12 units per layer
def alloc_type(B):
    items = [[(12 * cost(t, o), KLA(t, o), o) for o in OPTS] for t in TY]
    pred, ch = mck(items, cap_of(B)); return pred, {t: OPTS[k] for t, k in zip(TY, ch)}
def alloc_layer(B):
    items = []; keys = []
    for l in range(12):
        for t in TY:
            s = np.array([probe(m, t) for m in range(12)]); w = probe(l, t) / s.sum()
            items.append([(cost(t, o), KLA(t, o) * w, o) for o in OPTS]); keys.append(f"{l}.{t}")
    pred, ch = mck(items, cap_of(B)); return pred, {k: OPTS[c] for k, c in zip(keys, ch)}
def pred_uniform(o): return sum(KLA(t, o) for t in TY)
if __name__ == "__main__":
    R.LPF = R.run({})
    out = {}
    for B in (2.0, 2.5, 3.0, 3.5, 4.0):
        pT, aT = alloc_type(B); pL, aL = alloc_layer(B)
        mT = R.rec(f"C|type|B{B}", R.full(aT), b=R.avg_bits(R.full(aT)), pred=pT, assign=aT)
        mL = R.rec(f"C|layer|B{B}", aL, b=R.avg_bits(aL), pred=pL, assign=aL)
        for o in ("S%.1f" % B, "N%.1f" % B):
            if o in R.MENU: R.rec(f"U|{o}", R.full({t: o for t in TY}), b=R.BITS[o], pred=pred_uniform(o))
        print(B, "type", aT, f"pred {pT:.3f}", "| layer pred", f"{pL:.3f}", flush=True)
    print("ALL C DONE", flush=True)
