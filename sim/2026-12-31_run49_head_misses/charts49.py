"""R49_2 chart from the json files of this folder.   usage: python3 charts49.py"""
import json, os, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 13}); T, O, M, Y = "#1b8db6", "#f2603d", "#a0526e", "#777777"
J = lambda f: json.load(open(f"{H}/{f}")); r, q, s = J("rules49.json"), J("quality49.json"), J("speed49.json"); f, ax = plt.subplots(1, 3, figsize=(15.5, 4.7)); a = ax[0]
for hd, suf, L, col, mk, n in (("old", "", (8, 10, 12), T, "s", "Run 48"), ("new", "", (8, 10, 12), M, "^", "+ varied calibration text"), ("new", " ctx4096 +4", (6, 8, 10), Y, "D", "+ words of the text"), ("new", " next8 +4", (6, 8, 10), O, "o", "+ words that often follow")):
    p = [r[f"gen|{hd}|1|limit {l}{suf}"] for l in L]; a.plot([x["tiles"] for x in p], [x["missed"] for x in p], color=col, marker=mk, label=n)
a.set_yscale("log"); a.set_yticks([.05, .1, .2, .5, 1, 2], ["0.05", "0.1", "0.2", "0.5", "1", "2"]); a.minorticks_off(); a.set_ylim(.04, 4); a.set_xlabel("tiles read per pass, of 594"); a.set_ylabel("best word not among them (%)"); a.set_title("(a) Real answers, one token per pass [meas]"); a.legend(frameon=False, fontsize=11, loc="upper right")
V = {"all rows": ("base:1:1.5:512", "base:2:1.8:512", "base:4:2.1:512"), "Run 48": ("old:1:128:3:512:d12", "old:2:192:3:512:d12", "old:4:256:3:512:d12"), "Run 49": ("new:1:128:3:512:d12:next8+4", "new:2:192:3:512:d10:next8+4", "new:4:256:3:512:d10:next8+4")}; a = ax[1]
st = {"all rows": (T, "//"), "Run 48": (M, "xx"), "Run 49": (O, "\\\\")}
for i, (n, v) in enumerate(V.items()):
    y = [q[f"q|{v[k]}"]["kl_model"] for k in range(3)]; a.plot(range(3), y, color=st[n][0], marker="s^o"[i], label=n); [a.text(k, y[k] + (-.0036 if n == "all rows" else .0018), f"{y[k]:.3f}", ha="center", fontsize=11) for k in range(3)]
a.set_ylim(.18, .235); a.set_xlim(-.3, 2.3); a.set_xticks(range(3), ["1 token", "2 tokens", "4 tokens"]); a.set_ylabel("KL to the original model"); a.set_title("(b) Quality, 13 windows [meas]"); a.legend(frameon=False, fontsize=11, loc="upper right", ncols=3)
a = ax[2]
for g, fn in enumerate((lambda d: 1e3 / d["passes"]["1"]["ms"], lambda d: d["one"])):
    for i, (n, k) in enumerate((("all rows", "shared screen"), ("Run 48", "Run 48, q, equal KL"), ("Run 49", "Run 49, q, equal KL"))): y = fn(s[f"1|{k}"]); a.bar(g + .28 * i - .28, y, .26, facecolor="white", edgecolor=st[n][0], hatch=st[n][1], label=n if g == 0 else None); a.text(g + .28 * i - .28, y + 1.5, f"{y:.0f}", ha="center", fontsize=11)
a.set_xticks(range(2), ["one token per pass", "one user, text lookup"]); a.set_ylabel("tok/s"); a.set_ylim(0, 150); a.set_title("(c) Speed at equal KL, one channel [sim]"); a.legend(frameon=False, fontsize=11, loc="upper left")
for a in ax: a.spines[["top", "right"]].set_visible(False); a.grid(axis="y", color="#e5e5e5"); a.set_axisbelow(True)
plt.tight_layout(); plt.savefig(f"{H}/R49_2_head_misses.png", dpi=170)
