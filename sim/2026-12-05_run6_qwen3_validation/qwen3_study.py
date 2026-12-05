"""Run 6: first BitSieve validation on a modern SwiGLU model (Qwen3-0.6B, real weights, simulated datapath).

Set-up (same rules as the GPT-2 runs, Day 1 - Run 5):
  * every linear layer of the 28 blocks goes through the BitSieve model; input groups are stacked as in A3 §5
    (qkv 1024->4096, o 2048->1024, gate;up 1024->6144, down 3072->1024), one budget / plan per group;
  * INT8 per-token symmetric activations, G = 128 weight groups, INT4 sign-magnitude t in [-7,7] (A3 §4),
    nested residual r in [-8,7] (W8 = s*(t + r/16));
  * column choice = hardware Ckt-1 scan (15 log-bins, top-down, boundary-bin admit in column order);
  * LM head (tied embedding) kept FP, as in the GPT-2 runs (the LM-head study is a separate item).
Text: wiki = 8 x 128-token windows of WikiText-2 raw test (first ~131 KB, see README), split H0 = 0-3, H1 = 4-7;
      code = 4 x 128-token windows of numpy Python source (domain-shift set). Positions 16..126 are scored.
Metrics per sequence: KL(P_fp || P_cfg), top-1 agreement with FP, NLL of the real next token (-> PPL).

Phases:  U  uniform formats on all groups (+ A8 = FP weights / INT8 activations, selectors topk / WINA)
         A  isolated menu: one group type (all 28 layers) at option o, everything else FP
         J  per-type allocation (2-D exact multiple-choice knapsack on the additive KL model, fitted on wiki-H0),
            validated jointly and scored on wiki-H1 (held-out) and code (domain shift)
usage: python3 qwen3_study.py U A J   (phases run in order, one FP reference)
"""
import sys, os, time, json, numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "../.."))
sys.path.insert(0, f"{ROOT}/model"); import qwen3np as Q
G = 128; SKIP = 16; BS = 2          # BS = 2 keeps the process under the 6 GB memory limit of the sandbox
GROUPS = Q.GROUPS
UNIT = {"qkv": 4, "o": 2, "gu": 6, "down": 3}            # params per layer / 2^20
MENU = {"S2.0": ("T4S", 2.0, None), "S2.5": ("T4S", 2.5, None), "S3.0": ("T4S", 3.0, None), "S3.5": ("T4S", 3.5, None),
        "N3.0": ("N84", 3.0, 0.05), "N3.5": ("N84", 3.5, 0.1), "N4.0": ("N84", 4.0, 0.15), "N5.0": ("N84", 5.0, 0.3),
        "I4": ("int4", 4.0, None), "I8": ("int8", 8.0, None), "A8": ("a8", 16.0, None),
        "T42_3.0": ("T42", 3.0, 0.5), "TOPK2.0": ("T4S_topk", 2.0, None), "WINA2.0": ("T4S_wina", 2.0, None)}
STORE = {k: (8 if v[0] in ("N84", "int8") else 16 if v[0] == "a8" else 4) for k, v in MENU.items()}
QC = {}; STATS = {}
def quant(name, w):
    if name in QC: return QC[name]
    din, dout = w.shape; wg = w.reshape(din // G, G, dout)
    s = np.abs(wg).max(1, keepdims=True) / 7.0; s[s == 0] = 1e-8
    t = np.clip(np.round(wg / s), -7, 7)
    r = np.clip(np.round((wg - s * t) / (s / 16)), -8, 7)
    QC[name] = (s.astype(np.float32), t.astype(np.int8), r.astype(np.int8), np.linalg.norm(w, axis=1)); return QC[name]
def deq(name, w, nested):
    s, t, r, _ = quant(name, w); din, dout = w.shape
    W4 = (s * t).reshape(din, dout)
    if not nested: return W4
    return W4, (s * (t + r / 16.0)).reshape(din, dout)
def actq(x):
    sx = np.abs(x).max(1, keepdims=True) / 127.0; sx[sx == 0] = 1e-8
    return np.clip(np.round(x / sx), -127, 127), sx
def bins(v):
    e = np.floor(np.log2(np.maximum(v, 1))).astype(np.int64)
    m = np.where(e == 0, 1, (v.astype(np.int64) >> np.maximum(e - 1, 0)) & 1)
    return np.where(v == 0, 0, 2 * e + m)
def scan(bn, Ns, nb=15):
    """hardware-exact Ckt-1 scan (identical to bitsieve_accuracy.budget_masks_hw)"""
    R, d = bn.shape
    cnt = np.zeros((R, nb), np.int64); np.add.at(cnt, (np.repeat(np.arange(R), d), bn.ravel()), 1)
    cd = np.cumsum(cnt[:, ::-1], 1); out = []
    for N in Ns:
        kf = (cd <= N).sum(1); b = nb - kf
        cum = np.where(kf > 0, cd[np.arange(R), np.maximum(kf - 1, 0)], 0); r = N - cum
        eq = bn == (b - 1)[:, None]; rank = np.cumsum(eq, 1)
        out.append((bn >= b[:, None]) | (eq & (rank <= r[:, None])))
    return out
def topk_mask(score, N):
    R, d = score.shape; o = np.argsort(-score, 1, kind="stable"); m = np.zeros((R, d), bool)
    m[np.arange(R)[:, None], o[:, :N]] = True; return m
def apply(x, w, name, opt):
    if opt == "FP": return x @ w
    tset, B, r = MENU[opt]; xq, sx = actq(x); xh = (xq * sx).astype(np.float32)
    if tset == "a8": return xh @ w
    if tset == "int4": return xh @ deq(name, w, False)
    if tset == "int8": return xh @ deq(name, w, True)[1]
    d = x.shape[1]; v = np.abs(xq)
    if tset in ("T4S", "T4S_topk", "T4S_wina"):
        N = int(round(B / 4 * d))
        if tset == "T4S": (m,) = scan(bins(v), (N,))
        elif tset == "T4S_topk": m = topk_mask(v, N)
        else: m = topk_mask(v * quant(name, w)[3][None], N)      # WINA: |x_j| * ||W_j||
        st = STATS.setdefault(name.split(".")[1], [0, 0]); st[0] += int((v == 0).sum()); st[1] += v.size
        return (xh * m) @ deq(name, w, False)
    if tset == "T42":                                            # {4,2,skip}: hi = 4 b, lo = P0 only {0, +-5.5}
        f = B / (2 + 2 * r); mh, mt = scan(bins(v), (int(round(r * f * d)), int(round(f * d))))
        s, t, _, _ = quant(name, w); din, dout = w.shape
        W2 = (s * np.sign(t) * np.where(np.abs(t) >= 4, 5.5, 0.0)).reshape(din, dout).astype(np.float32)
        return (xh * mh) @ deq(name, w, False) + (xh * (mt & ~mh)) @ W2
    f = B / (4 + 4 * r); mh, mt = scan(bins(v), (int(round(r * f * d)), int(round(f * d))))   # nested {8,4,skip}
    W4, W8 = deq(name, w, True)
    return (xh * mh) @ W8 + (xh * (mt & ~mh)) @ W4
def make_linear(cfg):
    return lambda x, w, name: apply(x, w, name, cfg.get(name, "FP"))
def full(assign): return {f"{l}.{g}": o for l in range(Q.CFG["num_hidden_layers"]) for g, o in assign.items()}
SETS = {"h0": slice(0, 4), "h1": slice(4, 8), "wiki": slice(0, 8), "code": slice(8, 12)}
SEQ = None; LPF = None
def forward_lp(cfg):
    """yields log-probs (scored positions) batch by batch, fp16 for the reference"""
    lin = make_linear(cfg)
    for i in range(0, len(SEQ), BS):
        h = Q.hidden(SEQ[i:i + BS], lin)[:, SKIP:-1]
        yield i, Q.logsoftmax(h @ Q.W["embed"].T)
def build_ref():
    global LPF
    LPF = np.zeros((len(SEQ), 128 - SKIP - 1, Q.W["embed"].shape[0]), np.float16)
    nll = np.zeros(len(SEQ))
    for i, lp in forward_lp({}):
        LPF[i:i + BS] = lp; nll[i:i + BS] = -np.take_along_axis(lp, SEQ[i:i + BS, SKIP + 1:, None], -1)[..., 0].mean(-1)
    return nll
def metrics(cfg):
    kl = np.zeros(len(SEQ)); t1 = np.zeros(len(SEQ)); nll = np.zeros(len(SEQ))
    for i, lp in forward_lp(cfg):
        pf = LPF[i:i + BS].astype(np.float32)
        t1[i:i + BS] = (lp.argmax(-1) == pf.argmax(-1)).mean(-1)
        nll[i:i + BS] = -np.take_along_axis(lp, SEQ[i:i + BS, SKIP + 1:, None], -1)[..., 0].mean(-1)
        np.subtract(pf, lp, out=lp); np.exp(pf, out=pf); np.multiply(pf, lp, out=lp)     # in place: P * (log P - log Q)
        kl[i:i + BS] = lp.sum(-1).mean(-1); del pf, lp
    m = {}
    for k, s in SETS.items():
        m[f"kl_{k}"] = float(kl[s].mean()); m[f"top1_{k}"] = float(t1[s].mean()); m[f"ppl_{k}"] = float(np.exp(nll[s].mean()))
    return m
def fetch_bits(cfg):
    tot = sum(UNIT.values()) * Q.CFG["num_hidden_layers"]
    return sum(UNIT[k.split(".")[1]] * (MENU[o][1] if o != "FP" else 16) for k, o in cfg.items()) / tot
def stored_bits(cfg):
    tot = sum(UNIT.values()) * Q.CFG["num_hidden_layers"]
    return sum(UNIT[k.split(".")[1]] * (STORE[o] if o != "FP" else 16) for k, o in cfg.items()) / tot
OUT = "results_run6.json"
RES = json.load(open(OUT)) if os.path.exists(OUT) else {}
def rec(key, cfg, **extra):
    if key in RES: return RES[key]
    STATS.clear(); t = time.time(); m = metrics(cfg); m.update(extra); m["sec"] = round(time.time() - t, 1)
    if STATS: m["zero_frac"] = {k: round(v[0] / v[1], 4) for k, v in STATS.items()}
    RES[key] = m; json.dump(RES, open(OUT, "w"), indent=1)
    print(f"{key:34s} KL h0={m['kl_h0']:.4f} h1={m['kl_h1']:.4f} code={m['kl_code']:.4f} top1w={m['top1_wiki']*100:5.1f}% "
          f"pplw={m['ppl_wiki']:.2f} pplc={m['ppl_code']:.2f} {m['sec']}s", flush=True); return m
# ---------- allocation: exact 2-D multiple-choice knapsack (same solver as Run 5) ----------
AOPTS = ["S2.0", "S3.0", "N3.0", "N4.0", "I4"]   # isolated menu (reduced to fit the run time)
def mck2(items, cap, fcap):
    INF = 1e18; dp = np.full((cap + 1, fcap + 1), INF); dp[0, 0] = 0.0; back = []
    for opts in items:
        nd = np.full_like(dp, INF); arg = np.full(dp.shape, -1, np.int16)
        for k, (c, f, v) in enumerate(opts):
            if c > cap or f > fcap: continue
            cand = np.full_like(dp, INF); cand[c:, f:] = dp[:cap + 1 - c, :fcap + 1 - f] + v
            b = cand < nd; nd[b] = cand[b]; arg[b] = k
        back.append(arg); dp = nd
    i, j = np.unravel_index(np.argmin(dp), dp.shape); best = dp[i, j]; ch = []
    for n in range(len(items) - 1, -1, -1):
        k = back[n][i, j]; ch.append(int(k)); i -= items[n][k][0]; j -= items[n][k][1]
    return float(best), ch[::-1]
def alloc_type(D, fit, B, capb=8.0):
    items = [[(int(round(MENU[o][1] * 2)) * UNIT[g], (STORE[o] // 4) * UNIT[g], D[f"A|{g}|{o}"][f"kl_{fit}"]) for o in AOPTS] for g in GROUPS]
    tot = sum(UNIT.values())
    p, ch = mck2(items, int(round(B * 2 * tot)), int(capb / 4 * tot + 1e-9)); return p, {g: AOPTS[k] for g, k in zip(GROUPS, ch)}
if __name__ == "__main__":
    phases = sys.argv[1:]
    Q.load(f"{ROOT}/models/qwen3-0.6b"); D = np.load(f"{ROOT}/work/data/run6_seqs.npz")
    SEQ = np.concatenate([D["wiki"][:8], D["code"][:4]]).astype(np.int64)
    t0 = time.time(); nll = build_ref()
    RES["FP"] = {f"ppl_{k}": float(np.exp(nll[s].mean())) for k, s in SETS.items()}; json.dump(RES, open(OUT, "w"), indent=1)
    print("fp ref", round(time.time() - t0, 1), "s", RES["FP"], flush=True)
    for ph in phases:
     if ph == "U":
        for o in ("I4", "S2.0", "S3.0", "N3.0", "N4.0", "S2.5", "N3.5", "S3.5", "A8", "TOPK2.0", "WINA2.0", "T42_3.0"):
            rec(f"U|{o}", full({g: o for g in GROUPS}), b=MENU[o][1], store=STORE[o])
     if ph == "A":
        for o in ("S2.0", "N3.0", "N4.0", "I4", "S3.0"):
            for g in GROUPS: rec(f"A|{g}|{o}", full({g: o}), b=MENU[o][1])
     if ph == "J":
        for B, capb in ((2.5, 8.0), (3.0, 8.0), (3.5, 8.0), (3.0, 5.0)):
            p, a = alloc_type(RES, "h0", B, capb); cfg = full(a)
            key = f"J|type|h0|B{B}|cap{capb}|" + ",".join(f"{g}:{a[g]}" for g in GROUPS)
            rec(key, cfg, b=fetch_bits(cfg), store=stored_bits(cfg), pred=p, assign=a)
     print("phase", ph, "done", round(time.time() - t0), "s", flush=True)
