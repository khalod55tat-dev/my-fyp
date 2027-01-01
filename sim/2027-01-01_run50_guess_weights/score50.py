"""Cheap hardware forms of the joint score. Output error at 3.4 b/w and K = 4 against today's sum(|x|), on used rows of real guess passes; 'all' = every row counts (prompt reading).
sq = sum of squares (integer x codes, bins of the square), mx<q> = max + (sum - max) * q/8. Shifts: 1 = guesses of match-1 passes count half. usage: python3 score50.py -> score50.json"""
from flow50 import *
def sc(a, st, r):
    if r == "sum": return np.add.reduceat(a, st, 0), 20
    if r == "sq": return np.add.reduceat(a * a, st, 0), 36
    q = int(r[2:]); s, m = np.add.reduceat(a, st, 0), np.maximum.reduceat(a, st, 0); return m + (((s - m) * q) >> 3), 20
def lad(a, B, nb, half):
    """half: bins of a square -> half-octave bins of its root"""
    if not half: return ladder_b(a, B, nb)
    r = np.sqrt(a.astype(np.float64)); return ladder_b(np.floor(r).astype(np.int64), B, 20)
if __name__ == "__main__":
    Q.load(f"{ROOT}/models/qwen3-0.6b"); W = Q.W; f = Flow([r for r in GEN if r["mode"] == "greedy"][2:6], 4); hp, hr = W["embed"][f.pids], W["embed"][f.ids]; out = {}; g4 = np.flatnonzero(f.wid[f.start] == 4); rows = np.concatenate([np.arange(f.start[i], f.start[i] + 4) for i in g4]); st = np.arange(0, len(rows), 4); grp = np.repeat(np.arange(len(g4)), 4); us = f.used[rows]; s1 = ((f.cl[rows] == 0) & (f.slot[rows] > 0)).astype(int)
    def err(x, w, tag):
        x = x[rows]; q, s = quant_prefix_hw(w); D = {b: dec_prefix(q, s, b) for b in BITS}; xi, sx = actq(x, 9); xh = (xi * sx).astype(F); y = x @ w; e0 = (y * y).sum(1)
        for r in ("sum", "sq", "mx2", "mx3", "mx4"):
            for sh in (0, 1):
                a, nb = sc(np.abs(xi).astype(np.int64) >> (s1 * sh)[:, None], st, r); bits = lad(a, np.full(len(st), 3.4), nb, r == "sq")[grp]; e = ((sum((xh * (bits == b)) @ D[b] for b in BITS) - y) ** 2).sum(1) / e0; out.setdefault(f"{r}|{sh}", []).append([float(e[us].mean()), float(e.mean())])
    for l in range(20):
        n1, n2 = W[f"{l}.input_layernorm"], W[f"{l}.post_attention_layernorm"]; xr, xp = urms(hr) * n1, urms(hp) * n1; qp, qr = xp @ W[f"{l}.qkv"], xr @ W[f"{l}.qkv"]; ar, ap = f.attn(l, qp, qr), f.attn(l, qp, None); hr, hp = hr + ar @ W[f"{l}.o"], hp + ap @ W[f"{l}.o"]; zr, zp = urms(hr) * n2, urms(hp) * n2; mr, mp = silu_mul(zr @ W[f"{l}.gu"]), silu_mul(zp @ W[f"{l}.gu"]); hr, hp = hr + mr @ W[f"{l}.down"], hp + mp @ W[f"{l}.down"]
        if l in (4, 19): err(xr, W[f"{l}.qkv"], ""); err(ar, W[f"{l}.o"], ""); err(zr, W[f"{l}.gu"], ""); err(mr, W[f"{l}.down"], "")
    b = np.array(out["sum|0"]); res = {k: np.exp(np.log(np.array(v) / b).mean(0)).round(3).tolist() for k, v in out.items()}; [print(k, "error against sum: used rows / all rows", v) for k, v in res.items()]; json.dump(res, open(f"{HERE}/score50.json", "w"))
