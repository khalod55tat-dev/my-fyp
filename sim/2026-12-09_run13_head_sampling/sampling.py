"""Run 13 step 2: does the two-pass LM head (A3 §6.6) sample correctly? Real Qwen3-0.6B tied head + real h (capture.py).

Hardware head as specified after Run 12 (A3 §4, §6.6, §7.4):
  pass 1 = N3.0 screen on the engine (golden front-end tiers on the real INT8 x), head screen planes with ONE super-scale
           (uniform S), reduce output y_int; top-K tracker keeps the K largest y_int (ties -> lower row);
  pass 2 = VU recomputes the K rows at INT8 from the row-major copy (q = 16t + r, per-row S_i) -> K refined logits.
  The other 151 936 - K screen logits are NOT kept anywhere (topk_en: the reduce output is not written to DRAM).
So the sampler on the VU only has the K refined logits. This script measures what that costs for real sampling settings.

Variants of the logit vector that a sampler sees (z = logits, -inf = not available):
  FP     FP head (reference; per layer config)
  I8     full INT8 head (all rows, per-row S; software point of comparison = A3.1 head)
  M<K>   merged: screen logits outside the top-K + refined inside (software only; the hardware does NOT have the tail)
  T<K>   truncated: refined top-K only (what the KV260 hardware can sample from as specified)
  A7T<K> truncated, refined from the uniform-S column planes themselves (A7-Lite option: no row-major copy)
Samplers (Hugging Face order: temperature -> top-k -> top-p -> min-p):
  greedy | qwen3-think T0.6 k20 p0.95 (Qwen3 generation_config.json) | qwen3-nothink T0.7 k20 p0.8 | T0.7 p0.9 |
  T1 p0.95 | T1 min-p 0.1 | T1 full (pure ancestral sampling over the whole vocabulary)
E1 [meas, exact distributions]: total-variation distance TV(sampler(FP), sampler(variant)) per position; FP tail mass
   outside the hardware top-K set; FP nucleus containment.
E2 [meas, Monte-Carlo with common random numbers]: Gumbel-max sampling. A new hardware option: add per-row Gumbel noise
   g = -ln(-ln u), u from a 16-bit PRNG, scaled by T, to y_int BEFORE the tracker; the tracker then keeps the top-K of the
   perturbed screen and the VU takes argmax(refined/T + g) over those K rows = a sample from (approximately) the merged
   full-vocabulary distribution. Metric: P(sampled token != FP-head token) with the same u for every variant (an upper
   bound on TV; the I8 head gives the floor).
E3 [meas]: which rows the top-K hits (distinct 1024-row tiles / 64-row beat blocks) -> A7-Lite pass-2 read volume (ab.py).
usage (repo root): python3 sim/2026-12-09_run13_head_sampling/sampling.py FP|N3.0  -> work/run13/samp_<cfg>.pkl (+ rows)"""
import sys, os, json, time, pickle, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
sys.path.insert(0, f"{ROOT}/sim/2026-12-07_run10_lm_head"); import headlib as HL
cfgname = sys.argv[1]; NPOS = int(os.environ.get("NPOS", "768")); ND = int(os.environ.get("NDRAW", "24"))
t0 = time.time(); V, D, NG = 151936, 1024, 8; log = lambda *a: print(round(time.time() - t0), *a, flush=True)
W = HL.load_embed()
def qch(Wm, shw, f):
    """A.quantise in row chunks (keeps the float64 temporaries small); returns f(t, r) as float32"""
    out = np.empty(Wm.shape, np.float32)
    for a in range(0, len(Wm), 8192):
        tt, rr = A.quantise(Wm[a:a + 8192], shw[a:a + 8192]); out[a:a + 8192] = f(tt.astype(np.float32), rr.astype(np.float32))
    return out
s8, S, s_hw = A.hw_scales(W)
Q8 = qch(W, s_hw, lambda tt, rr: 16 * tt + rr); del s_hw                               # row-major copy, per-row S
sg = np.abs(W.reshape(V, NG, 128)).max(2) / 7.0
Su = np.float16(sg.max() / 255.0); s8u = np.clip(np.ceil(sg / np.float64(Su) - 1e-9), 1, 255).astype(np.uint8); del sg
shu = np.float64(Su) * s8u
T16u = qch(W, shu, lambda tt, rr: 16 * tt); R32u = qch(W, shu, lambda tt, rr: rr); del shu   # uniform-S column planes
Q8u = T16u + R32u
log("quant done")
d = np.load(f"{ROOT}/work/run13/h_{cfgname}.npz"); Hh = d["h"][:NPOS]; src = d["src"][:NPOS]
hfp = np.load(f"{ROOT}/work/run13/h_FP.npz")["h"][:NPOS]                                # FP-layer reference
Nh, Na = A.budgets(A.M1, 3.0, 0.05, D)
KS = (32, 128, 512); SAMP = [("greedy", None, None, None, None), ("qwen3-think", 0.6, 20, 0.95, None),
     ("qwen3-nothink", 0.7, 20, 0.8, None), ("T0.7-p0.9", 0.7, None, 0.9, None), ("T1-p0.95", 1.0, None, 0.95, None),
     ("T1-minp0.1", 1.0, None, None, 0.1), ("T1-full", 1.0, None, None, None)]
VARS = ["I8"] + [f"M{k}" for k in KS] + [f"T{k}" for k in KS] + ["A7T32", "A7T128", "SCR"]
rng = np.random.default_rng(13)

def gsum(Mx, xin, sc):
    """sum_g sc[:, g] * (Mx[:, g-cols] @ xin[g-cols]) in exact integers (float32 partial sums < 2^24)"""
    y = np.zeros((V, xin.shape[1]), np.int64)
    for g in range(NG):
        c = slice(128 * g, 128 * g + 128)
        y += sc[:, g:g + 1].astype(np.int64) * np.rint(Mx[:, c] @ xin[c].astype(np.float32)).astype(np.int64)
    return y

def dist(z, order, T, k, p, mp):
    """sampler distribution as (idx, prob); order = indices of finite z sorted by z descending (ties lower row)"""
    if T is None: return order[:1], np.ones(1)
    o = order[:k] if k else order
    zz = z[o] / T; e = np.exp(zz - zz[0]); pr = e / e.sum()
    if p is not None:
        c = np.cumsum(pr); keep = (c - pr) < p; o, pr = o[keep], pr[keep]; pr = pr / pr.sum()
    if mp is not None:
        keep = pr >= mp * pr[0]; o, pr = o[keep], pr[keep]; pr = pr / pr.sum()
    return o, pr

def tv(a, b):
    ia, pa = a; ib, pb = b
    u = np.zeros(V); u[ia] += pa; u[ib] -= pb; return 0.5 * np.abs(u).sum()

def lsm(z): z = z - z.max(); return z - np.log(np.exp(z).sum())
def srt(z): return np.lexsort((np.arange(len(z)), -z))

R = dict(tv={}, tv_vs_fplayers={}, tail={}, nucleus={}, e2={}, kl={}, per_pos=[], rows128=[], rows32=[])
BT = 32
for b0 in range(0, len(Hh), BT):
    h = Hh[b0:b0 + BT]; n = len(h)
    sx = np.abs(h).max(1) / 127.0; xi = np.clip(np.rint(h / sx[:, None]), -127, 127).astype(np.int64)
    use = np.zeros_like(xi); hi = np.zeros_like(xi)
    for i in range(n):
        fe = A.front_end(xi[i].astype(np.int8), Nh, Na, A.M1); use[i] = fe["tiers"] > 0; hi[i] = fe["tiers"] == 2
    yu = np.zeros((V, n), np.int64)
    for g in range(NG):
        c = slice(128 * g, 128 * g + 128)
        a = T16u[:, c] @ (xi[:, c] * use[:, c]).T.astype(np.float32) + R32u[:, c] @ (xi[:, c] * hi[:, c]).T.astype(np.float32)
        yu += s8u[:, g:g + 1].astype(np.int64) * np.rint(a).astype(np.int64)
    y8 = gsum(Q8, xi.T, s8); y8u = gsum(Q8u, xi.T, s8u)
    fp = (W @ h.T).astype(np.float64); fpL = (W @ hfp[b0:b0 + n].T).astype(np.float64)
    Sd = S.astype(np.float64)
    for i in range(n):
        cs = sx[i] * float(Su) / 16.0
        scr = cs * yu[:, i]; z8 = sx[i] * Sd * y8[:, i] / 16.0; z8u = cs * y8u[:, i]
        order_t = np.lexsort((np.arange(V), -yu[:, i]))[:max(KS)]          # tracker: y_int desc, ties -> lower row
        Z = {"FP": fp[:, i], "I8": z8, "SCR": scr}
        for K in KS:
            rows = order_t[:K]; m = scr.copy(); m[rows] = z8[rows]; Z[f"M{K}"] = m
            tz = np.full(V, -np.inf); tz[rows] = z8[rows]; Z[f"T{K}"] = tz
        for K in (32, 128):
            rows = order_t[:K]; tz = np.full(V, -np.inf); tz[rows] = z8u[rows]; Z[f"A7T{K}"] = tz
        OR = {}
        for k, z in Z.items():
            if k.startswith("T") or k.startswith("A7T"):
                f = np.flatnonzero(np.isfinite(z)); OR[k] = f[np.lexsort((f, -z[f]))]
            else: OR[k] = srt(z)
        zL = fpL[:, i]; oL = srt(zL)
        s_ = "wiki" if src[b0 + i] == 0 else "code"
        for sn, T, k, p, mp in SAMP:
            ref = dist(Z["FP"], OR["FP"], T, k, p, mp); refL = dist(zL, oL, T, k, p, mp)
            for v in VARS:
                dv = dist(Z[v], OR[v], T, k, p, mp)
                R["tv"].setdefault(f"{sn}|{v}", []).append(tv(ref, dv))
                if v in ("I8", "T128", "M128"): R["tv_vs_fplayers"].setdefault(f"{sn}|{v}", []).append(tv(refL, dv))
            R["tv_vs_fplayers"].setdefault(f"{sn}|FP", []).append(tv(refL, ref))
        lf = lsm(Z["FP"]); pf = np.exp(lf)
        for v in ("I8", "M32", "M128", "M512", "SCR"): R["kl"].setdefault(v, []).append(float((pf * (lf - lsm(Z[v]))).sum()))
        pp = dict(src=s_, H=float(-(pf * lf).sum()))
        for K in KS:
            rows = order_t[:K]
            for T in (1.0, 0.6):
                pT = np.exp(lsm(Z["FP"] / T)); R["tail"].setdefault(f"K{K}|T{T}", []).append(float(1 - pT[rows].sum()))
            nuc = set(OR["FP"][:int(np.searchsorted(np.cumsum(pf[OR["FP"]]), 0.95) + 1)].tolist())
            R["nucleus"].setdefault(f"K{K}", []).append(float(nuc <= set(rows.tolist())))
            pp[f"tail{K}"] = R["tail"][f"K{K}|T1.0"][-1]; pp[f"nuc95_size"] = len(nuc)
        R["per_pos"].append(pp); R["rows128"].append(order_t[:128].copy()); R["rows32"].append(order_t[:32].copy())
        # ---- E2: Gumbel-max sampling with common random numbers
        for T in (1.0, 0.7):
            for _ in range(ND):
                u = (rng.integers(0, 65536, V) + 0.5) / 65536.0; g = -np.log(-np.log(u))
                sf = int(np.argmax(Z["FP"] / T + g)); res = {"I8": int(np.argmax(z8 / T + g))}
                for K in (32, 128):
                    res[f"M{K}"] = int(np.argmax(Z[f"M{K}"] / T + g))
                    rows = order_t[:K]; res[f"T{K}"] = int(rows[np.argmax(z8[rows] / T + g[rows])])
                    pk = np.argpartition(-(scr / T + g), K)[:K]; res[f"G{K}"] = int(pk[np.argmax(z8[pk] / T + g[pk])])
                for k2, v2 in res.items(): R["e2"].setdefault(f"T{T}|{k2}", []).append(int(v2 != sf))
    log(cfgname, b0 + n, len(Hh))
R["src"] = src; R["rows128"] = np.array(R["rows128"]); R["rows32"] = np.array(R["rows32"])
R["meta"] = dict(cfg=cfgname, positions=int(len(Hh)), draws=ND, Su=float(Su), N_hi=Nh, N_any=Na, seconds=round(time.time() - t0))
pickle.dump(R, open(f"{ROOT}/work/run13/samp_{cfgname}.pkl", "wb")); log("done")
