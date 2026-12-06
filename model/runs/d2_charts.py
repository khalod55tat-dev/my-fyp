"""Day-2 charts from results_day2.json (Zafri palette, Liberation Serif, hatched bars)."""
import json, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt, numpy as np
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 12, "axes.spines.top": False, "axes.spines.right": False})
R = json.load(open("/home/claude/day1/model/results_day2.json")); OUT = "/home/claude/day1/png/"
TEAL, ORANGE, CRIMSON, MAROON, GREY, PURPLE = "#1b8db6", "#f2603d", "#c8174e", "#6b1030", "#8a8a8a", "#9b3fe0"
def g(k, m="kl"): return R[k][m] if k in R else np.nan
Bs = [4.0, 3.0, 2.5, 2.0, 1.5]
series = [("{4-b, skip}", lambda B: "int4" if B == 4 else f"T4S_B{B}", TEAL, "o"),
          ("{4-b, 2-b, skip}, r = 0.5", lambda B: "int4" if B == 4 else f"T42S_B{B}_r0.5", MAROON, "s"),
          ("{8-b, 4-b, skip}, r = 0.25", lambda B: f"T84S_B{B}_r0.25", ORANGE, "^"),
          ("{8-b, 4-b, skip}, r = 0.5", lambda B: f"T84S_B{B}_r0.5", CRIMSON, "v")]
# C1: KL vs budget (+ envelope of the best r per budget for {8,4,skip})
def best84(B, m="kl"):
    ks = [k for k in R if k.startswith(f"T84S_B{B}_r") and "hwc" not in k]
    return min(ks, key=lambda k: R[k]["kl"]) if ks else None
Bx = [6.0, 5.0, 4.0, 3.5, 3.0, 2.5, 2.0, 1.5]
fig, ax = plt.subplots(figsize=(7.5, 4.6))
for nm, k, c, m in series[:3]:
    ax.plot(Bs, [g(k(B)) for B in Bs], marker=m, color=c, lw=2, ms=7, label=nm)
xs = [B for B in Bx if best84(B)]; ax.plot(xs, [g(best84(B)) for B in xs], marker="D", color=CRIMSON, lw=2.5, ms=7, label="{8-b, 4-b, skip}, best tested r")
t4 = [B for B in Bx if B < 4 and f"T4S_B{B}" in R]
ax.axhline(g("int4"), color=GREY, ls="--", lw=1); ax.text(6.0, g("int4") * 1.1, "dense INT4 (4.0 b)", color=GREY, fontsize=11)
ax.axhline(g("int8"), color=GREY, ls=":", lw=1); ax.text(6.0, g("int8") * 1.15, "dense INT8 (8.0 b)", color=GREY, fontsize=11)
ax.set_yscale("log"); ax.set_xlabel("Weight bits fetched per column, B"); ax.set_ylabel("KL(FP ‖ config), log scale")
ax.invert_xaxis(); ax.legend(frameon=False, fontsize=10, loc="upper left"); ax.grid(axis="y", alpha=.3, which="both")
fig.tight_layout(); fig.savefig(OUT + "C2_1_KL_vs_budget.png", dpi=200); plt.close(fig)
# C2: top-1 hatched bars at B = 4, 3, 2
fig, ax = plt.subplots(figsize=(7.5, 4.2)); bw = 0.2; X = np.arange(3); hat = ["//", "\\\\", "xx", ".."]
for i, (nm, k, c, m) in enumerate(series):
    v = [g(k(B), "agree") * 100 for B in (4.0, 3.0, 2.0)]
    b = ax.bar(X + (i - 1.5) * bw, v, bw, color="white", edgecolor=c, hatch=hat[i], lw=1.5, label=nm)
    for xx, vv in zip(X + (i - 1.5) * bw, v):
        if not np.isnan(vv): ax.text(xx, vv + 1, f"{vv:.0f}", ha="center", fontsize=9)
ax.set_xticks(X); ax.set_xticklabels(["B = 4.0", "B = 3.0", "B = 2.0"]); ax.set_ylabel("Top-1 agreement with FP (%)")
ax.set_ylim(0, 100); ax.legend(frameon=False, fontsize=10, ncol=2, loc="upper right")
fig.tight_layout(); fig.savefig(OUT + "C2_2_top1_bars.png", dpi=200); plt.close(fig)
# C3: selector comparison
fig, ax = plt.subplots(figsize=(7.5, 3.8)); lab = ["|x| log-bin (Ckt-1)", "|x|·‖W_j‖ exact (WINA)", "log-bin + pow2 norm offset"]
cols = [TEAL, PURPLE, ORANGE]; keys = [("T4S_B3.0", "T4S_B3.0_wina", "T4S_B3.0_hwc"), ("T4S_B2.0", "T4S_B2.0_wina", "T4S_B2.0_hwc"),
                                        ("T84S_B3.0_r0.25", None, "T84S_B3.0_r0.25_hwc")]
grp = ["{4,skip} B=3.0", "{4,skip} B=2.0", "{8,4,skip} B=3.0"]
for i in range(3):
    v = [g(keys[j][i]) if keys[j][i] else np.nan for j in range(3)]
    ax.bar(np.arange(3) + (i - 1) * 0.25, v, 0.25, color="white", edgecolor=cols[i], hatch=hat[i], lw=1.5, label=lab[i])
    for xx, vv in zip(np.arange(3) + (i - 1) * 0.25, v):
        if not np.isnan(vv): ax.text(xx, vv * 1.02, f"{vv:.2f}", ha="center", fontsize=9)
ax.set_xticks(range(3)); ax.set_xticklabels(grp); ax.set_ylabel("KL (lower is better)"); ax.legend(frameon=False, fontsize=10)
fig.tight_layout(); fig.savefig(OUT + "C2_3_selector.png", dpi=200); plt.close(fig)
# C4: per-matrix-type sensitivity
typ = ["attn.c_attn", "attn.c_proj", "mlp.c_fc", "mlp.c_proj"]
v = [g(f"only_{t}_T4S_B2.0") for t in typ]
fig, ax = plt.subplots(figsize=(7.5, 3.6))
ax.bar(range(4), v, 0.55, color="white", edgecolor=MAROON, hatch="//", lw=1.5)
for i, vv in enumerate(v): ax.text(i, vv * 1.02, f"{vv:.3f}", ha="center", fontsize=10)
ax.axhline(g("int4"), color=GREY, ls="--", lw=1); ax.text(2.5, g("int4") * 1.15, "all dense\nINT4", color=GREY, fontsize=9, ha="center")
ax.set_xticks(range(4)); ax.set_xticklabels(["QKV (c_attn)", "attn out (c_proj)", "MLP up (c_fc)", "MLP down (c_proj)"])
ax.set_ylabel("KL"); ax.set_title("{4-b, skip} at B = 2.0 on ONE matrix type; others dense INT4", fontsize=12)
fig.tight_layout(); fig.savefig(OUT + "C2_4_type_sensitivity.png", dpi=200); plt.close(fig)
print("charts ok")
