"""R50_2 chart from the json files of this folder. usage: python3 charts50.py"""
import json, os, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 13}); T, O, M, Y = "#1b8db6", "#f2603d", "#a0526e", "#777777"
J = lambda f: json.load(open(f"{H}/{f}")); p, q, s = J("passes50.json"), J("summary50.json"), J("speed50.json"); f, ax = plt.subplots(1, 3, figsize=(15.5, 4.7)); a = ax[0]
P, N = [np.array([p[f"K4|{h}"][k] for h in ("greedy", "sampled")], float) for k in ("p", "n")]; U = (P * N[:, :, None]).sum(0) / N.sum(0)[:, None]
for c, col, mk, n in ((4, T, "s", "9 words or more"), (3, Y, "D", "5 to 8"), (1, M, "^", "2 words"), (0, O, "o", "1 word")): a.plot(range(4), 100 * U[c], color=col, marker=mk, label=n)
for k in (1, 2, 3): a.text(k, 100 * U[0][k] + 3, f"{100 * U[0][k]:.0f}", ha="center", fontsize=11)
a.set_xticks(range(4), ["sure word", "guess 1", "guess 2", "guess 3"]); a.set_ylim(0, 112); a.set_ylabel("used (% of the passes)"); a.set_title("(a) How often a word of a pass is used [meas]"); a.legend(title="matching text", frameon=False, fontsize=11, loc="lower left", ncols=2)
a = ax[1]; V = (("today", "today's\nengine\n3.0 b", M, "xx"), ("one26", "A5\n2.6 b", M, "xx"), ("base", "plain sum\n3.4 b", T, "//"), ("base30", "plain sum\n3.0 b", T, "//"), ("s30", "guesses half\n3.0 b", O, "\\\\"))
for i, (n, l, col, ht) in enumerate(V): x = i + (.35 if i > 1 else 0); y = q[n]["both"]["kl"]; a.bar(x, y, .7, facecolor="white", edgecolor=col, hatch=ht); a.text(x, y + .0012, f"{y:.3f}", ha="center", fontsize=11)
a.set_xticks([0, 1, 2.35, 3.35, 4.35], [v[1] for v in V], fontsize=11); a.set_ylim(0, .105); a.text(.5, .094, "one word per pass", ha="center"); a.text(3.35, .094, "guess passes (4 words)", ha="center"); a.set_ylabel("KL per output word"); a.set_title("(b) Quality, 16 real answers [meas]")
a = ax[2]; B = (("base", "Run 49: plain sum, 3.4 b", T, "//"), ("sum311", "plain sum, 3.11 b", M, "xx"), ("s30", "guesses half, 3.0 b", O, "\\\\"))
for g, n in enumerate((1, 8)):
    b0 = s[f"{n}|base"]["tok_s"]
    for i, (k, l, col, ht) in enumerate(B): y = s[f"{n}|{k}"]["tok_s"]; a.bar(g + .28 * (i - 1), y / b0, .26, facecolor="white", edgecolor=col, hatch=ht, label=l if g == 0 else None); a.text(g + .28 * (i - 1), y / b0 + .015, f"{y:.0f}", ha="center", fontsize=11)
a.set_xticks((0, 1), ["one channel", "8 units"]); a.set_ylim(0, 1.35); a.set_ylabel("speed against Run 49 (bars: tok/s)"); a.set_title("(c) One user with text lookup [sim]"); a.legend(frameon=False, fontsize=11, loc="upper right")
for a in ax: a.spines[["top", "right"]].set_visible(False); a.grid(axis="y", color="#e5e5e5"); a.set_axisbelow(True)
plt.tight_layout(); plt.savefig(f"{H}/R50_2_guess_weights.png", dpi=170); print("used, one-word match", U[0].round(3), "all", ((P * N[:, :, None]).sum((0, 1)) / N.sum()).round(3))
