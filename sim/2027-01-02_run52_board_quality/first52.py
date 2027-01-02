"""Output error of every matrix at word 0 and at the words after it, per format (5 older windows, full-precision inputs): does the first word explain the KL of INT4?   -> first52.json"""
from board52 import *
if __name__ == "__main__":
    W = load(); ids = np.array(json.load(open(f"{HERE}/ids52.json"))["old_ids"])[:, :128]; N, T = ids.shape; cs = Q.rope(T); h = W["embed"][ids].reshape(N * T, H); S = [s for s in "tu" if os.path.exists(f"{W52}/{s}_27.down.npz")]; res = {}
    def do(k, x):
        w = W[k]; y = x @ w; e0 = (y * y).sum(1); st = rng_of(*scales(w)); z = {s: np.load(f"{W52}/{s}_{k}.npz") for s in S}; r = {}; p = np.arange(len(x)) % T
        for s in [""] + S:
            q4, s4, q5, s5 = (z[s][n] for n in ("q4", "st4", "q5", "st5")) if s else (plain(w, st, "i4"), st, plain(w, st, "a5"), st); xh, pl = choose(x, 27)
            for n, yh in (("i4" + s, round9(x) @ dec(q4, s4, "i4")), ("a27" + s, sum((xh * (pl == i)) @ dec(q5, s5, "a5", 2 * i) for i in (1, 2, 3, 4)))): e = ((yh - y) ** 2).sum(1) / e0; r[n] = [float(e[p == 0].mean()), float(e[(p > 0) & (p < 4)].mean()), float(e[p >= 4].mean())]
        res[k] = r
    for l in range(NL):
        x = urms(h) * W[f"{l}.input_layernorm"]; do(f"{l}.qkv", x); a = attn(x @ W[f"{l}.qkv"], l, N, T, cs); do(f"{l}.o", a); h = h + a @ W[f"{l}.o"]
        x = urms(h) * W[f"{l}.post_attention_layernorm"]; do(f"{l}.gu", x); m = silu_mul(x @ W[f"{l}.gu"]); do(f"{l}.down", m); h = h + m @ W[f"{l}.down"]
    for n in res["0.o"]: print(f"{n:5s} output error at word 0 / words 1-3 / later: " + "  ".join(f"{g} " + " / ".join("%.4f" % np.median([res[f'{l}.{g}'][n][i] for l in range(NL)]) for i in range(3)) for g in GR))
    json.dump(res, open(f"{HERE}/first52.json", "w"))
