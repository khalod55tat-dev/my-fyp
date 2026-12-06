"""Run 4: per-matrix-type and per-layer byte-budget allocation for BitSieve on GPT-2 124M
(real weights, simulated datapath, same set-up as Day 1/Day 2: 24 x 128 FP-sampled tokens, INT8 per-token
activations, groups of G=128, LM head FP, hardware Ckt-1 log-bin budget scan).

Phase A  isolated type menu : one matrix TYPE (all 12 layers) at option o, every other matrix FP  -> KL_t(o)
Phase B  per-layer probe    : one MATRIX (layer l, type t) at {4,skip} B=2, every other matrix FP -> s(l,t)
Phase C  allocation         : (C1) exhaustive per-type allocation on the additive model sum_t KL_t(o_t)
                              (C2) per-(layer,type) Lagrangian allocation with dKL(l,t,o) = KL_t(o) * s(l,t)/sum_l s(l,t)
                              then joint runs to validate predicted vs measured, and compare with uniform formats.
Option o = (tset, B, r): T4S = {4-bit, skip}; N84 = nested residual INT8 {8,4,skip}; int4 / int8 dense.
"""
import numpy as np, gpt2np, json, os, sys, time, itertools
G = 128; SKIP = 16
W = gpt2np.load(); seqs = np.load("eval_seqs.npy")
TYPES = ["attn.c_attn", "attn.c_proj", "mlp.c_fc", "mlp.c_proj"]
SHORT = {"attn.c_attn": "qkv", "attn.c_proj": "o", "mlp.c_fc": "fc", "mlp.c_proj": "down"}
PARAMS = {t: W[f"transformer.h.0.{t}.weight"].size for t in TYPES}
QC = {}
def quant(w, name):
    if name in QC: return QC[name]
    din, dout = w.shape; wg = w.reshape(din // G, G, dout)
    s4 = np.abs(wg).max(1, keepdims=True) / 7.0; s4[s4 == 0] = 1e-8
    t = np.clip(np.round(wg / s4), -7, 7); W4 = s4 * t
    r = np.clip(np.round((wg - W4) / (s4 / 16)), -8, 7); W8 = W4 + s4 / 16 * r
    f = lambda a: a.reshape(din, dout).astype(np.float32)
    QC[name] = dict(W4=f(W4), W8=f(W8)); return QC[name]
def actq(x):
    sx = np.abs(x).max(1, keepdims=True) / 127.0; sx[sx == 0] = 1e-8
    return np.clip(np.round(x / sx), -127, 127), sx
def bins(v):
    e = np.floor(np.log2(np.maximum(v, 1))).astype(np.int64)
    m = np.where(e == 0, 1, (v.astype(np.int64) >> np.maximum(e - 1, 0)) & 1)
    return np.where(v == 0, 0, 2 * e + m)
def scan(bn, Ns, nb=15):
    R, d = bn.shape
    cnt = np.zeros((R, nb), np.int64); np.add.at(cnt, (np.repeat(np.arange(R), d), bn.ravel()), 1)
    cd = np.cumsum(cnt[:, ::-1], 1); out = []
    for N in Ns:
        kf = (cd <= N).sum(1); b = nb - kf
        cum = np.where(kf > 0, cd[np.arange(R), np.maximum(kf - 1, 0)], 0); r = N - cum
        eq = bn == (b - 1)[:, None]; rank = np.cumsum(eq, 1)
        out.append((bn >= b[:, None]) | (eq & (rank <= r[:, None])))
    return out
# option menu: name -> (tset, B, r); bits = B
MENU = {"S1.5": ("T4S", 1.5, None), "S2.0": ("T4S", 2.0, None), "S2.5": ("T4S", 2.5, None), "S3.0": ("T4S", 3.0, None),
        "S3.5": ("T4S", 3.5, None), "I4": ("int4", 4.0, None), "N3.5": ("N84", 3.5, 0.1), "N4.0": ("N84", 4.0, 0.15),
        "N5.0": ("N84", 5.0, 0.3), "N6.0": ("N84", 6.0, 0.5), "I8": ("int8", 8.0, None)}
BITS = {k: v[1] for k, v in MENU.items()}
def apply(x, w, b, name, opt):
    if opt == "FP": return x @ w + b
    tset, B, r = MENU[opt]; q = quant(w, name); xq, sx = actq(x); xh = xq * sx
    if tset == "int4": return xh @ q["W4"] + b
    if tset == "int8": return xh @ q["W8"] + b
    d = x.shape[1]; bn = bins(np.abs(xq))
    if tset == "T4S":
        (m,) = scan(bn, (int(round(B / 4 * d)),)); return (xh * m) @ q["W4"] + b
    f = B / (4 + 4 * r); mh, mt = scan(bn, (int(round(r * f * d)), int(round(f * d))))
    return (xh * mh) @ q["W8"] + (xh * (mt & ~mh)) @ q["W4"] + b
def make_linear(cfg):
    """cfg: dict 'l.type' -> option (missing -> FP)"""
    def lin(x, w, b, name):
        p = name.split(".", 2)[2] if name.startswith("transformer.h.") else name     # "l.type"
        return apply(x, w, b, name, cfg.get(p, "FP"))
    return lin
# forward with an optional cached start layer (Phase B speed-up: layers before l are FP and identical)
def block(x, l, linear, n_head=12):
    B_, T, _ = x.shape; p = f"transformer.h.{l}."; ln = gpt2np.ln
    h = ln(x, W[p + "ln_1.weight"], W[p + "ln_1.bias"])
    qkv = linear(h.reshape(B_ * T, -1), W[p + "attn.c_attn.weight"], W[p + "attn.c_attn.bias"], p + "attn.c_attn").reshape(B_, T, 3, n_head, -1)
    q, k, v = [qkv[:, :, i].transpose(0, 2, 1, 3) for i in range(3)]
    mask = np.triu(np.full((T, T), -1e10, np.float32), 1)
    att = q @ k.transpose(0, 1, 3, 2) / np.sqrt(q.shape[-1]) + mask
    att = np.exp(att - att.max(-1, keepdims=True)); att /= att.sum(-1, keepdims=True)
    o = (att @ v).transpose(0, 2, 1, 3).reshape(B_ * T, -1)
    x = x + linear(o, W[p + "attn.c_proj.weight"], W[p + "attn.c_proj.bias"], p + "attn.c_proj").reshape(B_, T, -1)
    h = ln(x, W[p + "ln_2.weight"], W[p + "ln_2.bias"])
    f = gpt2np.gelu(linear(h.reshape(B_ * T, -1), W[p + "mlp.c_fc.weight"], W[p + "mlp.c_fc.bias"], p + "mlp.c_fc"))
    return x + linear(f, W[p + "mlp.c_proj.weight"], W[p + "mlp.c_proj.bias"], p + "mlp.c_proj").reshape(B_, T, -1)
def logsoftmax(z): z = z - z.max(-1, keepdims=True); return z - np.log(np.exp(z).sum(-1, keepdims=True))
def head(x): return logsoftmax(gpt2np.ln(x, W["transformer.ln_f.weight"], W["transformer.ln_f.bias"]) @ W["transformer.wte.weight"].T)
BS = 6; CACHE = {}
def run(cfg, start=0):
    lin = make_linear(cfg); out = []
    for i in range(0, len(seqs), BS):
        ids = seqs[i:i + BS]
        if start == 0: x = W["transformer.wte.weight"][ids] + W["transformer.wpe.weight"][:ids.shape[1]][None]
        else: x = CACHE[(i, start)]
        for l in range(start, 12): x = block(x, l, lin)
        out.append(head(x)[:, SKIP:-1].astype(np.float32))
    return np.concatenate(out)
def build_cache():
    for i in range(0, len(seqs), BS):
        ids = seqs[i:i + BS]; x = W["transformer.wte.weight"][ids] + W["transformer.wpe.weight"][:ids.shape[1]][None]
        for l in range(12):
            CACHE[(i, l)] = x; x = block(x, l, make_linear({}))
LPF = None; TGT = seqs[:, SKIP + 1:]
def metrics(lp):
    P = np.exp(LPF); kl = (P * (LPF - lp)).sum(-1).mean()
    return dict(kl=float(kl), top1=float((lp.argmax(-1) == LPF.argmax(-1)).mean()),
                ppl=float(np.exp(-np.take_along_axis(lp, TGT[..., None], -1).mean())))
def avg_bits(cfg):
    tot = sum(PARAMS.values()) * 12
    return sum(PARAMS[k.split(".", 1)[1]] * (BITS[o] if o != "FP" else 16) for k, o in cfg.items()) / tot
def full(assign):
    """assign: {type: opt} -> cfg for all 12 layers"""
    return {f"{l}.{t}": o for l in range(12) for t, o in assign.items()}
OUT = "results_run4.json"
RES = json.load(open(OUT)) if os.path.exists(OUT) else {}
def rec(key, cfg, start=0, **extra):
    if key in RES: return RES[key]
    t = time.time(); m = metrics(run(cfg, start)); m.update(extra); m["sec"] = round(time.time() - t, 1)
    RES[key] = m; json.dump(RES, open(OUT, "w"), indent=1)
    print(f"{key:40s} KL={m['kl']:.4f} top1={m['top1']*100:5.1f}% ppl={m['ppl']:.2f} {m['sec']}s", flush=True); return m
if __name__ == "__main__":
    phase = sys.argv[1]
    t0 = time.time(); LPF = run({}); print("fp ref", round(time.time() - t0, 1), "s", flush=True)
    if phase in ("A", "all"):
        rec("all_I4", full({t: "I4" for t in TYPES}), b=4.0)
        for opt in MENU:
            for t in TYPES:
                rec(f"A|{SHORT[t]}|{opt}", full({t: opt}), b=BITS[opt])
    if phase in ("B", "all"):
        build_cache()
        for l in range(12):
            for t in TYPES:
                rec(f"B|{l}|{SHORT[t]}|S2.0", {f"{l}.{t}": "S2.0"}, start=l)
    print("phase", phase, "done", round(time.time() - t0), "s", flush=True)
