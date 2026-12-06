"""Run 8 charts (matplotlib, Liberation Serif, teal/orange/maroon, hatched bars): R8_2 widths, R8_3 dispatch, R8_4 AXI/plan."""
import json, os, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11})
TEAL, ORG, MAR = "#1b8db6", "#f2603d", "#a0526e"
A = json.load(open(f"{HERE}/analysis.json")); B = json.load(open(f"{HERE}/balance.json"))
# R8_2 widths
sig = ["acc0", "acc1", "a", "s8·a", "y (tile)"]
real = [A["widths_real"][k] for k in ("max_acc0", "max_acc1", "max_a", "max_term", "max_y")]
worst = [A["widths_worst"][k] for k in ("acc0", "acc1", "a", "term", "y_dIn4096")]
spec = [20, 20, 27, 48, 32]
f, ax = plt.subplots(figsize=(7.5, 3.6)); xx = np.arange(5); w = .27
ax.bar(xx - w, real, w, color=TEAL, hatch="//", edgecolor="k", label="real Qwen3 max [meas]")
ax.bar(xx, worst, w, color=ORG, hatch="\\\\", edgecolor="k", label="worst case, d_in 4096 [analytic]")
ax.bar(xx + w, spec, w, color="white", hatch="..", edgecolor=MAR, label="A3.1 register / port width")
for i, (r, wc, s) in enumerate(zip(real, worst, spec)):
    if wc > s: ax.annotate("32-b reduce\noverflows", (i + w, wc + 1), ha="center", color=MAR, fontsize=10, fontweight="bold")
ax.set_xticks(xx); ax.set_xticklabels(sig); ax.set_ylabel("signed bits"); ax.set_ylim(0, 56); ax.legend(fontsize=9, frameon=False, loc="upper left")
ax.set_title("R8.2  Datapath widths: real vs worst case vs A3.1"); plt.tight_layout(); plt.savefig(f"{HERE}/R8_2_widths.png", dpi=200); plt.close()
# R8_3 dispatch
grp = ["qkv", "o", "gu", "down", "all"]
f, axs = plt.subplots(1, 3, figsize=(10, 3.4), sharey=True)
for ax, p in zip(axs, ("N3.0", "N3.5", "S2.5")):
    v = B[p]; xx = np.arange(5)
    for k, (pol, c, h, lab) in enumerate((("P0_tile_barrier", ORG, "//", "per-tile barrier (A3.1)"), ("P1_matrix_barrier", TEAL, "\\\\", "matrix barrier (Run 8)"), ("P2_lpt", MAR, "..", "+ LPT"))):
        ax.bar(xx + (k - 1) * .27, [100 * v[g][pol] for g in grp], .27, color=c, hatch=h, edgecolor="k", label=lab)
    ax.set_xticks(xx); ax.set_xticklabels(grp); ax.set_ylim(80, 101); ax.set_title(p)
axs[0].set_ylabel("slice efficiency (%)"); f.legend(*axs[0].get_legend_handles_labels(), fontsize=9, frameon=False, loc="lower center", ncol=3)
f.suptitle("R8.3  4-slice group dispatch on real Qwen3 activations [sim, unit-level]"); plt.tight_layout(rect=(0, .08, 1, 1)); plt.savefig(f"{HERE}/R8_3_dispatch.png", dpi=200); plt.close()
# R8_4 AXI read size + plan entries
pts = ["N3.0", "N3.5", "S2.5", "D4"]; grp4 = ["qkv", "o", "gu", "down"]
f, axs = plt.subplots(1, 2, figsize=(10, 3.4))
for k, (p, c, h) in enumerate(zip(pts, (TEAL, MAR, ORG, "white"), ("//", "..", "\\\\", "xx"))):
    axs[0].bar(np.arange(4) + (k - 1.5) * .2, [A["points"][p]["groups"][g]["bytes_per_txn"] for g in grp4], .2, color=c, hatch=h, edgecolor="k", label=p)
    axs[1].bar(np.arange(4) + (k - 1.5) * .2, [A["points"][p]["groups"][g]["entries_max"] for g in grp4], .2, color=c, hatch=h, edgecolor="k", label=p)
for ax, t, yl in ((axs[0], "mean bytes per AXI read", "bytes"), (axs[1], "max plan entries per matrix (Plan RAM = 4096)", "entries")):
    ax.set_xticks(range(4)); ax.set_xticklabels(grp4); ax.set_title(t, fontsize=11); ax.set_ylabel(yl)
axs[0].axhline(4096, color="k", lw=.8, ls="--"); axs[0].set_ylim(0, 5000); axs[0].legend(fontsize=8, frameon=False, ncol=4, loc="upper center")
f.suptitle("R8.4  Burst sizes and plan depth, real Qwen3-0.6B, 2 tokens [sim, golden model]"); plt.tight_layout(); plt.savefig(f"{HERE}/R8_4_axi_plan.png", dpi=200); plt.close()
print("ok")
