"""Test cases for rtl/sf/bsf_head.sv from the golden model. cfg.hex, x.hex (once per job), ddr.hex (sparse, with @addresses), sel.hex (chosen tiles, rising), y.hex (their rows).
usage: python3 gen_vectors.py small | real      small -> vectors/ (not in git, run.sh makes them); real -> work/run48/vec: Qwen3-0.6B head, all 1 187 probe vectors, 6 groups of real tokens"""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../.."); sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_sf as S
hx = lambda v, n: f"{int(v) & ((1 << 4 * n) - 1):0{n}x}"; XB = 9
def beats(img): return np.concatenate([img, np.zeros(-len(img) % 16, np.uint8)]).reshape(-1, 16)[:, ::-1]
def write(out, pu, ps, get, n_cl, x, w, K, P, hs, phs, budget, limit, flags=(), bonus=0, nxt=()):
    """pu, ps: codes (C padded to whole tiles, d) and s8 of the probe matrix; get(tiles) -> codes and s8 of those tiles' rows; x (k <= K, d) codes; limit: distance limit, below 1 = quantile of the distances;
    flags (Run 49): tiles of the text's words, nxt: tiles marked for this pass only; bonus: as a share of the limit"""
    os.makedirs(out, exist_ok=True); d = x.shape[1]; k = len(x); X = np.zeros((K, d), np.int64); X[:k] = x; W = np.zeros(K, np.int64); W[:k] = w; used = np.arange(K) < k; NB = 2 * (XB + int(np.log2(K))); h = 1024 >> hs
    pimg, pl = S.pack_image(pu, ps, phs); f1 = S.front_end(X, 4 * d, NB); e1 = S.plan(f1["planes"]); yp = S.y_int(pu, ps, X, f1["planes"])[:, :n_cl]; sh, bm = S.cut_setting(limit if limit >= 1 else np.quantile(((yp.max(1, keepdims=True) - yp) * W[:, None])[used].min(0), limit)); bonus = int(round(bonus * (bm + 1))); ft, fn = np.isin(np.arange(n_cl), flags), np.isin(np.arange(n_cl), nxt); fl = ft | fn; sel = S.tile_cut(S.tile_bins(yp, W, used, sh, fl, bonus), bm, P)
    f2 = S.front_end(X, budget, NB); e2 = S.plan(f2["planes"]); u, s8 = get(sel); y = S.y_int(u, s8, X, f2["planes"]); cb = h // 4; al = lambda n: (n + 4095) // 4096 * 4096
    n0 = al(len(pimg)) ; n1 = n0 + al(n_cl * d * 2 * cb); sc = n1 + al(n_cl * d * 2 * cb); L = ["@0"] + [r.tobytes().hex() for r in beats(pimg)]; lay = dict(N0_base=n0, N1_base=n1, SC_base=sc, n_tiles=n_cl, d_in=d, hs=hs)
    for i, t in enumerate(sel):
        q = slice(i * h, i * h + h); pp = S.planes_of(u[q])
        for a, b in ((n0 + t * d * 2 * cb, np.concatenate([S.chunk(pp[0].T.reshape(-1)), S.chunk(pp[1].T.reshape(-1))])), (n1 + t * d * 2 * cb, np.concatenate([S.chunk(pp[2].T.reshape(-1)), S.chunk(pp[3].T.reshape(-1))])), (sc + t * (d // S.G) * h, s8[q].T.reshape(-1))): L += [f"@{a // 16:x}"] + [r.tobytes().hex() for r in beats(b)]
    r1, r2 = S.reads(e1, pl), S.list_reads(e2, lay, sel); nb = sum(n for _, n in r1) + sum(n for _, n in r2)
    cfg = [d, int((used * (1 << np.arange(K))).sum()), sum(int(v) << (8 * i) for i, v in enumerate(W)), n_cl, P, pl["n_tiles"], phs, pl["N0_base"], pl["N1_base"], pl["SC_base"], hs, budget, n0, n1, sc, nb, len(r1) + len(r2), sum(n for _, n in r1), len(sel), sh, bm, bonus, int(ft.sum()), int(fn.sum())]
    open(f"{out}/cfg.hex", "w").write("\n".join(hx(v, 8) for v in cfg) + "\n"); ws = []
    for j in range(0, d, 4): ws.append(hx(sum((int(X[a, j + c]) & 511) << (XB * (K * c + a)) for c in range(4) for a in range(K)), (4 * K * XB + 3) // 4))
    open(f"{out}/x.hex", "w").write("\n".join(ws) + "\n"); open(f"{out}/flag.hex", "w").write("\n".join(hx(t, 3) for t in [*np.flatnonzero(ft), *np.flatnonzero(fn), 0]) + "\n"); open(f"{out}/ddr.hex", "w").write("\n".join(L) + "\n"); open(f"{out}/sel.hex", "w").write("\n".join(hx(t, 3) for t in sel) + "\n"); open(f"{out}/y.hex", "w").write("\n".join(hx(v, 9) for v in y.T.reshape(-1)) + "\n")
    return dict(beats=nb, probe_beats=cfg[17], reads=cfg[16], tiles=n_cl, P=P, read=len(sel), sh=sh, bmax=bm, flagged=int(fl.sum()), bonus=bonus)
def small():
    r = np.random.default_rng(48); out = {}
    for nm, K, k, C, P, d, hs, phs, bw, lim, fs, bo in [(*c, 0, 0)[:12] for c in (("k4_c200", 4, 4, 200, 16, 256, 3, 2, 3.0, .5), ("k4_k3_c130", 4, 3, 130, 24, 256, 3, 3, 3.0, .1), ("k1_c70", 1, 1, 70, 8, 256, 2, 2, 3.0, .9), ("k4_ties", 4, 2, 256, 32, 128, 3, 2, 2.0, .2), ("k4_cap", 4, 4, 192, 3, 128, 3, 2, 3.0, .5),
                                            ("k4_c300_p64", 4, 4, 300, 64, 128, 3, 3, 3.0, .12), ("k4_one", 4, 1, 128, 40, 128, 3, 3, 3.0, .001), ("k2_c290_p64", 2, 2, 290, 64, 128, 3, 2, 3.5, .3),
                                            ("k4_flag", 4, 4, 300, 64, 128, 3, 3, 3.0, .04, .2, .4), ("k4_flagwrap", 4, 3, 200, 100, 128, 3, 2, 3.0, .1, .5, 1.5), ("k1_flag", 1, 1, 290, 48, 128, 3, 2, 3.0, .03, .2, .4), ("k2_flag", 2, 2, 130, 40, 128, 3, 2, 3.0, .05, .3, .4))]:
        c = r.standard_normal((C, d)); s8p, _, st = S.hw_scales(np.r_[c, np.zeros((-C % (1024 >> phs), d))]); pu = S.quantise(np.r_[c, np.zeros((-C % (1024 >> phs), d))], st); x = r.standard_normal((k, d)) * np.exp(r.standard_normal(d)); m = np.abs(x).max(1); x = np.clip(np.round(x / m[:, None] * 255), -255, 255).astype(np.int64); w = S.token_weights(m)
        if nm == "k4_ties": pu[64:192] = pu[:128]; s8p[64:192] = s8p[:128]
        h = 1024 >> hs; W_ = np.repeat(c, h, 0) + .5 * r.standard_normal((C * h, d)); s8, _, st = S.hw_scales(W_); u = S.quantise(W_, st); get = lambda t: (np.concatenate([u[i * h:i * h + h] for i in t]), np.concatenate([s8[i * h:i * h + h] for i in t]))
        out[nm] = write(f"{HERE}/vectors/{nm}", pu, s8p, get, C, x, w, K, P, hs, phs, int(bw * d) // 2, lim, np.flatnonzero(r.random(C) < fs) if fs else (), bo, np.flatnonzero(r.random(C) < fs / 2) if fs else ()); print(nm, out[nm])
def real(lab="act256", hs=2, limit=12.0):
    from quality import quant_uni, load, windows, F, urms, actq, V, W48, G, H
    E, g = load(); L = np.load(f"{W48}/lab_{lab}.npy"); o = np.argsort(L, kind="stable"); st0 = np.cumsum(np.bincount(L)) - np.bincount(L); C = len(st0); h = 1024 >> hs; pv = np.load(f"{W48}/pfit_{lab}.npy"); hq, names, _ = windows("q")
    def codes(w):          # w (rows, 1024) -> unsigned codes and s8 with ONE super-scale (Smax given by the whole matrix)
        s = np.abs(w.reshape(len(w), H // G, G)).max(2) / 128; return s
    def enc(w, SS): s8 = np.clip(np.ceil(codes(w) / SS), 1, 255).astype(np.uint8); return S.quantise(w.astype(np.float64), s8 * np.float64(SS)), s8
    SE = np.abs(E).max() / 128 / 255; SP = np.abs(pv).max() / 128 / 255; pu, ps = enc(np.r_[pv, np.zeros((-C % 256, H), F)], SP); cnt = np.bincount(L)
    def get(t): return enc(np.concatenate([np.r_[E[o[st0[i]:st0[i] + cnt[i]]], np.zeros((h - cnt[i], H), F)] for i in t]), SE)
    res = {}
    for nm, win, pos, k, P, bw in (("wiki_k4", 0, 200, 4, 256, 3.0), ("code_k4", 3, 300, 4, 256, 3.0), ("notes_k4", 4, 400, 4, 256, 3.0), ("wiki_k2", 1, 100, 2, 192, 3.0), ("wiki_k1", 2, 300, 1, 128, 3.0), ("code_k1", 9, 200, 1, 128, 3.0)):
        x = urms(hq[win, pos:pos + k]) * g; xi, sx = actq(x, 9); res[nm] = write(f"{W48}/vec/{nm}", pu, ps, get, C, xi.astype(np.int64), S.token_weights(sx[:, 0]), 4, P, hs, 2, int(bw * H) // 2, limit * 255 * 2 / (SP * float(sx.max()))); print(nm, res[nm], flush=True)
    json.dump({a: {b: int(c) for b, c in v.items()} for a, v in res.items()}, open(f"{HERE}/vectors_real.json", "w"), indent=0)
if __name__ == "__main__": {"small": small, "real": real}[sys.argv[1]]()
