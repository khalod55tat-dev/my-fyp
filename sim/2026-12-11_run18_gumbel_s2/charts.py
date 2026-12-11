"""Run 18 charts: R18_2 rank CCDF of the Gumbel winner in the perturbed screen order, R18_3 P(differ) vs K,
R18_4 trace-log diff maps for the three planted faults. usage: python3 sim/2026-12-11_run18_gumbel_s2/charts.py"""
import os, json, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11})
TEAL, ORANGE, MAROON = "#1b8db6", "#f2603d", "#a0526e"; COL = {"N3.0": TEAL, "S2.5": MAROON, "S2.0": ORANGE}
G = json.load(open(f"{HERE}/gumbel_s2.json")); RK = np.load(f"{ROOT}/work/run18/ranks.npz")
# R18_2
fig, axs = plt.subplots(1, 3, figsize=(13, 4.2), sharey=True)
for ax, T in zip(axs, G["T"]):
    for s in G["screens"]:
        r = RK[f"{s}_{T}"]; n = len(r); xs = np.unique(r); cc = np.array([(r >= x).mean() for x in xs])
        ax.step(xs + 1, cc, where="post", color=COL[s], lw=2, label=f"{s} (max rank {r.max()})")
    for K in (32, 128, 512): ax.axvline(K, color="grey", ls="--", lw=0.8); ax.text(K * 1.05, 0.6, f"K={K}", color="grey", fontsize=9)
    ax.axhline(1 / n, color="k", ls=":", lw=0.8); ax.text(1900, 1.4 / n, "1 / draws", fontsize=9, ha="right")
    ax.set_xscale("log"); ax.set_yscale("log"); ax.set_xlim(1, 2000); ax.set_title(f"T = {T}"); ax.set_xlabel("rank + 1 of the Gumbel winner in the perturbed screen order")
    ax.legend(fontsize=9, loc="lower left"); ax.grid(alpha=0.3)
axs[0].set_ylabel("fraction of draws with rank ≥ x")
fig.suptitle(f"Gumbel mode: where the full-vocabulary winner sits in the tracker's order ({G['positions']} positions × {G['draws_per_pos']} draws) [meas]", fontsize=12)
fig.tight_layout(); fig.savefig(f"{HERE}/R18_2_rank_ccdf.png", dpi=160); plt.close(fig)
# R18_3: how deep the winner can sit (max and p99.9 rank) vs the tracker size K
fig, ax = plt.subplots(figsize=(10, 4.2)); w = 0.26; hatch = {"N3.0": "//", "S2.5": "..", "S2.0": "xx"}
for j, s in enumerate(G["screens"]):
    for t, T in enumerate(G["T"]):
        r = G["res"][f"{s}|{T}"]; x = t + (j - 1) * w
        ax.bar(x, r["rank_max"] + 1, w * 0.9, color=COL[s], hatch=hatch[s], edgecolor="k", lw=0.5, alpha=0.85, label=(s if t == 0 else None))
        ax.scatter([x], [r["rank_p999"] + 1], marker="D", color="k", s=18, zorder=3, label=("p99.9 rank" if (t == 0 and j == 0) else None))
        ax.text(x, r["rank_max"] + 1.6, f"{r['rank_max']}\n({r['miss_32']} > K32)" if r['miss_32'] else f"{r['rank_max']}", ha="center", fontsize=8)
for K, ls in ((32, "--"), (64, ":"), (128, "-.")): ax.axhline(K, color="grey", ls=ls, lw=1); ax.text(2.55, K * 1.04, f"K = {K}", fontsize=9, color="grey", ha="right")
ax.set_xticks(range(len(G["T"]))); ax.set_xticklabels([f"T = {T}" for T in G["T"]]); ax.set_ylim(0, 140)
ax.set_ylabel("rank of the Gumbel winner (max over draws)"); ax.legend(fontsize=9, loc="upper left", ncol=4)
nd = G["res"]["S2.0|1.0"]["n"]
ax.set_title(f"Deepest Gumbel winner per screen and T ({nd:,} draws each): S2.0 needs K ≥ 64, K = 128 leaves 2.8× margin [meas]", fontsize=11)
ax.grid(alpha=0.3, axis="y"); fig.tight_layout(); fig.savefig(f"{HERE}/R18_3_rank_vs_K.png", dpi=160); plt.close(fig)
# R18_4
if os.path.exists(f"{HERE}/trace_hash.json"):
    TH = json.load(open(f"{HERE}/trace_hash.json")); base = TH["prompts"]["A"]["log"]
    fz = list(TH.get("faults_logs", {}).keys())
    if fz:
        fig, axs = plt.subplots(1, len(fz), figsize=(13, 4.4), sharey=True)
        for ax, f in zip(np.atleast_1d(axs), fz):
            M = np.array([[a != b for a, b in zip(x["words"], y["words"])] for x, y in zip(base, TH["faults_logs"][f])], float)
            ax.imshow(M, aspect="auto", cmap=matplotlib.colors.ListedColormap(["#ffffff", ORANGE]), vmin=0, vmax=1, interpolation="nearest")
            ax.set_xticks([0, 5, 13, 20, 27, 28, 29]); ax.set_xticklabels(["L0", "L5", "L13", "L20", "L27", "HEAD", "tok"], fontsize=8, rotation=45)
            r = TH["faults"][f]; ax.set_title(f"{f}: first diff {r['first_diff']['name'] + ' at step ' + str(r['first_diff']['step']) if r['first_diff'] else 'none (absorbed by q8)'}; tokens {'same' if r['tokens_equal'] else 'differ'}", fontsize=10)
            ax.set_xticks(np.arange(-.5, 30, 1), minor=True); ax.set_yticks(np.arange(-.5, len(M), 1), minor=True); ax.grid(which="minor", color="#dddddd", lw=0.4)
        np.atleast_1d(axs)[0].set_ylabel("decode step (prompt A)")
        fig.suptitle("Trace log (30 words per token) vs golden under four planted faults (prompt A): orange = word differs [meas, golden model]", fontsize=12)
        fig.tight_layout(); fig.savefig(f"{HERE}/R18_4_trace_faults.png", dpi=160); plt.close(fig)
print("charts ok")
