"""Where the 2.7- and 3.3-bit formats lose against a tuned INT4: output error by read precision (0 = skipped, 2, 4, 6, 8 bits), all 112 matrices, 24 real tokens (acts.npz), tuned codes.
Share of output energy lost; the parts are computed alone, their sum differs a little from the total because errors correlate. Also: the same split if the 2-bit reads were decoded to the
best pair of values per matrix (centroids) instead of the fixed +-32 / +-96, an upper bound for a better coarse code. -> gap52.json"""
from board52 import *
if __name__ == "__main__":
    W = load(); A = np.load(f"{ROOT}/work/arch1/acts.npz"); res = {}
    for l in range(NL):
        for g in GR:
            k = f"{l}.{g}"; w = W[k]; x = A[k].astype(F); y = x @ w; e0 = (y * y).sum(1); t = np.load(f"{W52}/u_{k}.npz"); xr = round9(x); rel = lambda e: float(((e * e).sum(1) / e0).mean()); r = {"i4": rel(xr @ dec(t["q4"], t["st4"], "i4") - y)}; d5 = {i: dec(t["q5"], t["st5"], "a5", 2 * i) for i in (1, 2, 3, 4)}
            for q in (27, 33):
                xh, pl = choose(x, q); part = {0: rel((xh * (pl == 0)) @ w)}; tot = -y
                for i in (1, 2, 3, 4): m = xh * (pl == i); part[i] = rel(m @ (d5[i] - w)); tot = tot + m @ d5[i]
                u = (d5[1] / ((t["st5"] / 128).astype(F).repeat(G, 0).reshape(w.shape))); inner = np.abs(u) < 64; e2 = (xh * (pl == 1)); wn = w / (t["st5"] / 128).astype(F).repeat(G, 0).reshape(w.shape); wt = ((e2 * e2).sum(0))[:, None]
                c = [float((np.abs(wn) * wt * mm).sum() / (wt * mm).sum()) for mm in (inner, ~inner)]; cw = np.sign(u) * np.where(inner, F(c[0]), F(c[1])) * (d5[1] / u)
                r[q] = dict(total=rel(tot), parts=[part[i] for i in range(5)], cols=[float((pl == i).mean()) for i in range(5)], centroid=c, two_bit_centroid=rel(e2 @ (cw - w)))
            res[k] = r
        print(l, {g: (round(res[f"{l}.{g}"]["i4"], 4), round(res[f"{l}.{g}"][27]["total"], 4)) for g in GR}, flush=True)
    for q in (27, 33):
        f = lambda key: np.mean([res[k][q][key] for k in res], 0); print(q, "INT4 %.4f" % np.mean([res[k]["i4"] for k in res]), "total %.4f" % f("total"), "parts 0/2/4/6/8 b", np.round(f("parts"), 4), "columns", np.round(f("cols"), 3), "centroids", np.round(f("centroid"), 1), "2-bit part with centroids %.4f" % f("two_bit_centroid"))
    json.dump(res, open(f"{HERE}/gap52.json", "w"))
