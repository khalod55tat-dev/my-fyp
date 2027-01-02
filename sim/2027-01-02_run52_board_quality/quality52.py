"""Whole-model quality of the board formats: all 112 layer matrices of Qwen3-0.6B in the given format, one token per pass; LM head, norms, softmax, SiLU in floating point.
Teacher forcing on 512-token windows, positions 16 to 510 scored (495 predictions per window). Saves per prediction: KL(full || variant), same top word, next word right, -log p(next word).
usage: python3 quality52.py <out name> <fresh|old> <variant> ...
variants: x9 (full-precision weights, 9-bit x) | i4 | a27 | a33 | a80 (A5, every non-zero column at 8 bits) | s33, s36 (INT4, the q / 40 largest x of every token, ties kept); suffix t = tuned codes of tune52.py without the first 4 words of each calibration text,
u = tuned with them, p = word 0 of every text in full precision (test only)"""
from board52 import *
CH = 8                                                                                   # windows per chunk of matrix work (memory)
def gemv(x, v, w, wt):
    if v.endswith("p") and v != "fp": y = gemv(x, v[:-1], w, wt); y[::512] = x[::512] @ w; return y                       # the first word of every text in full precision
    if v == "fp": return x @ w
    if v == "x9": return round9(x).astype(F) @ w
    tn = v[-1] if v[-1] in "tu" else ""; b = v.rstrip("tu")
    if b == "i4": xh = round9(x).astype(F); BITS_[v] = BITS_.get(v, []) + [4 * float((xh != 0).mean())]; return xh @ wt[("i4", tn)]
    if b[0] == "s":                                                                       # INT4, only the largest |x|: q / 40 of the columns; the rest is set to zero by the host
        d = x.shape[1]; n = d * int(b[1:]) // 40; xh = round9(x).astype(F); a = np.abs(xh); th = np.partition(a, d - n, 1)[:, d - n, None]; xh[a < th] = 0; BITS_[v] = BITS_.get(v, []) + [4 * float((xh != 0).mean())]; return xh @ wt[("i4", tn)]
    D_ = wt[("a5", tn)]
    if b == "a80": return round9(x).astype(F) @ D_[4]
    xh, pl = choose(x, int(b[1:])); y = np.zeros((len(x), w.shape[1]), F)
    for i in range(0, len(x), 512):
        q = pl[i:i + 512]; X = xh[i:i + 512]
        for n in (1, 2, 3, 4):
            m = q == n; c = np.flatnonzero(m.any(0))
            if len(c): y[i:i + 512] += (X * m)[:, c] @ D_[n][c] if len(c) < .7 * len(w) else (X * m) @ D_[n]
    BITS_[v] = BITS_.get(v, []) + [float(pl.mean()) * 2]; return y
BITS_ = {}
if __name__ == "__main__":
    out, which, *V = sys.argv[1:]; W = load(); z = json.load(open(f"{HERE}/ids52.json")); names, ids = (z["fresh"], z["ids"]) if which == "fresh" else (z["old"], z["old_ids"]); ids = np.array(ids); N, T = ids.shape; cs = Q.rope(T); hs = {v: W["embed"][ids].reshape(N * T, H).copy() for v in ["fp"] + V}; t0 = time.time(); kinds = {(("i4" if v[0] in "is" else "a5"), v.rstrip("p")[-1] if v.rstrip("p")[-1] in "tu" else "") for v in V if v != "x9"}
    for l in range(NL):
        pend = {}
        for g in GR:
            k = f"{l}.{g}"; w = W[k]; wt = {}; st = rng_of(*scales(w)); tz = {t: np.load(f"{W52}/{t}_{k}.npz") for _, t in kinds if t}
            for f, t in kinds:
                q, s = (tz[t]["q4" if f == "i4" else "q5"], tz[t]["st4" if f == "i4" else "st5"]) if t else (plain(w, st, f), st); wt[(f, t)] = dec(q, s, "i4") if f == "i4" else {i: dec(q, s, "a5", 2 * i) for i in (1, 2, 3, 4)}
            for v in hs:
                h = hs[v]
                for c in range(0, N, CH):
                    s = slice(c * T, min(N, c + CH) * T); n = (s.stop - s.start) // T
                    if g == "qkv": a = attn(gemv(urms(h[s]) * W[f"{l}.input_layernorm"], v, w, wt), l, n, T, cs).astype(F); pend[(v, c)] = a
                    elif g == "gu": pend[(v, c)] = silu_mul(gemv(urms(h[s]) * W[f"{l}.post_attention_layernorm"], v, w, wt)).astype(F)
                    else: h[s] += gemv(pend.pop((v, c)), v, w, wt)
            del wt, w
        print("layer", l, round(time.time() - t0), "s", flush=True)
    E = W["embed"].T; pos = np.tile(np.arange(T), N); keep = np.flatnonzero((pos >= 16) & (pos < T - 1)); tgt = np.roll(ids.reshape(-1), -1)[keep]; R = {v: [] for v in hs}
    def lp(h): z = (urms(h) * W["norm"]) @ E; z -= z.max(1, keepdims=True); return z - np.log(np.exp(z).sum(1, keepdims=True))
    for i in range(0, len(keep), 165):
        k = keep[i:i + 165]; t = tgt[i:i + 165]; r = np.arange(len(k)); P = lp(hs["fp"][k]); eP = np.exp(P); tp = P.argmax(1)
        for v in hs: L = P if v == "fp" else lp(hs[v][k]); a = L.argmax(1); R[v].append(np.stack([(eP * (P - L)).sum(1), a == tp, a == t, -L[r, t]]))
    R = {v: np.concatenate(r, 1).astype(F) for v, r in R.items()}; np.savez(f"{W52}/{out}.npz", names=np.array(names), **R); json.dump({v: float(np.mean(b)) for v, b in BITS_.items()}, open(f"{HERE}/bits_{out}.json", "w"))
    for v, r in R.items(): print(f"{v:5s} KL {r[0].mean():.4f}  same top word {100 * r[1].mean():.1f} %  next word right {100 * r[2].mean():.1f} %  perplexity {np.exp(r[3].mean()):.2f}", flush=True)
    print(round(time.time() - t0), "s")
