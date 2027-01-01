"""How precisely must the prompt be read? Library + runner.
A prompt token gives no word; only the K and V it leaves in the cache matter for the answer. Each test text = prompt (every token but the last) + answer rows.
  prompt rows : quantised as in A5 (4 tokens per pass, 9-bit x, read-aware codes of Run 47, ladder, one cut per pass), with a budget per LAYER
  answer rows : mode "fp"  = full precision, so the KL to the full-precision model is caused by the prompt alone (small noise);
                mode "pass" = the real guess passes of Run 50 (wrong guesses included, 3.0 b/w, shifts), so the KL is the whole error of the answer
Texts: the 8 prompts of gen.json with their greedy and sampled answers (30 to 686 prompt tokens), and 8 of the 13 frozen windows (384 + 128 tokens).
Variant = name@budget@S@fill@tail
  budget : one number, or a-b = straight line from layer 0 to 27, or a/b/c/d = layers 0-6 / 7-13 / 14-20 / 21-27; "today" = today's {8,4,skip} engine, 3.0 b/w, one token per pass
  S      : from layer S on, prompt tokens only store K and V: no q rows, no o, no FFN. S = 27 is exact (nothing reads what follows). 28 = off.
  fill   : input of a layer l > S when S < 27: id = state entering layer S, ridge = linear map of it, fitted on the calibration text (fit51.py);
           ridgeq = the same map stored and read like a weight matrix (hardware codes, 9-bit input, 3.4 b/w)
  tail   : last prompt tokens that run every layer. The first pass (4 tokens, massive activations) always runs in full at 3.4 b/w.
usage: python3 prompt51.py <fp|pass> <out.json> <gen|win|all|new> <variant> ..."""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, f"{HERE}/../2027-01-01_run50_guess_weights")
from flow50 import *
from fast51 import fetch                                      # the same column choice in C (checked against flow50.fetch by fast51.py)
HERE = os.path.dirname(os.path.abspath(__file__)); W51 = f"{ROOT}/work/run51"; os.makedirs(W51, exist_ok=True); WIN = ("wiki0", "wiki1", "wiki2+", "code0", "code0+", "code1+", "tech0", "tech1+"); CUT = 384; NEW = ("wiki2", "wiki0+", "wiki1+", "wiki3+", "tech0+")      # NEW: not used for any choice of this run
SHIFT = [[0, 1, 1, 1], [0, 1, 1, 1], [0] * 4, [0] * 4, [0] * 4]; PB = {1: 2.6, 2: 2.7, 3: 2.9, 4: 3.0}          # guess passes as adopted in Run 50
class Lazy(dict):
    """weights as in qwen3np.load, but the layer matrices are converted from BF16 when they are needed (only the last two are kept): 0.7 instead of 2.4 GB"""
    def __init__(s, d):
        import json as j; p = f"{d}/model.safetensors"; f = open(p, "rb"); n = int.from_bytes(f.read(8), "little"); s.h = j.loads(f.read(n)); s.m = np.memmap(p, np.uint8, "r", offset=8 + n); s.c = {}; s["embed"] = s.t("model.embed_tokens.weight"); s["norm"] = s.t("model.norm.weight")
        for l in range(NL):
            for k in ("input_layernorm", "post_attention_layernorm", "self_attn.q_norm", "self_attn.k_norm"): s[f"{l}.{k}"] = s.t(f"model.layers.{l}.{k}.weight")
    def t(s, k): a, b = s.h[k]["data_offsets"]; return np.ascontiguousarray((np.frombuffer(s.m[a:b], np.uint16).astype(np.uint32) << 16).view(F).reshape(s.h[k]["shape"]))
    def __missing__(s, k):
        if k not in s.c:
            l, g = k.split("."); q = {"qkv": ("self_attn.q_proj", "self_attn.k_proj", "self_attn.v_proj"), "o": ("self_attn.o_proj",), "gu": ("mlp.gate_proj", "mlp.up_proj"), "down": ("mlp.down_proj",)}[g]
            if len(s.c) > 3: s.c.pop(next(iter(s.c)))
            s.c[k] = np.ascontiguousarray(np.concatenate([s.t(f"model.layers.{l}.{n}.weight") for n in q]).T)
        return s.c[k]
def load(): Q.W = Lazy(f"{ROOT}/models/qwen3-0.6b"); Q.CFG.update(json.load(open(f"{ROOT}/models/qwen3-0.6b/config.json")))
class T: pass
def block(np_, ids, pos, pas, slot, used, cl, wid, name):
    b = T(); b.ids, b.pos, b.pas, b.slot, b.used, b.cl, b.wid = (np.array(v) for v in (ids, pos, pas, slot, used, cl, wid)); b.nr = len(ids); b.name = name; c = np.zeros((b.nr, np_ + b.nr), bool); c[:, :np_] = True
    c[:, np_:] = (b.used[None] & (b.pas[None] < b.pas[:, None])) | ((b.pas[None] == b.pas[:, None]) & (b.slot[None] <= b.slot[:, None])); b.mask = np.where(c, 0, -1e30).astype(F); return b
def plain(np_, toks, name): n = len(toks); return block(np_, toks, np_ + np.arange(n), np.arange(n), np.zeros(n, int), np.ones(n, bool), -np.ones(n, int), np.ones(n, int), name)
def guessed(np_, last, r):
    """last prompt token alone, then the passes of text lookup"""
    ids, pos, pas, slot, used, cl, wid = [last], [np_], [0], [0], [True], [-1], [1]
    for n, (i, d, a, L) in enumerate(passes(r, 4)):
        for k, t in enumerate([r["out"][i - 1]] + d): ids.append(t); pos.append(np_ + i + k); pas.append(n + 1); slot.append(k); used.append(k <= a); cl.append(cls(L) if d else -1); wid.append(1 + len(d))
    return block(np_, ids, pos, pas, slot, used, cl, wid, f"{r['name']}|{r['mode'][0]}")
class Set_:
    def __init__(f, which, mode):
        f.P, f.B = [], []                                                # prompts; answer blocks (prompt index, block)
        if which in ("gen", "all"):
            for n in dict.fromkeys(r["name"] for r in GEN):
                rs = [r for r in GEN if r["name"] == n]; p = rs[0]["prompt"]; assert all(r["prompt"] == p for r in rs); i = len(f.P); f.P.append(np.array(p[:-1]))
                for r in rs: f.B.append((i, plain(len(p) - 1, [p[-1]] + r["out"][:-1], f"{n}|{r['mode'][0]}") if mode == "fp" else guessed(len(p) - 1, p[-1], r)))
        if which in ("win", "all", "new"):
            z = json.load(open(f"{HERE}/../2026-12-31_run49_head_misses/ev13_ids.json"))
            for n in (NEW if which == "new" else WIN): t = z["ids"][z["names"].index(n)]; f.P.append(np.array(t[:CUT])); f.B.append((len(f.P) - 1, plain(CUT, t[CUT:], n)))
        if which == "none": import first51; first51.build(f)
        a = 0; f.ps = []
        for p in f.P: f.ps.append(slice(a, a + len(p))); a += len(p)
        f.NP = a; a = 0; f.rs = []
        for _, b in f.B: f.rs.append(slice(a, a + b.nr)); a += b.nr
        f.NR = a; f.pids = np.concatenate(f.P); cat = lambda n: np.concatenate([getattr(b, n) for _, b in f.B]); f.ids, f.slot, f.used, f.cl, f.wid = (cat(n) for n in ("ids", "slot", "used", "cl", "wid")); f.seq = np.concatenate([np.full(b.nr, i) for i, (_, b) in enumerate(f.B)])
        f.ppos = np.concatenate([np.arange(len(p)) for p in f.P]); f.pend = np.concatenate([len(p) - np.arange(len(p)) for p in f.P]); f.pstart = np.flatnonzero(f.ppos % 4 == 0); f.pgrp = np.cumsum(f.ppos % 4 == 0) - 1; f.pw = np.bincount(f.pgrp); f.first = f.ppos < 4
        f.start = np.flatnonzero(f.slot == 0); f.grp = np.cumsum(f.slot == 0) - 1; f.sh = np.where(f.cl >= 0, np.array(SHIFT)[np.maximum(f.cl, 0), f.slot], 0); f.aB = np.array([PB[w] for w in f.wid[f.start]]); f.cs = Q.rope(1300)
    def kv(f, l, x, pos):
        """K and V of one sequence (rows x: 1 024 k outputs, 1 024 v outputs)"""
        W = Q.W; n = len(x); cos, sin = f.cs; k = Q.rms(x[:, :1024].reshape(n, NK, HD), W[f"{l}.self_attn.k_norm"]).transpose(1, 0, 2); return np.repeat(Q._rot(k[None], cos[pos], sin[pos])[0], 2, 0), np.repeat(x[:, 1024:].reshape(n, NK, HD).transpose(1, 0, 2), 2, 0)
    def qq(f, l, x, pos): n = len(x); cos, sin = f.cs; return Q._rot(Q.rms(x.reshape(n, NQ, HD), Q.W[f"{l}.self_attn.q_norm"]).transpose(1, 0, 2)[None], cos[pos], sin[pos])[0]
    def attn(f, l, qp, qr, prompt=True):
        """qp, qr: qkv outputs of prompt and answer rows -> inputs of o"""
        def go(q, k, v, m): a = q @ k.transpose(0, 2, 1) / F(np.sqrt(HD)) + m; a = np.exp(a - a.max(-1, keepdims=True)); a /= a.sum(-1, keepdims=True); return (a @ v).transpose(1, 0, 2).reshape(-1, 2048)
        op, orr = np.zeros((f.NP, 2048), F), np.empty((f.NR, 2048), F); KV = []
        for p, s in zip(f.P, f.ps):
            n = len(p); pos = np.arange(n); k, v = f.kv(l, qp[s][:, 2048:], pos); KV.append((k, v))
            if prompt: op[s] = go(f.qq(l, qp[s][:, :2048], pos), k, v, np.triu(np.full((n, n), -1e30, F), 1))
        for (i, b), s in zip(f.B, f.rs): k2, v2 = f.kv(l, qr[s][:, 2048:], b.pos); k, v = KV[i]; orr[s] = go(f.qq(l, qr[s][:, :2048], b.pos), np.concatenate([k, k2], 1), np.concatenate([v, v2], 1), b.mask)
        return op, orr
class V_:
    def __init__(v, spec, f):
        p = spec.split("@"); p += ["28", "id", "0"][len(p) - 2:]; v.spec, v.name, v.today, v.S, v.fill, tail = spec, p[0], p[1] == "today", int(p[2]), p[3], int(p[4])
        b = [0.0] if v.today else [float(c) for c in p[1].replace("/", "-").split("-")]; v.B = np.linspace(b[0], b[1], NL) if "-" in p[1] and len(b) == 2 else np.repeat(b, NL // len(b)); v.full = f.first | (f.pend <= tail); v.full = np.maximum.reduceat(v.full, f.pstart)[f.pgrp]
    def key(v, l): return (v.today, tuple(v.B[:l]), v.S if v.S < l else 99, v.fill if v.S < min(l, 27) else "", tuple(v.full) if v.S < l else "")      # variants with the same key share everything up to the input of layer l
def fsel(f, x, D, B, sel):
    """the passes marked in sel; the other rows give 0 (they are not computed in hardware either)"""
    if sel.all(): return fetch(x, D, np.zeros(f.NP, int), f.pstart, f.pgrp, B)[0]
    k = sel[f.pgrp]; out = np.zeros((f.NP, next(iter(D.values())).shape[1]), F); g = np.cumsum(sel) - 1; gk = g[f.pgrp[k]]; out[k] = fetch(x[k], D, np.zeros(int(k.sum()), int), np.flatnonzero(f.ppos[k] % 4 == 0), gk, B[sel])[0]; return out
def fq(x, D, sh, start, grp, B): return fetch(x, D, sh, start, grp, B)[0]
def run(f, VS, mode, every=7):
    W = Q.W; t0 = time.time(); ep, er = W["embed"][f.pids], W["embed"][f.ids]; fp, fr = ep, er; z0 = np.zeros(f.NP, int); st = {(): (ep, er)}; of = {v.name: () for v in VS}; hS = {}; maps = {}
    td = any(v.today for v in VS)
    for l in range(NL):
        w = lambda g: W[f"{l}.{g}"]; n1, n2 = w("input_layernorm"), w("post_attention_layernorm"); new = {}; G_ = {}
        for v in VS: G_.setdefault((of[v.name], v.key(l + 1)), []).append(v)                # groups of identical work in this layer
        D = codes(l, "qkv"); J = []
        o4 = quant(w("qkv")) if td else None; ans = (lambda x, D: fq(x, D, f.sh, f.start, f.grp, f.aB)) if mode == "pass" else None
        aq = {}                                                                                # answer qkv per input state
        for (kin, kout), vs in G_.items():
            v = vs[0]; hp, hr = st[kin]; B = np.where(v.full[f.pstart], max(3.4, v.B[l]), v.B[l]) * np.array([BW[i] for i in f.pw]) / BW[4]; sel = (v.full[f.pstart] if l >= v.S else np.ones(len(f.pstart), bool)); lite = l >= v.S
            if kin not in aq: x = urms(hr) * n1; aq[kin] = ans(x, D) if ans else x @ w("qkv")
            hin = hp
            if lite and l > v.S and v.S < 27:
                sk = ~v.full; hin = hp.copy(); h0 = hS[v.S, v.name]
                if v.fill == "id": hin[sk] = h0[sk]
                elif v.fill == "ridge": hin[sk] = h0[sk] + h0[sk] @ ridge(v.S, l)[0] + ridge(v.S, l)[1]
                else: hin[sk] = (h0 + fq(h0, mapq(v.S, l), z0, f.pstart, f.pgrp, 3.4) + ridge(v.S, l)[1])[sk]      # "ridgeq": the map as a weight matrix of the engine, hardware format, 3.4 b/w
            if l == v.S:
                for u in vs: hS[v.S, u.name] = hp
            xp = urms(hin) * n1; qp = gemv(xp, o4, 3.0, .05, 8) if v.today else fq(xp, D, z0, f.pstart, f.pgrp, B); J.append((kin, kout, vs, v, hp, hr, B, sel, qp))
        del D, o4; J2 = []; D = codes(l, "o"); o4 = quant(w("o")) if td else None
        for kin, kout, vs, v, hp, hr, B, sel, qp in J:
            op, orr = f.attn(l, qp, aq[kin], prompt=l < NL - 1); hr2 = hr + (ans(orr, D) if ans else orr @ w("o"))
            if l < NL - 1: hp2 = hp + (gemv(op, o4, 3.0, .05, 8) if v.today else fsel(f, op, D, B, sel))
            else: hp2 = hp
            J2.append((kout, vs, v, hp, hp2, hr2, B, sel))
        del D, J; D = codes(l, "gu"); o4 = quant(w("gu")) if td else None; J3 = []
        for kout, vs, v, hp, hp2, hr2, B, sel in J2:
            x = urms(hr2) * n2; mr = silu_mul(ans(x, D) if ans else x @ w("gu")); mp = None
            if l < NL - 1: x = urms(hp2) * n2; mp = silu_mul(gemv(x, o4, 3.0, .05, 8) if v.today else fsel(f, x, D, B, sel))
            J3.append((kout, vs, v, hp, hp2, hr2, B, sel, mp, mr))
        del D, J2; D = codes(l, "down"); o4 = quant(w("down")) if td else None; st2 = {}
        for kout, vs, v, hp, hp2, hr2, B, sel, mp, mr in J3:
            hr3 = hr2 + (ans(mr, D) if ans else mr @ w("down")); hp3 = hp2
            if l < NL - 1: hp3 = hp2 + (gemv(mp, o4, 3.0, .05, 8) if v.today else fsel(f, mp, D, B, sel))
            kk = (len(st2),); st2[kk] = (hp3, hr3)
            for u in vs: new[u.name] = kk
        of, st = new, st2; del J3, D
        q1, q2 = (urms(fp) * n1) @ w("qkv"), (urms(fr) * n1) @ w("qkv"); op, orr = f.attn(l, q1, q2); fp = fp + op @ w("o"); fr = fr + orr @ w("o"); fp = fp + silu_mul((urms(fp) * n2) @ w("gu")) @ w("down"); fr = fr + silu_mul((urms(fr) * n2) @ w("gu")) @ w("down")
        if l % every == every - 1: print("layer", l, len(G_), "branches", round(time.time() - t0), "s", flush=True)
    return kls(f, fr, {v.name: st[of[v.name]][1] for v in VS})
_r = {}
def ridge(S, l):
    if S not in _r: z = np.load(f"{W51}/ridge_{S}.npz"); _r[S] = {k: z[k] for k in z.files}
    return _r[S][f"A{l}"], _r[S][f"b{l}"]
def mapq(S, l): q = quant_prefix_hw(ridge(S, l)[0]); return {b: dec_prefix(*q, b) for b in BITS}
if __name__ == "__main__":
    mode, out, which = sys.argv[1:4]; load(); f = Set_(which, mode); VS = [V_(s, f) for s in sys.argv[4:]]; print(mode, which, "prompt rows", f.NP, "answer rows", f.NR, "used", int(f.used.sum()), flush=True)
    k, R = run(f, VS, mode); sq = f.seq[k]; names = [b.name for _, b in f.B]; np.savez(f"{W51}/{out[:-5]}{os.environ.get('TAG', '')}.npz", k=k, seq=sq, names=np.array(names), **{n: v for n, v in R.items()}); p = f"{HERE}/{out}"; o = json.load(open(p)) if os.path.exists(p) else {}
    gen = np.array(["|" in n for n in names])[sq]
    for v in VS:
        kl, t1 = R[v.name]; r = dict(spec=v.spec, gen=float(kl[gen].mean()) if gen.any() else None, win=float(kl[~gen].mean()) if (~gen).any() else None, changed=int((t1 == 0).sum()), n=len(kl), by_text={n: float(kl[sq == i].mean()) for i, n in enumerate(names)}); o[v.name] = r
        print(f"{v.name:14s} KL answers {r['gen'] or 0:.5f} windows {r['win'] or 0:.5f} changed words {r['changed']} / {r['n']} |", " ".join(f"{n} {q:.3f}" for n, q in r["by_text"].items()), flush=True)
    json.dump(o, open(p, "w"), indent=0)
