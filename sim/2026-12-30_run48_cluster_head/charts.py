"""R48_2 chart from the json files of this folder.   usage: python3 charts.py"""
import json, os, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 13}); T, O, M = "#1b8db6", "#f2603d", "#a0526e"
J = lambda f: json.load(open(f"{H}/{f}")); c, s, q = J("contain.json"), J("speed48.json"), J("quality_final.json"); f, ax = plt.subplots(1, 3, figsize=(15.5, 4.7)); P = [8, 16, 32, 64, 128, 256]
for k, col, mk, n in (("cos256|cen", T, "s", "grouped by direction, tile mean"), ("act256|cen", M, "^", "grouped by logits, tile mean"), ("act256|fit0.1", O, "o", "grouped by logits, fitted probe (ours)")):
    v = [100 * c[k]["miss"][str(p)] for p in P]; ax[0].plot(P, [max(x, .02) for x in v], color=col, marker=mk, label=n)
ax[0].axhline(.02, color="#bbbbbb", lw=1, ls=":"); ax[0].text(8, .0225, "0 of 2 145", fontsize=11, color="#666666")
ax[0].set_xscale("log", base=2); ax[0].set_yscale("log"); ax[0].set_xticks(P, P); ax[0].set_xlabel("tiles read per token, of 594"); ax[0].set_ylabel("best word not among them (%)"); ax[0].set_title("(a) Finding the right tile, one token [meas]"); ax[0].legend(frameon=False, fontsize=11, loc="lower left", bbox_to_anchor=(0, .06))
R = lambda n, m: [s[f"{n}|{m}"]["passes"][str(k)]["head_ms"] for k in (1, 2, 4)]
for i, (m, col, h) in enumerate((("shared screen", T, "//"), ("clusters", O, "\\\\"))):
    v = R(1, m); b = ax[1].bar(np.arange(3) + .38 * i - .19, v, .36, facecolor="white", edgecolor=col, hatch=h, label={"shared screen": "all rows (until now)", "clusters": "word clusters"}[m]); [ax[1].text(r.get_x() + .18, x + .04, f"{x:.2f}", ha="center", fontsize=11) for r, x in zip(b, v)]
ax[1].set_xticks(range(3), ["1 token", "2 tokens", "4 tokens"]); ax[1].set_ylabel("ms per pass"); ax[1].set_ylim(0, 3.7); ax[1].set_title("(b) LM head time, one DDR4 channel [sim]"); ax[1].legend(frameon=False, fontsize=11, loc="upper left")
x = 0
for g, fn in (("one token\nper pass", lambda d: 1e3 / d["passes"]["1"]["ms"]), ("text lookup,\nup to 4", lambda d: d["one"]), ("four users,\ntotal", lambda d: d["users"])):
    for i, (m, col, h, n) in enumerate((("shared screen", T, "//", "all rows"), ("clusters", O, "\\\\", "word clusters"), ("clusters, equal KL", M, "xx", "word clusters, equal KL [est]"))):
        v = fn(s[f"1|{m}"]); b = ax[2].bar(x + .28 * i - .28, v, .26, facecolor="white", edgecolor=col, hatch=h, label=n if x == 0 else None); ax[2].text(x + .28 * i - .28, v + 2, f"{v:.0f}", ha="center", fontsize=11)
    x += 1
ax[2].set_xticks(range(3), ["one token\nper pass", "one user,\ntext lookup", "four users,\ntotal"]); ax[2].set_ylabel("tok/s"); ax[2].set_ylim(0, 205); ax[2].set_title("(c) Speed, one DDR4 channel [sim]"); ax[2].legend(frameon=False, fontsize=11, loc="upper left")
for a in ax: a.spines[["top", "right"]].set_visible(False); a.grid(axis="y", color="#e5e5e5"); a.set_axisbelow(True)
plt.tight_layout(); plt.savefig(f"{H}/R48_2_cluster_head.png", dpi=170)
