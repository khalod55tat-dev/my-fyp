"""R51_2 charts from the json files of this folder. usage: python3 charts51.py"""
import json, os, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 13}); T, O, M, Y = "#1b8db6", "#f2603d", "#a0526e", "#777777"
J = lambda f: json.load(open(f"{H}/{f}")); q, s, n, p = J("stats_fp.json")["variants"], J("speed51.json"), J("stats_new.json")["variants"], J("stats_pass.json")["variants"]; f, ax = plt.subplots(1, 3, figsize=(15.5, 4.9), gridspec_kw=dict(width_ratios=(1.25, .9, .9))); a = ax[0]
pt = lambda v: (s[f"1|{v}"]["tok_s"], q[v]["all"]["kl"])
for vs, c, m, l in ((("b34", "b30", "b26", "b22"), T, "o", "same bits in every layer"), (("r46", "r42", "r40", "dn26"), M, "s", "more bits in early layers"), (("g21q", "k21q", "f21q"), O, "D", "the same, and layers 21 to 27\nonly store K and V")):
    x, y = zip(*map(pt, vs)); a.plot(x, y, color=c, marker=m, ls="-" if c != M else "none", label=l, ms=7)
a.plot(*pt("up26"), color=Y, marker="^", ls="none", label="more bits in late layers", ms=8)
for v, t, dx, dy in (("b34", "3.4 b", -4, -.013), ("b30", "3.0", -4, .005), ("b26", "2.6", -4, .005), ("b22", "2.2", 3, 0), ("up26", "2.6", 4, 0), ("k21q", "adopted", -8, -.012)): x, y = pt(v); a.text(x + dx, y + dy, t, fontsize=11)
a.set_ylim(0, .16); a.set_xlabel("prompt words per second, one channel [sim]"); a.set_ylabel("error of the answer caused by the prompt (KL) [meas]"); a.set_title("(a) Where the prompt bits go decides the quality"); a.legend(frameon=False, fontsize=11, loc="upper left")
a = ax[1]; W = .38
for i, (d, k, t) in enumerate(((n, "all", "5 new texts,\nprompt error only"), (p, "all", "16 real answers,\nwhole engine"))):
    for j, (v, c, h, l) in enumerate((("b34", T, "//", "3.4 b in every layer"), ("k21q", O, "\\\\", "new prompt pass"))): y = d[v][k]["kl"]; a.bar(i + (j - .5) * W, y, W * .92, facecolor="white", edgecolor=c, hatch=h, label=l if i == 0 else None); a.text(i + (j - .5) * W, y + .0015, f"{y:.3f}", ha="center", fontsize=11)
a.set_xticks((0, 1), ("5 new texts,\nprompt error only", "16 real answers,\nwhole engine")); a.set_ylim(0, 1.45 * max(d[v]["all"]["kl"] for d in (n, p) for v in ("b34", "k21q"))); a.set_ylabel("KL per word"); a.set_title("(b) Check [meas]"); a.legend(frameon=False, fontsize=11, loc="upper left")
a = ax[2]
for g, N in enumerate((1, 8)):
    b = s[f"{N}|b34"]["tok_s"]
    for j, (v, c, h, l) in enumerate((("b34", T, "//", "3.4 b in every layer"), ("r46", M, "xx", "4.6 to 1.4 b"), ("k21q", O, "\\\\", "new prompt pass"))): y = s[f"{N}|{v}"]["tok_s"]; a.bar(g + .28 * (j - 1), y / b, .26, facecolor="white", edgecolor=c, hatch=h, label=l if g == 0 else None); a.text(g + .28 * (j - 1), y / b + .015, f"{y:.0f}", ha="center", fontsize=11)
a.set_xticks((0, 1), ("one channel", "8 units")); a.set_ylim(0, 1.75); a.set_ylabel("speed against Run 47 (bars: words/s)"); a.set_title("(c) Reading the prompt [sim]"); a.legend(frameon=False, fontsize=11, loc="upper left")
for a in ax: a.spines[["top", "right"]].set_visible(False); a.grid(axis="y", color="#e5e5e5"); a.set_axisbelow(True)
ax[0].set_xlim(250, 372); plt.tight_layout(); plt.savefig(f"{H}/R51_2_prompt_budget.png", dpi=170)
