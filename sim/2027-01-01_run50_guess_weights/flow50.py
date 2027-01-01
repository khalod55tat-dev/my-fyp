"""Quality of real guess passes, exact replay. The 16 answers of gen.json are cut into the passes that text lookup gives (passes50.py). Every row of a
pass goes through the quantised model, wrong guesses included; a row sees the prompt, the used rows of earlier passes and the rows before it in its
own pass. KL to full precision is taken only on the rows that are used (each gives one output token).
Engine as A5: 9-bit x, read-aware codes (work/run47), hardware scales, ladder {0,2,4,6,8}, one cut per pass. New: the column score is
   a_j = sum_k (|x_jk| >> shift_k)
with one shift per row, set by the slot and the length of the text match, and a budget that depends on the same class.
LM head, norms, attention arithmetic in float, as in kl47.py."""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.path.insert(0, f"{HERE}/../2026-12-29_arch1_energy_basis")
from passes50 import GEN, passes, cls
from ebasis import *
HERE = os.path.dirname(os.path.abspath(__file__)); W47 = f"{ROOT}/work/run47"; W50 = f"{ROOT}/work/run50"; os.makedirs(W50, exist_ok=True); GR = ("qkv", "o", "gu", "down"); BW = {1: 2.6, 2: 3.1, 3: 3.3, 4: 3.4, 5: 3.5, 6: 3.55, 7: 3.6, 8: 3.6}
class Seq: pass
def build(r, K):
    """rows of one answer: prompt rows (groups of 4) and pass rows"""
    s = Seq(); p = r["prompt"]; s.np = len(p); ids, pos, pas, slot, used, cl, wid = [], [], [], [], [], [], []; full = list(p) + r["out"]
    for n, (i, d, a, L) in enumerate(passes(r, K)):
        for k, t in enumerate([r["out"][i - 1]] + d): ids.append(t); pos.append(s.np + i - 1 + k); pas.append(n); slot.append(k); used.append(k <= a); cl.append(cls(L) if d else -1); wid.append(1 + len(d))
    s.ids, s.pos, s.pas, s.slot, s.used, s.cl, s.wid = (np.array(v) for v in (ids, pos, pas, slot, used, cl, wid)); s.prompt = np.array(p); s.nr = len(ids); s.name = r["name"]; s.mode = r["mode"]
    c = np.zeros((s.nr, s.np + s.nr), bool); c[:, :s.np] = True; c[:, s.np:] = (s.used[None] & (s.pas[None] < s.pas[:, None])) | ((s.pas[None] == s.pas[:, None]) & (s.slot[None] <= s.slot[:, None])); s.mask = np.where(c, 0, -1e30).astype(F); return s
class Flow:
    """all answers of one run, rows concatenated: first every prompt, then every pass row"""
    def __init__(f, recs, K):
        f.S = [build(r, K) for r in recs]; f.K = K; a = 0; f.ps = []; f.rs = []
        for s in f.S: f.ps.append(slice(a, a + s.np)); a += s.np
        f.NP = a; a = 0
        for s in f.S: f.rs.append(slice(a, a + s.nr)); a += s.nr
        f.NR = a; cat = lambda n: np.concatenate([getattr(s, n) for s in f.S]); f.ids, f.slot, f.used, f.cl, f.wid = (cat(n) for n in ("ids", "slot", "used", "cl", "wid")); f.pids = np.concatenate([s.prompt for s in f.S])
        f.start = np.flatnonzero(f.slot == 0); f.pstart = np.concatenate([np.arange(q.start, q.stop, 4) for q in f.ps]); f.cs = Q.rope(1300)
        f.pgrp = np.zeros(f.NP, int); f.pgrp[f.pstart] = 1; f.pgrp = np.cumsum(f.pgrp) - 1; f.grp = np.cumsum(f.slot == 0) - 1; f.pB = np.array([BW[w] for w in np.bincount(f.pgrp)])
    def attn(f, l, qp, qr):
        """qkv of prompt rows (shared by all variants) and pass rows -> inputs of o for both (qr None: prompt only)"""
        W = Q.W; cos, sin = f.cs
        def spl(x, pos):
            T = len(x); q = Q.rms(x[:, :2048].reshape(T, NQ, HD), W[f"{l}.self_attn.q_norm"]).transpose(1, 0, 2)[None]; k = Q.rms(x[:, 2048:3072].reshape(T, NK, HD), W[f"{l}.self_attn.k_norm"]).transpose(1, 0, 2)[None]
            return Q._rot(q, cos[pos], sin[pos])[0], np.repeat(Q._rot(k, cos[pos], sin[pos])[0], 2, 0), np.repeat(x[:, 3072:].reshape(T, NK, HD).transpose(1, 0, 2), 2, 0)
        op, orr = np.empty((f.NP, 2048), F), (None if qr is None else np.empty((f.NR, 2048), F))
        for s, ps, rs in zip(f.S, f.ps, f.rs):
            q, k, v = spl(qp[ps], np.arange(s.np))
            def go(q, k, v, m): a = q @ k.transpose(0, 2, 1) / F(np.sqrt(HD)) + m; a = np.exp(a - a.max(-1, keepdims=True)); a /= a.sum(-1, keepdims=True); return (a @ v).transpose(1, 0, 2).reshape(-1, 2048)
            if qr is None: op[ps] = go(q, k, v, np.triu(np.full((s.np, s.np), -1e30, F), 1))
            else: q2, k2, v2 = spl(qr[rs], s.pos); orr[rs] = go(q2, np.concatenate([k, k2], 1), np.concatenate([v, v2], 1), s.mask)
        return op if qr is None else orr
def ladder_b(a, B, nb):
    """ladder_hw with one budget per row"""
    bn = logbins(a, nb); R, d = a.shape; bud = (np.asarray(B) * d).astype(np.int64) // 2; cnt = np.zeros((R, nb + 24), np.int64); np.add.at(cnt, (np.repeat(np.arange(R), d), bn.ravel()), 1); cnt[:, 0] = 0
    use = np.zeros((R, nb + 1), np.int64)
    for c in range(1, nb + 1): use[:, c] = sum(cnt[:, c + s:].sum(1) for s in STEP)
    use[:, 0] = 1 << 40; ok = use <= bud[:, None]; cut = ok.argmax(1); rel = bn - cut[:, None]; pl = sum((rel >= s).astype(np.int8) for s in STEP); left = bud - use[np.arange(R), cut]; up = np.zeros_like(rel, bool)
    for s in STEP: up |= rel == s - 1
    up &= bn > 0; up &= np.cumsum(up, 1) <= left[:, None]; return ((pl + up) * 2).astype(np.int8)
def score_rows(xi, sh, start, rule="sum"):
    """joint score per pass. sum: sum(|x| >> sh) (hardware); rms: the same after scaling each row to equal rms (power-of-two gain, kept 3 more bits); l2: sqrt(sum(x^2 4^-sh)) of rms-scaled rows (float, upper reference)"""
    a = np.abs(xi).astype(np.int64)
    if rule == "sum": return np.add.reduceat(a >> sh[:, None], start, 0), 20
    if rule == "sum+": return np.add.reduceat((a << 3) >> sh[:, None], start, 0), 26            # no bit lost by the shift
    if rule == "mx4": z = a >> sh[:, None]; s, m = np.add.reduceat(z, start, 0), np.maximum.reduceat(z, start, 0); return m + ((s - m) >> 1), 20                # largest + half of the rest (hardware)
    g = 1 / np.sqrt((a.astype(F) ** 2).mean(1)); e = np.round(np.log2(g)).astype(int); e -= e.min() - 3
    if rule == "rms": return np.add.reduceat((a << np.minimum(e, 12)[:, None]) >> sh[:, None], start, 0), 46
    z = a * (g * 64)[:, None] * 2.0 ** -sh[:, None]; return np.sqrt(np.add.reduceat(z * z, start, 0)).astype(np.int64), 40
def fetch(x, D, sh, start, grp, B, rule="sum"):
    xi, sx = actq(x, 9); a, nb = score_rows(xi, sh, start, rule); bits = ladder_b(a, B, nb)[grp]; xh = (xi * sx).astype(F); return sum((xh * (bits == b)) @ D[b] for b in BITS), bits
def codes(l, g): z = np.load(f"{W47}/code_{l}.{g}.npz"); return {b: dec_prefix(z["q"], z["s"], b) for b in BITS}
class Var:
    """shift per (class, slot), budget per (class or width)"""
    def __init__(v, name, f, S=None, B=None, rule="sum"):
        v.name, v.rule = name, rule;  S = np.zeros((5, 8), int) if S is None else np.array(S); c = f.cl; v.sh = np.where(c >= 0, S[np.maximum(c, 0), f.slot], 0)
        st = f.start; v.B = np.array([(BW[w] if B is None or f.K > 1 else B[0]) if (c[i] < 0 or B is None) else (B[c[i]] + BW[w] - BW[f.K]) for i, w in zip(st, f.wid[st])])
def run(f, VS, every=7):
    W = Q.W; hs = {v.name: W["embed"][f.ids] for v in VS}; hp = W["embed"][f.pids]; fp, fr = hp, W["embed"][f.ids]; t0 = time.time(); z0 = np.zeros(f.NP, int); td = any(v.rule == 'today' for v in VS); OLD = {}; cur = ['']
    def codes_(l, g):
        cur[0] = g; OLD.clear(); OLD.update({g: quant(W[f'{l}.{g}'])} if td else {}); return codes(l, g)
    for l in range(NL):
        n1, n2 = W[f"{l}.input_layernorm"], W[f"{l}.post_attention_layernorm"]; w = lambda g: W[f"{l}.{g}"]
        qp, qr = (urms(fp) * n1) @ w("qkv"), (urms(fr) * n1) @ w("qkv"); fp = fp + f.attn(l, qp, None) @ w("o"); fr = fr + f.attn(l, qp, qr) @ w("o"); fp = fp + silu_mul((urms(fp) * n2) @ w("gu")) @ w("down"); fr = fr + silu_mul((urms(fr) * n2) @ w("gu")) @ w("down")
        pend = {}; P = lambda x, D: fetch(x, D, z0, f.pstart, f.pgrp, f.pB)[0]; X = lambda v, x, D: gemv(x, OLD[cur[0]], 3.0, .05, 8) if v.rule == 'today' else fetch(x, D, v.sh, f.start, f.grp, v.B, v.rule)[0]
        D = codes_(l, "qkv"); qp = P(urms(hp) * n1, D); pend = {v.name: X(v, urms(hs[v.name]) * n1, D) for v in VS}; D = codes_(l, "o"); hp = hp + P(f.attn(l, qp, None), D)
        for v in VS: hs[v.name] = hs[v.name] + X(v, f.attn(l, qp, pend[v.name]), D)
        D = codes_(l, "gu"); mp = silu_mul(P(urms(hp) * n2, D)); pend = {v.name: silu_mul(X(v, urms(hs[v.name]) * n2, D)) for v in VS}; D = codes_(l, "down"); hp = hp + P(mp, D)
        for v in VS: hs[v.name] = hs[v.name] + X(v, pend[v.name], D)
        if l % every == every - 1: print("layer", l, round(time.time() - t0), "s", flush=True)
    return kls(f, fr, hs)
def kls(f, fr, hs):
    """KL and 'top word same' at every used row"""
    W = Q.W; E = W["embed"].T; k = np.flatnonzero(f.used); out = {n: [] for n in hs}
    def lp(h): z = (urms(h) * W["norm"]) @ E; z -= z.max(1, keepdims=True); return z - np.log(np.exp(z).sum(1, keepdims=True))
    for i in range(0, len(k), 128):
        j = k[i:i + 128]; A = lp(fr[j]); pa = np.exp(A); ta = A.argmax(1)
        for n, h in hs.items(): b = lp(h[j]); out[n].append(np.stack([(pa * (A - b)).sum(1), b.argmax(1) == ta]))
    return k, {n: np.concatenate(o, 1) for n, o in out.items()}
def report(f, VS, k, R):
    res = {}; st = f.start; sq = np.concatenate([np.full(s.nr, i) for i, s in enumerate(f.S)])[k]; c = f.cl[k]; sl = f.slot[k]
    for v in VS:
        kl, t1 = R[v.name]; bw = float((v.B[f.wid[st] > 1] if f.K > 1 else v.B).mean()); r = dict(kl=float(kl.mean()), top1=float(t1.mean()), bpw_guess=bw, by_answer=[float(kl[sq == i].mean()) for i in range(len(f.S))], by_class={str(q): [float(kl[c == q].mean()), int((c == q).sum())] for q in range(-1, 5) if (c == q).any()}, by_slot=[[float(kl[(c >= 0) & (sl == q)].mean()), int(((c >= 0) & (sl == q)).sum())] for q in range(f.K)]); res[v.name] = r
        print(f"{v.name:26s} b/w in guess passes {bw:.2f} | KL per output token {r['kl']:.4f} top-1 {100 * r['top1']:.1f} % | guess passes by match " + " ".join(f"{q[0]:.3f}" for n, q in r["by_class"].items() if n != "-1") + " | by slot " + " ".join(f"{q[0]:.3f}" for q in r["by_slot"]), flush=True)
    return res
