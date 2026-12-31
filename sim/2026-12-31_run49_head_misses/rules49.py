"""Replay tile-choice rules on the tables of tables49.py. A pass = K consecutive tokens; bin of a tile = half logit units below the best tile of its token, least over the K tokens
(bsf_tilesel); one cut at `limit` bins, at most P tiles. Extra: tiles flagged by the text so far get `bonus` bins off.
flags: next<M> = tiles of all words of the text so far + the M tiles that usually follow each word of this pass | only<M> = the second part alone | ctx<M> = tiles of the last M tokens of the text | top<M> = tiles that held a word above 1 % probability in the last M positions of earlier passes | both | any of these with a bonus
missed = the most likely word is in an unread tile; mass = probability in unread tiles; bad = positions with more than half of the probability unread.
usage: python3 rules49.py -> rules49.json"""
from tables49 import *
HERE = HERE49
def ctxs(s):
    """list of (token ids up to and including the current one, for every row of the table) as (sequence id, end) + sequences"""
    if s == "gen": R = json.load(open(f"{ROOT}/sim/2026-12-29_arch1_energy_basis/gen.json")); seq = [np.array(r["prompt"] + r["out"]) for r in R]; ix = [(i, len(r["prompt"]) + j) for i, r in enumerate(R) for j in range(len(r["out"]))]; return seq, np.array(ix)
    ids = np.load(f"{W49}/ids_{'big' if s == 'big' else 'ev13'}.npy"); return list(ids), np.array([(w, t + 1) for w in range(len(ids)) for t in range(16, 508)])
class Tab:
    def __init__(s, st, hd):
        z = np.load(f"{W49}/tab_{st}_{hd}.npz"); s.S, s.M, s.P = z["S"], z["M"], z["P"]; s.lab = np.load(f"{W49}/lab_{'new' if hd in ('new', 'two', 'chat') else 'old'}.npy"); s.new = hd in ("new", "two", "chat"); s.seq, s.ix = ctxs(st); assert len(s.ix) == len(s.S), (len(s.ix), len(s.S)); s.C = s.S.shape[1]; s.top = s.M.argmax(1); s.c = {}
    def fol(s, words, M):
        """the M tiles that usually follow each of these words (follow49.py)"""
        if not hasattr(s, "F"): s.F = np.load(f"{W49}/follow_{'new' if s.new else 'old'}.npy")
        f = s.F[words][:, :M]; assert (f >= 0).all(); return f.ravel()
    def groups(s, K):
        if K == 1: return np.arange(len(s.S))[:, None]
        out = []; q = s.ix[:, 0]
        for w in np.unique(q): i = np.flatnonzero(q == w); n = len(i) // K * K; out.append(i[:n].reshape(-1, K))
        return np.concatenate(out)
    def flags(s, K, kind, M):
        if (K, kind, M) in s.c: return s.c[(K, kind, M)]
        g = s.groups(K); f = np.zeros((len(g), s.C), bool); big = s.P > .01
        for j, r in enumerate(g):
            w, e = s.ix[r[0]]
            if kind in ("ctx", "both"): f[j, s.lab[s.seq[w][max(0, e - M):e]]] = True
            if kind == "next": f[j, s.lab[s.seq[w][:e]]] = True; f[j, s.fol(s.seq[w][e - 1:e - 1 + K], M)] = True
            if kind == "only": f[j, s.fol(s.seq[w][e - 1:e - 1 + K], M)] = True
            if kind in ("top", "both"): a = max(0, r[0] - M); b = np.arange(a, r[0]); b = b[s.ix[b, 0] == w]; f[j] |= big[b].any(0)
        s.c[(K, kind, M)] = f; return f
    def run(s, K, limit, P, kind=None, M=0, bonus=0):
        g = s.groups(K); d = s.S.max(1, keepdims=True) - s.S; b = np.floor(2 * d[g].min(1)).astype(np.int64)
        if kind: b = np.where(s.flags(K, kind, M), np.maximum(b - bonus, 0), b)
        b = np.minimum(b, limit); hist = np.zeros((len(g), limit + 1), np.int64); np.add.at(hist, (np.repeat(np.arange(len(g)), s.C), b.ravel()), 1); c = np.cumsum(hist[:, :limit], 1); cut = np.maximum((c <= P).sum(1), 1); rd = b < cut[:, None]
        n = rd.sum(1); un = (~rd)[:, None, :] * s.P[g]; m = un.sum(2).ravel(); t = s.top[g]; miss = ~np.take_along_axis(rd[:, None, :].repeat(K, 1), t[..., None], 2)[..., 0]
        return dict(tiles=float(np.minimum(n, max(P, 1)).mean()), missed=float(100 * miss.mean()), n_missed=int(miss.sum()), n=int(miss.size), mass=float(100 * m.mean()), bad=int((m > .5).sum())), miss, rd
if __name__ == "__main__":
    res = {}; heads = sys.argv[1:] or ["old", "refit", "new", "two"]
    for st in ("big", "gen", "q"):
        for hd in heads:
            if not os.path.exists(f"{W49}/tab_{st}_{hd}.npz"): continue
            t = Tab(st, hd)
            for K, P in ((1, 128), (4, 256)):
                for nm, a in [(f"limit {l}", (2 * l, P)) for l in (6, 8, 10, 12)] + [(f"limit {l} {k}{M} +4", (2 * l, P, k, M, 8)) for l in (6, 8, 10) for k, M in (("ctx", 64), ("ctx", 512), ("ctx", 4096), ("top", 512), ("next", 2), ("next", 4), ("next", 8), ("next", 16), ("only", 8)) if hd == "new" or k not in ("next", "only")]:
                    r = t.run(K, *a)[0]; res[f"{st}|{hd}|{K}|{nm}"] = r; print(f"{st:4s} {hd:6s} K {K} {nm:24s} tiles {r['tiles']:6.1f} missed {r['missed']:.2f} % ({r['n_missed']} of {r['n']}) unread mass {r['mass']:.2f} % bad {r['bad']}", flush=True)
    p = f"{HERE}/rules49.json"; old = json.load(open(p)) if os.path.exists(p) else {}; old.update(res); json.dump(old, open(p, "w"), indent=0)
