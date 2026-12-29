"""KL to the FP model on held-out text, layer by layer for many variants at once. The LM head, norms, RoPE, softmax and SiLU stay FP.
usage: python3 kl_eval.py <out.json> <variant> ...      variant = kind:rule:B[:shift][:x]   (see VAR below)"""
from ebasis import *
def parse(v):
    p = v.split(":"); return dict(name=v, kind=p[0], rule=p[1], B=float(p[2]) if len(p) > 2 else 0, sh="mu" in p, x=next((q for q in p if q in ("x8", "x9", "x10", "x12", "xt")), "x8"), g=dict(q.split("=") for q in p if "=" in q))
def fetch(x, mu, wt, v, k, stat):
    """"mix": the K tokens that share a fetch come from K different texts (parallel users): regroup, run, put back"""
    if v.get("mix"):
        n = v["mix"]; T = len(x) // n; i = np.arange(len(x)).reshape(n, T).T.ravel(); y = np.empty((len(x), wt["D"][2].shape[1]), F); y[i] = fetch(x[i], mu, wt, dict(v, mix=0), k, stat); return y
    return fetch1(x, mu, wt, v, k, stat)
def fetch1(x, mu, wt, v, k, stat):
    """one steered GEMV. wt: dict fp, old (w4, w8), D (prefix tables)"""
    B = float(v["g"].get(k, v["B"])); y0 = 0
    if v["sh"]: y0 = (mu @ wt["fp"])[None]; x = x - mu
    if v["rule"] == "fp": return x @ wt["fp"] + y0
    if v["rule"] == "I4": xi, sx = actq(x, 8); return (xi * sx).astype(F) @ wt["old"][0]
    K = int(v["g"].get("K", 1))
    if v["rule"] == "old" and K > 1:                    # today's top-N rule on the largest code of the K tokens
        xi, sx = actq(x, 8); xh = (xi * sx).astype(F); g = np.abs(xi).reshape(-1, K, x.shape[1]).max(1); d = x.shape[1]; f = B / 4.2; bn = logbins(g, 15); r = lambda m: np.repeat(m, K, 0); mh, mt = r(scan(bn, int(round(.05 * f * d)), 15)), r(scan(bn, int(round(f * d)), 15))
        return (xh * mh) @ wt["old"][1] + (xh * (mt & ~mh)) @ wt["old"][0]
    if v["rule"] == "old": return gemv(x, wt["old"], B, .05 if B >= 2.9 else .02, 8) + y0
    xb = 12 if v["x"] == "xt" else int(v["x"][1:]); xi, sx = actq(x, xb); a = np.abs(xi).astype(np.int64)
    if K > 1: a = a.reshape(-1, K, x.shape[1]).sum(1)          # joint score of the K tokens that share the fetch
    lg = int(np.ceil(np.log2(K))); bits, _, _ = ladder_hw(a, B, 2 * (xb - 1 + lg)); bits = np.repeat(bits, K, 0); stat.append(float(bits.mean()))
    if v["x"] == "xt": xi = tier_x(xi, bits)
    xh = (xi * sx).astype(F); return y0 + sum((xh * (bits == b)) @ wt["D"][b] for b in BITS if (bits == b).any())
def run(vs, tag, ids=None, names=None):
    W = Q.W; BS = Bases(); MU = np.load(f"{WK}/means.npz"); B, T = ids.shape; cs = Q.rope(T); h0 = W["embed"][ids].reshape(B * T, H); hs = {v["name"]: h0 for v in vs}; hs["FP"] = h0; stat = {v["name"]: [] for v in vs}; t0 = time.time()
    rt = lambda v, R: v if R is None else v @ R
    for l in range(NL):
        for kind in ["FP"] + sorted({v["kind"] for v in vs}):
            if kind == "FP":
                h = hs["FP"]; h = h + attn((urms(h) * W[f"{l}.input_layernorm"]) @ W[f"{l}.qkv"], l, B, T, cs) @ W[f"{l}.o"]; hs["FP"] = h + silu_mul((urms(h) * W[f"{l}.post_attention_layernorm"]) @ W[f"{l}.gu"]) @ W[f"{l}.down"]; continue
            mine = [v for v in vs if v["kind"] == kind]; LW = LayerW(BS, kind, l, old=any(v["rule"] in ("old", "I4") for v in mine)); wt = {}
            for k in LW.fpw:
                wt[k] = dict(fp=LW.fpw[k], old=LW.q[k] if LW.q else None)
                if any(v["rule"] == "lad" for v in mine): q8, s = (quant_prefix_hw if any("hw" in v["name"].split(":") for v in mine) else quant_prefix)(LW.fpw[k]); wt[k]["D"] = {b: dec_prefix(q8, s, b) for b in BITS}
            raw = kind == "raw"; co = 1 if raw else np.repeat(LW.co.reshape(NK, HD), 2, 0).reshape(-1); cd = 1 if raw else LW.cd
            rv = lambda a, tr=False: a if LW.Rv is None else np.einsum("tigk,gkm->tigm", a.reshape(-1, NK, 2, HD).transpose(0, 2, 1, 3), LW.Rv, optimize=True).transpose(0, 2, 1, 3).reshape(-1, 2048)
            mu = {"qkv": rt(MU[f"{l}.qkv"], LW.R1) * LW.c1, "o": rv(MU[f"{l}.o"][None])[0] * co, "gu": rt(MU[f"{l}.gu"], LW.R2) * LW.c2, "down": MU[f"{l}.down"] * cd}
            for v in mine:
                h = hs[v["name"]]; st = stat[v["name"]]; f = lambda x, k: fetch(x.astype(F), mu[k].astype(F), wt[k], v, k, st).astype(F)
                qkv = f(LW.u1(h), "qkv")                       # v rows already carry Rv and the o gains, so attn's output is o's input
                y = f(attn(qkv, l, B, T, cs), "o"); h = h + (y if LW.R2 is None else y @ LW.R2.T)
                y = f(silu_mul(f(LW.u2(h), "gu")), "down"); hs[v["name"]] = h + (y if LW.R3 is None else y @ LW.R3.T)
            del LW, wt
        if l % 7 == 6: print(f"layer {l} {time.time() - t0:.0f} s", flush=True)
    np.savez(f"{WK}/h_{tag[:-5]}.npz", **hs); score(hs, vs, stat, tag, ids, names)
def score(hs, vs, stat, tag, ids, names):
    """softmax in blocks of 128 positions: the full table would need 1.5 GB per variant"""
    W = Q.W; B, T = ids.shape; pos = np.tile(np.arange(T), B); keep = np.flatnonzero((pos >= 16) & (pos < T - 1)); tgt = np.roll(ids.reshape(-1), -1)[keep]; win = (keep // T); res = {}; E = W["embed"].T
    def lp(h): z = (urms(h) * W["norm"]) @ E; z -= z.max(1, keepdims=True); return z - np.log(np.exp(z).sum(1, keepdims=True))
    ac = {v["name"]: [] for v in vs}; fpn = []
    for i in range(0, len(keep), 128):
        k = keep[i:i + 128]; t = tgt[i:i + 128]; P = lp(hs["FP"][k]); fpn.append(-P[np.arange(len(t)), t])
        for v in vs: ac[v["name"]].append(np.stack(kl_stats(P, lp(hs[v["name"]][k]), t)))
    fpn = np.concatenate(fpn)
    for v in vs:
        kl, t1, nl = np.concatenate(ac[v["name"]], 1); res[v["name"]] = {n: dict(kl=float(kl[win == i].mean()), top1=float(t1[win == i].mean()), nll=float(nl[win == i].mean()), fp_nll=float(fpn[win == i].mean())) for i, n in enumerate(names)}
        r = res[v["name"]]; wk = [r[n]["kl"] for n in names if n.startswith("wiki")]; r["bpw"] = float(np.mean(stat[v["name"]])) if stat.get(v["name"]) else None
        print(f"{v['name']:34s} KL wiki {np.mean(wk):.3f} " + " ".join(f"{n} {r[n]['kl']:.3f}" for n in names if not n.startswith("wiki")) + f" | top-1 wiki {100 * np.mean([r[n]['top1'] for n in names if n.startswith('wiki')]):.1f} %  ppl {np.exp(np.mean([r[n]['nll'] for n in names if n.startswith('wiki')])):.1f} (FP {np.exp(np.mean([r[n]['fp_nll'] for n in names if n.startswith('wiki')])):.1f})", flush=True)
    p = f"{HERE}/{tag}"; old = json.load(open(p)) if os.path.exists(p) else {}; old.update(res); json.dump(old, open(p, "w"), indent=1)
if __name__ == "__main__":
    Q.load(f"{ROOT}/models/qwen3-0.6b"); ev, _ = texts(); names = list(ev); mix = any("mix" in v for v in sys.argv[2:]); names = ["wiki0", "wiki2", "code0", "tech0"] if mix else names; vs = [parse(v) for v in sys.argv[2:]]; [v.update(mix=4 if "mix" in v["name"] else 0) for v in vs]; run(vs, sys.argv[1], np.stack([ev[n] for n in names]), names)
