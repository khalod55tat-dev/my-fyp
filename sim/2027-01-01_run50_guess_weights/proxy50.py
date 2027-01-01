"""Which score rule, and how strongly should a guess be turned down? Output error of single matrices on real guess passes (8 greedy answers, FP activations, wrong
guesses included), counted only on used rows. For every match class: the budget at which a rule reaches the error of today's equal vote at 3.4 b/w.
Codes: plain prefix codes (no calibration), good enough to rank rules. usage: python3 proxy50.py -> proxy50.json"""
from flow50 import *
LAY = (1, 15, 26); GRID = np.array([2.1, 2.5, 2.9, 3.4])
RULES = {"equal": ("sum", [0] * 8), "rms": ("rms", [0] * 8), "l2": ("l2", [0] * 8), "1": ("sum", [0] + [1] * 7), "1122": ("sum", [0, 1, 2, 2, 3, 3, 3, 3]), "2": ("sum", [0] + [2] * 7), "first only": ("sum", [0] + [9] * 7), "rms 1": ("rms", [0] + [1] * 7), "l2 1": ("l2", [0] + [1] * 7), "l2 2": ("l2", [0] + [2] * 7)}
if __name__ == "__main__":
    Q.load(f"{ROOT}/models/qwen3-0.6b"); W = Q.W; f = Flow([r for r in GEN if r["mode"] == "greedy"], 4); print("pass rows", f.NR, "used", int(f.used.sum()), "prompt rows", f.NP, flush=True); hp, hr = W["embed"][f.pids], W["embed"][f.ids]; ER = {}; t0 = time.time()
    use = f.used; g4 = np.flatnonzero(f.wid[f.start] == 4); rows = np.concatenate([np.arange(f.start[i], f.start[i] + 4) for i in g4]); st = np.arange(0, len(rows), 4); grp = np.repeat(np.arange(len(g4)), 4); cl = f.cl[rows]; us = f.used[rows]
    def err(x, w, tag):
        x = x[rows]; q, s = quant_prefix_hw(w); D = {b: dec_prefix(q, s, b) for b in BITS}; xi, sx = actq(x, 9); xh = (xi * sx).astype(F); y = x @ w; e0 = (y * y).sum(1)
        for n, (rule, sh) in RULES.items():
            a, nb = score_rows(xi, np.array(sh)[f.slot[rows]], st, rule)
            for B in GRID:
                bits = ladder_b(a, np.full(len(st), B), nb)[grp]; e = ((sum((xh * (bits == b)) @ D[b] for b in BITS) - y) ** 2).sum(1) / e0
                ER.setdefault(n, {}).setdefault(tag, []).append([float(e[us & (cl == c)].mean()) for c in range(5)])
        print(tag, round(time.time() - t0), "s", flush=True)
    for l in range(max(LAY) + 1):
        n1, n2 = W[f"{l}.input_layernorm"], W[f"{l}.post_attention_layernorm"]; xr, xp = urms(hr) * n1, urms(hp) * n1; qp, qr = xp @ W[f"{l}.qkv"], xr @ W[f"{l}.qkv"]; ar, ap = f.attn(l, qp, qr), f.attn(l, qp, None); hr, hp = hr + ar @ W[f"{l}.o"], hp + ap @ W[f"{l}.o"]; zr, zp = urms(hr) * n2, urms(hp) * n2; mr, mp = silu_mul(zr @ W[f"{l}.gu"]), silu_mul(zp @ W[f"{l}.gu"]); hr, hp = hr + mr @ W[f"{l}.down"], hp + mp @ W[f"{l}.down"]
        if l in LAY: err(xr, W[f"{l}.qkv"], f"{l}.qkv"); err(ar, W[f"{l}.o"], f"{l}.o"); err(zr[:, :], W[f"{l}.gu"], f"{l}.gu"); err(mr, W[f"{l}.down"], f"{l}.down")
    out = {}; base = {t: np.array(v)[-1] for t, v in ER["equal"].items()}
    for n in RULES:
        r34 = np.exp(np.mean([np.log(np.array(ER[n][t])[-1] / base[t]) for t in base], 0)); B0 = []
        for c in range(5):                                           # budget where the mean log error over the matrices equals the baseline
            y = [float(np.mean([np.log(np.array(ER[n][t])[i, c] / base[t][c]) for t in base])) for i in range(len(GRID))]; B0.append(float(np.interp(0, np.array(y)[::-1], GRID[::-1])))
        out[n] = dict(err_at_34=r34.tolist(), budget_equal_error=B0); print(f"{n:11s} error at 3.4 b/w against equal vote, match 1/2/3-4/5-8/9+: {np.round(r34, 2).tolist()} | budget for equal error {np.round(B0, 2).tolist()}")
    json.dump(dict(rules=out, raw=ER, grid=GRID.tolist()), open(f"{HERE}/proxy50.json", "w"), indent=0)
