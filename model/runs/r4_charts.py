"""Run 4 charts (Zafri palette, Liberation Serif): R4.3 isolated KL vs bits per type, R4.4 layer x type heat map,
R4.5 measured KL per budget (uniform vs per-type vs per-layer), R4.6 predicted vs measured (additivity)."""
import json, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 12, "axes.spines.top": False, "axes.spines.right": False})
TEAL, TEAL_D, ORANGE, CRIMSON, MAROON, PURPLE, GREEN = "#1b8db6", "#0d6f8c", "#f2603d", "#c8174e", "#6b1030", "#9b3fe0", "#1d8c2a"
R = json.load(open("results_run4.json")); OUT = "/home/claude/day1/png/"
TY = ["qkv", "o", "fc", "down"]; COL = {"qkv": TEAL, "o": GREEN, "fc": PURPLE, "down": CRIMSON}
S = ["S1.5", "S2.0", "S2.5", "S3.0", "S3.5", "I4"]; N = ["N3.0", "N3.5", "N4.0", "N5.0", "N6.0", "I8"]
bits = lambda o: float(o[1:]) if o[0] in "SN" else float(o[1:])
# R4.3
fig, ax = plt.subplots(figsize=(7.2, 4.4))
for t in TY:
    ax.plot([bits(o) for o in S], [R[f"A|{t}|{o}"]["kl"] for o in S], "-o", color=COL[t], lw=2, ms=6, label=f"{t}: {{4,skip}} → INT4")
    ax.plot([bits(o) for o in N], [R[f"A|{t}|{o}"]["kl"] for o in N], "--s", color=COL[t], lw=1.5, ms=5, mfc="white", label=f"{t}: nested {{8,4,skip}} → INT8")
ax.set_yscale("log"); ax.set_xlabel("bits per weight of this matrix type (all 12 layers)"); ax.set_ylabel("KL to FP (others FP)")
ax.legend(fontsize=8.5, ncol=2, frameon=False); ax.grid(alpha=.3, which="both", lw=.5)
fig.tight_layout(); fig.savefig(OUT + "R4_3_type_curves.png", dpi=200); plt.close(fig)
# R4.4 heat map
H = np.array([[R[f"B|{l}|{t}|S2.0"]["kl"] for t in TY] for l in range(12)])
cm = LinearSegmentedColormap.from_list("z", ["#ffffff", "#f6d3c8", ORANGE, CRIMSON, MAROON])
fig, ax = plt.subplots(figsize=(4.6, 5.6))
im = ax.imshow(H, cmap=cm, aspect="auto", norm=matplotlib.colors.LogNorm(vmin=max(H.min(), 1e-4), vmax=H.max()))
for l in range(12):
    for k in range(4): ax.text(k, l, f"{H[l,k]:.3f}", ha="center", va="center", fontsize=8.5, color="white" if H[l, k] > np.sqrt(H.min() * H.max()) * 2 else "black")
ax.set_xticks(range(4), TY); ax.set_yticks(range(12), [f"L{l}" for l in range(12)]); ax.set_xlabel("matrix type"); ax.set_ylabel("layer")
fig.colorbar(im, ax=ax, fraction=.05, label="KL (one matrix at {4,skip} B = 2)")
fig.tight_layout(); fig.savefig(OUT + "R4_4_heatmap.png", dpi=200); plt.close(fig)
# R4.5 bars
Bs = [2.0, 2.5, 3.0, 3.5, 4.0]
def uni(B):
    c = [(R[k]["kl"], k.split("|")[1]) for k in (f"U|S{B}", f"U|N{B}") if k in R]
    if B == 4.0: c.append((R["all_I4"]["kl"], "I4"))
    return min(c)
U = [uni(B) for B in Bs]; g = lambda k, B: R.get(f"C+|{k}|B{B}", R[f"C|{k}|B{B}"])["kl"]
T = [g("type", B) for B in Bs]; L = [g("layer", B) for B in Bs]
x = np.arange(len(Bs)); w = .26
fig, ax = plt.subplots(figsize=(7.4, 4.2))
Uv = [u[0] for u in U]
ax.bar(x - w, Uv, w, color=TEAL, hatch="//", edgecolor="white", label="best uniform format")
ax.bar(x, T, w, color=ORANGE, hatch="..", edgecolor="white", label="per-type budget (4 budgets)")
ax.bar(x + w, L, w, color=CRIMSON, hatch="xx", edgecolor="white", label="per-layer × type budget (48)")
for i in range(len(Bs)):
    ax.text(x[i] - w, Uv[i] * 1.08, U[i][1], ha="center", fontsize=8)
ax.set_yscale("log"); ax.set_xticks(x, [f"B = {b}" for b in Bs]); ax.set_ylabel("KL to FP (measured)"); ax.legend(frameon=False, fontsize=9)
ax.grid(axis="y", alpha=.3, which="both", lw=.5); fig.tight_layout(); fig.savefig(OUT + "R4_5_alloc_bars.png", dpi=200); plt.close(fig)
# R4.6 predicted vs measured
fig, ax = plt.subplots(figsize=(4.8, 4.4))
for k, v in R.items():
    if "pred" not in v: continue
    c = TEAL if k.startswith("U") else (ORANGE if "type" in k else CRIMSON)
    ax.scatter(v["pred"], v["kl"], color=c, s=40, zorder=3)
lim = [0.01, 3]; ax.plot(lim, lim, "k--", lw=1); ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xlabel("predicted KL (sum of isolated)"); ax.set_ylabel("measured KL (joint run)")
for c, lab in ((TEAL, "uniform"), (ORANGE, "per-type"), (CRIMSON, "per-layer×type")): ax.scatter([], [], color=c, label=lab)
ax.legend(frameon=False, fontsize=9); ax.grid(alpha=.3, which="both", lw=.5)
fig.tight_layout(); fig.savefig(OUT + "R4_6_additivity.png", dpi=200); plt.close(fig)
print("charts ok")
