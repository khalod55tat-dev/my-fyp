"""Figure R52.1: quality against speed of the board formats, and quality per kind of text."""
import json, os, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 12}); T, O, M = "#1b8db6", "#f2603d", "#a0526e"
S = json.load(open(f"{H}/stats_fresh.json"))["formats"]; C = json.load(open(f"{H}/speed52_plain.json"))["layer_mean"]; sp = {"i4": 1.0, "a27": C["4"][0] / C["27"][0], "a33": C["4"][0] / C["33"][0]}; sp["a30"] = C["4"][0] / json.load(open(f"{H}/speed52_plain30.json"))["layer_mean"]["30"][0]; lab = {"a30": "3.0 bits", "i4": "INT4", "a27": "2.7 bits", "a33": "3.3 bits"}
fig, (a, b) = plt.subplots(1, 2, figsize=(12, 4.6), gridspec_kw=dict(width_ratios=(1.15, 1)))
for s, c, n in (("", T, "plain codes (as in the board test)"), ("up", O, "tuned codes, first word exact (same cycles)")):
    k = ("i4", "a33", "a30", "a27") if s else ("i4", "a33", "a27"); x = [sp[i] for i in k]; y = [S[i + s]["kl"] for i in k]; e = np.array([[S[i + s]["kl"] - S[i + s]["kl_ci"][0], S[i + s]["kl_ci"][1] - S[i + s]["kl"]] for i in k]).T; a.errorbar(x, y, e, color=c, marker="o", ms=8, lw=1.6, capsize=4, label=n)
    for i, (u, v) in enumerate(zip(x, y)): a.annotate(lab[k[i]], (u, v), textcoords="offset points", xytext={("", "a33"): (10, 20), ("up", "a27"): (11, -10)}.get((s, k[i]), (9, 6) if s == "" else (-8, -22)), color=c)
a.set_xlabel("speed of a whole layer on the board core, INT4 = 1 [simulated]"); a.set_ylabel("KL to full precision, lower is better [measured]"); a.set_xlim(.96, 1.4); a.set_ylim(0, None); a.axhline(S["i4up"]["kl"], color=O, lw=1, ls=":"); a.grid(alpha=.3); a.legend(loc="upper right", frameon=False); a.set_title("(a) Quality against speed", loc="left")
ks = list(S["i4"]["kl_kind"]); w = .13; V = (("i4", T, ""), ("i4up", T, "//"), ("a27", O, ""), ("a27up", O, "//"), ("a33", M, ""), ("a33up", M, "//"))
for j, (v, c, h) in enumerate(V): b.bar(np.arange(len(ks)) + (j - 2.5) * w, [S[v]["kl_kind"][k] for k in ks], w * .92, color=c if not h else "white", edgecolor=c, hatch=h, lw=1.2, label=lab[v.removesuffix("up")] + (" tuned" if h else ""))
b.set_xticks(range(len(ks)), [dict(wiki="Wikipedia", code="source code", notes="technical notes").get(k, k) for k in ks]); b.set_ylabel("KL to full precision [measured]"); b.grid(axis="y", alpha=.3); b.set_axisbelow(True); b.legend(ncol=3, frameon=False, fontsize=10, loc="upper center"); b.set_ylim(0, 1.25 * max(S[v]["kl_kind"][k] for v, _, _ in V for k in ks)); b.set_title("(b) By kind of text", loc="left")
for x in (a, b): x.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(f"{H}/R52_1_board_quality.png", dpi=170)
