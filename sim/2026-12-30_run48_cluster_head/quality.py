"""Quality of the LM head on held-out text: today's shared screen of all rows against the word-cluster head. Input = hidden states of the quantised engine (h_q).
One pass = K tokens; they share one list of P tiles, chosen by key(tile) = max over tokens of (probe score - that token's best probe score), and one column plan at B bits per weight.
Then the best K2 rows per token are read again at 8 bits. Probe vectors: 8 bits, no constant. Head codes: +-1 digits, one super-scale for all rows (Run 12 rule).
usage: python3 quality.py <out.json> <step> <variant> ...      base:<K>:<B>:<K2>[:mix] | <lab>:<K>:<P>:<B>:<K2>[:mix|:loc][:d<x>]        d<x> = read no tile whose best word is expected more than x (logit units) below the best word of its token; mix = 4 different texts, loc = each of 8 units picks its own P / 8 tiles; step = use every step-th group of positions
Unread rows get the logit (probe score - 4.7) for the KL only: a tile mass of about 2.3 x exp(best word). The sampler never draws them.
Reported against the full 8-bit head on the same hidden state: other top word (%), KL. sampler TV = distance between the word distributions at the model card's setting
(T 0.7, top-k 20, top-p 0.8) from the re-read rows only and from the full-precision head; tv_t1 the same at T 1 without limits. e2e KL = against the full-precision model."""
from common48 import *
from contain import probes
def quant_uni(w):
    """codes (1024, rows) with one super-scale S for all rows"""
    d, n = w.shape; s = np.abs(w.reshape(d // G, G, n)).max(1) / 128; S = s.max() / 255; st = (S * np.clip(np.ceil(s / S), 1, 255)).astype(F)[:, None]
    return np.clip(np.floor(w.reshape(d // G, G, n) / st), -128, 127).astype(np.int8).reshape(d, n), st
def fit_probe(lab, E, g, U, lam=.1):
    """least squares without a constant: tile mean + correction towards the tile's largest logit"""
    p = f"{W48}/pfit_{lab}.npy"; L = np.load(f"{W48}/lab_{lab}.npy"); o = np.argsort(L, kind="stable"); st = np.cumsum(np.bincount(L)) - np.bincount(L)
    if os.path.exists(p.replace('pfit', 'fill')): return np.load(p), o, st
    Eo = E[o]; c = np.add.reduceat(Eo, st, 0) / np.bincount(L)[:, None]; A = np.zeros((H, H)); b = np.zeros((H, len(st))); lo = np.zeros(len(st))
    for i in range(0, len(U), 512): x = U[i:i + 512]; z = x @ Eo.T; mx = np.maximum.reduceat(z, st, 1); mu = x @ c.T; r = mx - mu; lo += (mx + np.log(np.add.reduceat(np.exp(z - np.repeat(mx, np.bincount(L), 1)), st, 1) / np.bincount(L)) - mu).sum(0); A += (x.T @ x).astype(np.float64); b += (x.T @ r).astype(np.float64)
    v = (c + np.linalg.solve(A + np.eye(H) * lam * np.trace(A) / H, b).T).astype(F); np.save(p, v); np.save(p.replace('pfit', 'fill'), (lo / len(U)).astype(F)); return v, o, st
def sampler(z):
    """word probabilities at T 0.7, top-k 20, top-p 0.8; z (n, m) -> (indices (n, 20), probabilities)"""
    t = np.argpartition(-z, 20, 1)[:, :20]; v = np.take_along_axis(z, t, 1); q = np.argsort(-v, 1); t = np.take_along_axis(t, q, 1); v = np.take_along_axis(v, q, 1).astype(np.float64); p = np.exp((v - v[:, :1]) / .7); p /= p.sum(1, keepdims=True); c = np.cumsum(p, 1); p = np.where(c - p < .8, p, 0); return t, p / p.sum(1, keepdims=True)
def tv(a, b, V):
    """half the summed difference of two sparse distributions (indices, probabilities)"""
    m = a[0][:, :, None] == b[0][:, None, :]; hit = np.minimum(a[1][:, :, None], b[1][:, None, :]); return 1 - (hit * m).sum((1, 2))
def lsm(z): z = z - z.max(1, keepdims=True); return z - np.log(np.exp(z).sum(1, keepdims=True, dtype=np.float64)).astype(F)
def deal(c, N=8):
    """tiles -> 8 memory units, so that similar tiles sit in different units"""
    n = len(c); c = c / np.linalg.norm(c, axis=1, keepdims=True); left = list(range(n)); u = np.zeros(n, np.int64)
    while left: a = left[0]; s = np.argsort(-(c[left] @ c[a]))[:N]; g = [left[i] for i in s]; u[g] = np.arange(len(g)); left = [i for i in left if i not in g]
    return u
def tv1(z, zf, t):
    """T = 1, whole vocabulary: softmax of the re-read rows against the softmax of the FP head"""
    p = np.exp(zf); p = np.take_along_axis(p, t, 1).astype(np.float64); q = np.exp((z - z.max(1, keepdims=True)).astype(np.float64)); q /= q.sum(1, keepdims=True); return .5 * (np.abs(p - q).sum(1) + 1 - p.sum(1))
def main(tag, step, var):
    E, g = load(); Q.W.clear(); hq, names, _ = windows("q"); hf, _, _ = windows("fp"); t0 = time.time(); U = None; labs = sorted({v.split(":")[0] for v in var} - {"base"}); PR = {}
    for a in labs:
        if U is None and not os.path.exists(f"{W48}/fill_{a}.npy"): U = (urms(np.load(f"{W48}/h_cal.npy")[:, 4::2].reshape(-1, H)) * g).astype(F)
        v, o, st = fit_probe(a, E, g, U); q8, s = quant_uni(v.T); PR[a] = (dec_prefix(q8, s, 8), np.load(f"{W48}/lab_{a}.npy"), (np.add.reduceat(E[o], st, 0) / np.diff(np.r_[st, V])[:, None]).astype(F), np.load(f"{W48}/fill_{a}.npy"), deal(np.add.reduceat(E[o], st, 0)))
    del U; q8, s = quant_uni(E.T); D = {b: dec_prefix(q8, s, b) for b in BITS}; del q8; print("ready", round(time.time() - t0), "s", flush=True)
    T0 = np.arange(16, 508, 4); seq = np.concatenate([w * 512 + t + np.arange(4) for w in range(13) for t in T0[::step]]); mw = [[0, 3, 4, 5], [1, 9, 11, 6], [2, 10, 12, 7]]; mixi = np.concatenate([np.array(m) * 512 + t for m in mw for t in T0[::max(1, step // 2)]]); acc = {v: [] for v in var}; win = {v: [] for v in var}
    hq, hf = hq.reshape(-1, H), hf.reshape(-1, H)
    for order, vs in ((seq, [v for v in var if "mix" not in v]), (mixi, [v for v in var if "mix" in v])):
        if not vs: continue
        for i in range(0, len(order), 128):
            ix = order[i:i + 128]; x = (urms(hq[ix]) * g).astype(F); n = len(x); xi, xh = qx(x); z8 = xh @ D[8]; zf = x @ E.T; lf = lsm(zf); sf = sampler(zf); lm = lsm((urms(hf[ix]) * g).astype(F) @ E.T); l8 = lsm(z8); p8 = np.exp(l8); Zc = {}
            for v in vs:
                p = [q for q in v.split(":") if q != "mix"]; dl = None
                if p[-1][0] == "d": dl = float(p[-1][1:]); p = p[:-1]
                loc = p[-1] == "loc"; p = p[:-1] if loc else p; K = int(p[1]); B = float(p[-2]); K2 = int(p[-1])
                if (K, B) not in Zc:
                    a = np.abs(xi).astype(np.int64).reshape(-1, K, H).sum(1); bits = np.repeat(ladder_hw(a, B, 2 * (8 + int(np.log2(K))))[0], K, 0); Zc[(K, B)] = z8 if B >= 8 else sum((xh * (bits == b)) @ D[b] for b in BITS)
                z = Zc[(K, B)]; nt = 0.0
                if p[0] == "base": cand = z; m = z.copy()
                else:
                    pr, lab, cen, fil, un8 = PR[p[0]]; P = int(p[2]); sc = xh @ pr; sc = (sc - sc.max(1, keepdims=True)).reshape(-1, K, sc.shape[1]).max(1); ks = np.zeros(sc.shape, bool)
                    for un_ in (range(8) if loc else (None,)): c_ = np.arange(sc.shape[1]) if un_ is None else np.flatnonzero(un8 == un_); q_ = P if un_ is None else P // 8; ks[:, c_] = -sc[:, c_] <= np.partition(-sc[:, c_], q_ - 1, 1)[:, q_ - 1:q_]
                    if dl is not None and not loc:          # the RTL's rule: 24 distance bins up to the limit, one cut, at most P tiles
                        bn = np.minimum(np.floor(-sc * 24 / dl), 24).astype(np.int64); ks[:] = False
                        for j in range(len(bn)): c_ = np.cumsum(np.bincount(bn[j], minlength=25)[:24]); cut = max(1, int((c_ <= P).sum())); ks[j] = bn[j] < cut
                    elif dl is not None: ks &= sc >= -dl
                    rd = np.repeat(ks, K, 0)[:, lab]; m = np.where(rd, z, (xh @ pr - 4.7)[:, lab]); cand = np.where(rd, z, -np.inf); nt = np.repeat(ks.sum(1), K)
                t = np.argpartition(-cand, K2, 1)[:, :K2]; ok = np.isfinite(np.take_along_axis(cand, t, 1)); np.put_along_axis(m, t, np.where(ok, np.take_along_axis(z8, t, 1), np.take_along_axis(m, t, 1)), 1); zr = np.where(ok, np.take_along_axis(z8, t, 1), -1e9); s2 = sampler(zr); s2 = (np.take_along_axis(t, s2[0], 1), s2[1]); lq = lsm(m)
                pick = t[np.arange(n), zr.argmax(1)]; un = np.mean([len(np.unique(t[j:j + K][ok[j:j + K]])) for j in range(0, n, K)])
                acc[v].append(np.stack([pick != z8.argmax(1), pick != zf.argmax(1), (p8 * (l8 - lq)).sum(1), (np.exp(lf) * (lf - lq)).sum(1), (np.exp(lm) * (lm - lq)).sum(1), tv(sf, s2, V), tv1(zr, lf, t), np.full(n, un), np.broadcast_to(nt, n)])); win[v].append(ix // 512)
            if i % 1280 == 0: print(i, len(order), round(time.time() - t0), "s", flush=True)
    res = {}
    for v in var:
        a = np.concatenate(acc[v], 1); w = np.concatenate(win[v]); r = dict(zip(("other_word_vs_8b", "other_word_vs_fp", "kl_8b", "kl_fphead", "kl_model", "tv", "tv_t1", "rows2", "tiles"), map(float, a.mean(1)))); r.update(n=a.shape[1], other_n=int(a[0].sum()), kl_model_win={names[j]: float(a[4][w == j].mean()) for j in np.unique(w)}); res[v] = r
        print(f"{v:28s} n {r['n']} other word than the 8 b head {r['other_n']} ({100 * r['other_word_vs_8b']:.2f} %), than FP {100 * r['other_word_vs_fp']:.2f} % | KL to 8 b head {r['kl_8b']:.4f}, FP head {r['kl_fphead']:.4f}, FP model {r['kl_model']:.4f} | sampler TV {r['tv']:.4f}, T = 1 {r['tv_t1']:.4f} | rows re-read per pass {r['rows2']:.0f}, tiles {r['tiles']:.0f}", flush=True)
    p = f"{HERE}/{tag}"; old = json.load(open(p)) if os.path.exists(p) else {}; old.update(res); json.dump(old, open(p, "w"), indent=0)
if __name__ == "__main__": main(sys.argv[1], int(sys.argv[2]), sys.argv[3:])
