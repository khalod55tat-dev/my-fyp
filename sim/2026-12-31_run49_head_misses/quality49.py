"""The whole head in hardware formats (9-bit x, 8-bit probes, ladder in the tiles, 512 rows per token re-read at 8 bits), as quality.py of Run 48, plus tiles flagged by the text so far.
usage: python3 quality49.py <out.json> <set> <step> <variant> ...    set = q (13 windows, hidden states of the quantised engine) | big | gen (full-precision hidden states); step = every step-th pass
variant = base:<K>:<B>:<K2> | <head>:<K>:<P>:<B>:<K2>:d<limit in logit units>[:<next|ctx|top|both><M>+<bonus in logit units>]     heads as in tables49.py
Flags are causal: 'top' uses only words that an earlier pass really read. Unread rows get the logit (probe - 4.7) for the KL, as in Run 48; the sampler never draws them.
KL to the FP model only for q. sampler TV = distance of the word distributions at T 0.7, top-k 20, top-p 0.8."""
from rules49 import *
import quality as Q8
def choose(t, K, S, P, lim, fl):
    """list of masks (passes, tiles); same rule as bsf_tilesel: bins of half a logit unit, one cut, at most P tiles"""
    g = t.groups(K); d = S.max(1, keepdims=True) - S; b = np.floor(2 * d[g].min(1)).astype(np.int64); L = min(int(round(2 * lim)), 31); out = np.zeros((len(g), t.C), bool); hist = []; w0 = -1
    if fl: kind = fl.rstrip("0123456789.+"); M, bo = fl[len(kind):].split("+"); M = int(M); bo = int(round(2 * float(bo)))
    for j, r in enumerate(g):
        w, e = t.ix[r[0]]
        if w != w0: hist, w0 = [], w
        x = b[j]
        if fl:
            f = np.zeros(t.C, bool)
            if kind in ("ctx", "both"): f[t.lab[t.seq[w][max(0, e - M):e]]] = True
            if kind == "next": f[t.lab[t.seq[w][:e]]] = True; f[t.fol(t.seq[w][e - 1:e - 1 + K], M)] = True
            if kind in ("top", "both"):
                for q in hist[-(-(-M // K)):]: f |= q
            x = np.where(f, np.maximum(x - bo, 0), x)
        h = np.bincount(np.minimum(x, 32), minlength=33); c = np.cumsum(h)[:L]; cut = max(1, int((c <= P).sum())); out[j] = x < cut; hist.append(((t.P[r] > .01).any(0)) & out[j])
    return g, out
def main(tag, st, step, var):
    E, g_ = load(); Q.W.clear(); t0 = time.time(); x_ = np.load(f"{W49}/h_{st}.npy"); x_ = x_ if st == "gen" else x_[:, 16:508].reshape(-1, H); X = (urms(x_) * g_).astype(F); XF = (urms(np.load(f"{W49}/h_fp.npy")[:, 16:508].reshape(-1, H)) * g_).astype(F) if st == "q" else None
    xi, sx = actq(X, 9); XH = (xi * sx).astype(F); TB = {}; SC = {}; q8, s = Q8.quant_uni(E.T); D = {b: dec_prefix(q8, s, b) for b in BITS}; del q8; sel = {}
    for v in var:
        p = v.split(":")
        if p[0] == "base": continue
        if p[0] not in TB: TB[p[0]] = Tab(st, p[0]); pv = np.load(f"{W49}/probe_{p[0]}.npy"); a, b = Q8.quant_uni(pv.T); z = XH @ dec_prefix(a, b, 8); SC[p[0]] = z.reshape(len(z), TB[p[0]].C, -1).max(2)
        sel[v] = choose(TB[p[0]], int(p[1]), SC[p[0]], int(p[2]), float(p[5][1:]), p[6] if len(p) > 6 else None)[1]
    any_t = next(iter(TB.values())); print("ready", round(time.time() - t0), "s", flush=True); res = {}; Ks = sorted({int(v.split(":")[1]) for v in var}); acc = {v: [] for v in var}; wi = {v: [] for v in var}
    for K in Ks:
        G_ = any_t.groups(K); pk = np.arange(len(G_)) if K > 1 else np.arange(len(G_)); pk = pk[(pk * K // 4) % step == 0]; vs = [v for v in var if int(v.split(":")[1]) == K]; nb = 128 // K
        for i in range(0, len(pk), nb):
            jj = pk[i:i + nb]; ix = G_[jj].ravel(); n = len(ix); xh = XH[ix]; z8 = xh @ D[8]; zf = X[ix] @ E.T; lf = Q8.lsm(zf); sf = Q8.sampler(zf); lm = Q8.lsm(XF[ix] @ E.T) if XF is not None else lf; l8 = Q8.lsm(z8); p8 = np.exp(l8); Zc = {}
            for v in vs:
                p = v.split(":"); base = p[0] == "base"; B, K2 = (float(p[2]), int(p[3])) if base else (float(p[3]), int(p[4]))
                if B not in Zc: bits = np.repeat(ladder_hw(np.abs(xi[ix]).astype(np.int64).reshape(-1, K, H).sum(1), B, 2 * (8 + int(np.log2(K))))[0], K, 0); Zc[B] = sum((xh * (bits == b)) @ D[b] for b in BITS)
                z = Zc[B]; nt = np.zeros(n)
                if base: cand = z; m = z.copy()
                else: lab = TB[p[0]].lab; ks = sel[v][jj]; rd = np.repeat(ks, K, 0)[:, lab]; m = np.where(rd, z, (SC[p[0]][ix] - 4.7)[:, lab]); cand = np.where(rd, z, -np.inf); nt = np.repeat(ks.sum(1), K)
                t = np.argpartition(-cand, K2, 1)[:, :K2]; ok = np.isfinite(np.take_along_axis(cand, t, 1)); e8 = np.take_along_axis(z8, t, 1); np.put_along_axis(m, t, np.where(ok, e8, np.take_along_axis(m, t, 1)), 1); zr = np.where(ok, e8, -1e9); s2 = Q8.sampler(zr); s2 = (np.take_along_axis(t, s2[0], 1), s2[1]); lq = Q8.lsm(m); pick = t[np.arange(n), zr.argmax(1)]; un = np.mean([len(np.unique(t[j:j + K][ok[j:j + K]])) for j in range(0, n, K)])
                acc[v].append(np.stack([pick != z8.argmax(1), pick != zf.argmax(1), (p8 * (l8 - lq)).sum(1), (np.exp(lf) * (lf - lq)).sum(1), (np.exp(lm) * (lm - lq)).sum(1), Q8.tv(sf, s2, V), np.full(n, un), nt])); wi[v].append(any_t.ix[ix, 0])
        for v in vs:
            a = np.concatenate(acc[v], 1); w = np.concatenate(wi[v]); r = dict(zip(("other_vs_8b", "other_vs_fp", "kl_8b", "kl_fphead", "kl_model", "tv", "rows2", "tiles"), map(float, a.mean(1)))); r.update(n=a.shape[1], other_n=int(a[0].sum()), win=[float(a[4][w == j].mean()) for j in np.unique(w)]); res[v] = r
            print(f"{st} {v:44s} n {r['n']} other word than the 8 b head {r['other_n']} ({100 * r['other_vs_8b']:.2f} %) | KL 8 b head {r['kl_8b']:.4f}, FP head {r['kl_fphead']:.4f}, FP model {r['kl_model']:.4f} | sampler TV {r['tv']:.4f} | rows {r['rows2']:.0f} tiles {r['tiles']:.0f} | {time.time() - t0:.0f} s", flush=True)
    p = f"{HERE}/{tag}"; old = json.load(open(p)) if os.path.exists(p) else {}; old.update({f"{st}|{k}": v for k, v in res.items()}); json.dump(old, open(p, "w"), indent=0)
if __name__ == "__main__": main(sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4:])
