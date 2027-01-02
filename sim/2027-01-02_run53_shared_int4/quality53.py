"""Whole-model quality with K words per weight read: all 112 layer matrices in the given format; LM head, norms, softmax and SiLU in floating point. Teacher forcing on the 24 frozen
512-word windows of Run 52, positions 16 to 510 scored, word 0 of every window in full precision for every variant (stored K and V, as 'p' in Run 52).
usage: python3 quality53.py <part 0|1> <variant> ...   -> work/run53/q<part>.npz (per prediction: KL to full precision, same top word, next word right, -log p), bits_q<part>.json
variants: i4 (INT4, 15 levels), d4, d3 (fixed 4 and 3 bits, 16 and 8 levels)  -  any number of words can share their read
          s<K>:<b/w> steered, K neighbouring words of one text share one choice;   o<K>: the same with the old steps 0, 3, 6, 10;   m4:<b/w> steered, four different texts (wiki, code, notes mixed) share it;   x<K>:<b/w> mixed: qkv and gate/up fixed at 3 bits, o and down steered at the given bits, K words per choice (K = 1: old steps 0 3 6 10); y<K>: the same with qkv and gate/up at 4 bits; w4: as x4 with four different texts"""
from common53 import *
def order(N=24): return [q + 6 * i for q in range(6) for i in range(4)]                      # quads of windows from different kinds (0-7 wiki, 8-15 code, 16-23 notes)
def gemv(x, v, w, wt, g, T=512):
    n = len(x) // T
    if v[0] in "xyw": v = ("d4" if v[0] == "y" else "d3") if g in ("qkv", "gu") else ("m" if v[0] == "w" else "s") + v[1:]
    if v == "fp": return x @ w
    if v in ("i4", "d4", "d3"): y = round9(x).astype(F) @ wt[v]; y[::T] = x[::T] @ w; BITS_.setdefault(v, []); return y
    k, B = v.split(":"); K = int(k[1])
    if k[0] in "so": st = starts(n, T, K); pm = None
    else: pm = (np.arange(n * T).reshape(-1, 4, T).transpose(0, 2, 1)).ravel(); x0 = x; x = x[pm]; st = np.arange(0, n * T + 1, 4, dtype=np.int64)
    xh, pl = choose_k(x, st, float(B), "a5" if K == 1 or k[0] == "o" else "sh"); pr = rows(pl, st); D_ = wt["s2" if K <= 2 else "s4"]; y = np.zeros((len(x), w.shape[1]), F)
    for i in range(0, len(x), 512):
        q = pr[i:i + 512]; X = xh[i:i + 512]
        for p in (1, 2, 3, 4):
            m = q == p; c = np.flatnonzero(m.any(0))
            if len(c): y[i:i + 512] += (X * m)[:, c] @ D_[p][c] if len(c) < .6 * len(w) else (X * m) @ D_[p]
    BITS_.setdefault(v, []).append(float(pl[np.diff(st) == K].mean()) * 2)
    if pm is not None: u = np.empty_like(y); u[pm] = y; y = u; x = x0
    y[::T] = x[::T] @ w; return y
BITS_ = {}
if __name__ == "__main__":
    part = int(sys.argv[1]); V = sys.argv[2:]; W = load(); z = json.load(open(f"{HERE}/../2027-01-02_run52_board_quality/ids52.json")); o = order()[part * 12:part * 12 + 12]; ids = np.array(z["ids"])[o]; names = [z["fresh"][i] for i in o]; N, T = ids.shape; cs = Q.rope(T); hs = {v: W["embed"][ids].reshape(N * T, H).copy() for v in ["fp"] + V}; t0 = time.time(); need = {("s2" if v[1] in "12" else "s4") if ":" in v else v for v in V} | ({"d3"} if any(v[0] in "xw" for v in V) else set()) | ({"d4"} if any(v[0] == "y" for v in V) else set()); CH = 4
    for l in range(NL):
        pend = {}
        for g in GR:
            k = f"{l}.{g}"; w = W[k]; zz = np.load(f"{W53}/{k}.npz"); wt = {}
            for f in need: c, s = zz["q4" if f == "i4" else f], zz["st_q4" if f == "i4" else f"st_{f}"]; wt[f] = dec(c, s, "i4") if f == "i4" else dec_d(c, s, int(f[1])) if f[0] == "d" else {i: dec(c, s, "a5", 2 * i) for i in (1, 2, 3, 4)}
            for v in hs:
                h = hs[v]
                for c in range(0, N, CH):
                    s = slice(c * T, (c + CH) * T)
                    if g == "qkv": pend[(v, c)] = attn(gemv(urms(h[s]) * W[f"{l}.input_layernorm"], v, w, wt, g), l, CH, T, cs).astype(F)
                    elif g == "gu": pend[(v, c)] = silu_mul(gemv(urms(h[s]) * W[f"{l}.post_attention_layernorm"], v, w, wt, g)).astype(F)
                    else: h[s] += gemv(pend.pop((v, c)), v, w, wt, g)
            del wt, w
        print("layer", l, round(time.time() - t0), "s", flush=True)
    E = W["embed"].T; pos = np.tile(np.arange(T), N); keep = np.flatnonzero((pos >= 16) & (pos < T - 1)); tgt = np.roll(ids.reshape(-1), -1)[keep]; R = {v: [] for v in hs}
    def lp(h): z = (urms(h) * W["norm"]) @ E; z -= z.max(1, keepdims=True); return z - np.log(np.exp(z).sum(1, keepdims=True))
    for i in range(0, len(keep), 165):
        k = keep[i:i + 165]; t = tgt[i:i + 165]; r = np.arange(len(k)); P = lp(hs["fp"][k]); eP = np.exp(P); tp = P.argmax(1)
        for v in hs: L = P if v == "fp" else lp(hs[v][k]); a = L.argmax(1); R[v].append(np.stack([(eP * (P - L)).sum(1), a == tp, a == t, -L[r, t]]))
    R = {v: np.concatenate(r, 1).astype(F) for v, r in R.items()}; np.savez(f"{W53}/q{part}{os.environ.get('TAG', '')}.npz", names=np.array(names), **R); json.dump({v: float(np.mean(b)) if b else None for v, b in BITS_.items()}, open(f"{HERE}/bits_q{part}{os.environ.get('TAG', '')}.json", "w"))
    for v, r in R.items(): print(f"{v:7s} KL {r[0].mean():.4f}  same top word {100 * r[1].mean():.1f} %  next word right {100 * r[2].mean():.1f} %  perplexity {np.exp(r[3].mean()):.2f}", flush=True)
    print(round(time.time() - t0), "s")
