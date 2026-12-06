"""Run 5 charts (Zafri palette, Liberation Serif, hatched bars)."""
import json, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
import r5_holdout as H
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 12, "axes.spines.top": False, "axes.spines.right": False})
TEAL, TEAL_D, ORANGE, MAROON, CRIMSON, GREY = "#1b8db6", "#0d6f8c", "#f2603d", "#6b1030", "#c8174e", "#8a8a8a"
S = json.load(open("r5_summary.json")); D = H.load_all(); O = "/home/claude/day1/png/"
oth = {"h0": "h1", "h1": "h0"}
def ho(key_fmt):   # mean held-out KL over the two folds
    return float(np.mean([D[key_fmt.format(h=h)][f"kl_{oth[h]}"] for h in ("h0", "h1")]))
def ins(key_fmt): return float(np.mean([D[key_fmt.format(h=h)][f"kl_{h}"] for h in ("h0", "h1")]))
# ---- R5.3 held-out vs in-sample bars
Bs = [2.0, 2.5, 3.0, 3.5]; x = np.arange(len(Bs)); w = 0.26
uni = [np.mean([S["budget"][str(B)]["uniform"][h] for h in ("h0", "h1")]) for B in Bs]
ty = [ho(f"J|type|{{h}}|B{B}|cap8.0") for B in Bs]; la = [ho(f"J|layer|{{h}}|B{B}|cap8.0") for B in Bs]
tyi = [ins(f"J|type|{{h}}|B{B}|cap8.0") for B in Bs]; lai = [ins(f"J|layer|{{h}}|B{B}|cap8.0") for B in Bs]
fig, ax = plt.subplots(figsize=(9, 4.6))
ax.bar(x - w, uni, w, color="white", edgecolor=TEAL_D, hatch="///", label="best uniform format")
ax.bar(x, ty, w, color="white", edgecolor=MAROON, hatch="xx", label="per-type plan (held-out)")
ax.bar(x + w, la, w, color=ORANGE, edgecolor=ORANGE, label="per-layer × type plan (held-out)")
ax.scatter(x, tyi, marker="_", s=260, color="black", zorder=5, label="same plan, in-sample")
ax.scatter(x + w, lai, marker="_", s=260, color="black", zorder=5)
for i in range(len(Bs)):
    ax.text(x[i] + w, la[i] * 1.08, f"{(la[i]/uni[i]-1)*100:+.0f} %", ha="center", fontsize=11, color=CRIMSON)
ax.axhline(S["int4"]["all"], color=GREY, ls="--", lw=1); ax.text(3.45, S["int4"]["all"] * 1.07, "dense INT4 (4.0 b)", ha="right", fontsize=10, color=GREY)
ax.set_yscale("log"); ax.set_xticks(x); ax.set_xticklabels([f"B = {B} b/w" for B in Bs])
ax.set_ylabel("KL(FP ‖ cfg), held-out half"); ax.legend(frameon=False, fontsize=10, loc="upper right")
ax.set_title("Held-out (2-fold) KL at equal fetched bytes — GPT-2 124M, real weights, simulated datapath", fontsize=12)
fig.tight_layout(); fig.savefig(O + "R5_3_Heldout_Bars.png", dpi=200); plt.close(fig)
# ---- R5.4 Pareto under footprint caps
fig, ax = plt.subplots(figsize=(9, 5))
def series(cap, Bl):
    return [(B, ho(f"J|layer|{{h}}|B{B}|cap{cap}")) for B in Bl if f"J|layer|h0|B{B}|cap{cap}" in D]
for cap, col, mk, lab in ((8.0, ORANGE, "o", "per-layer plan, no cap (≤ 8 b/w stored)"), (5.0, CRIMSON, "s", "per-layer plan, stored ≤ 5 b/w"),
                          (4.0, MAROON, "D", "per-layer plan, stored ≤ 4 b/w (= INT4 footprint)")):
    s = series(cap, [2.0, 2.5, 3.0, 3.25, 3.5, 3.75])
    if cap == 4.0: s = [(2.0, ho("J|layer|{h}|B2.0|cap8.0")), (2.5, None)] + s       # B<=2.5 uncapped plans already store <= 4.3
    s = [p for p in s if p[1] is not None]
    ax.plot([p[0] for p in s], [p[1] for p in s], marker=mk, color=col, label=lab, lw=1.8)
for tag, keys, col, ls in (("uniform {4,skip}", ["S2.0", "S2.5", "S3.0", "S3.5"], TEAL, "--"), ("uniform nested {8,4,skip}", ["N3.0", "N3.5", "N4.0"], TEAL_D, ":")):
    ax.plot([H.R.BITS[k] for k in keys], [S["uniform"][k]["all"] for k in keys], color=col, ls=ls, marker="x", label=tag)
ax.scatter([4.0], [S["int4"]["all"]], marker="*", s=220, color="black", zorder=6, label="dense INT4")
ax.axhline(S["int4"]["all"], color=GREY, lw=0.8, ls="--")
ax.set_yscale("log"); ax.set_xlabel("fetched weight bits per weight (B)"); ax.set_ylabel("KL (held-out for plans; all 24 seqs for uniform)")
ax.set_title("Accuracy vs fetched bytes under a storage cap (GPT-2, measured KL, simulated datapath)", fontsize=12)
ax.legend(frameon=False, fontsize=9.5); fig.tight_layout(); fig.savefig(O + "R5_4_Footprint_Pareto.png", dpi=200); plt.close(fig)
# ---- R5.5 stability scatter
fig, axs = plt.subplots(1, 2, figsize=(10, 4.4))
for ax, (k, title, col) in zip(axs, (("probes", "(a) 48 per-matrix probes s(l,t)", ORANGE), ("menu", "(b) 52 isolated type × option KLs", TEAL_D))):
    a = np.array(S[k]["h0"]); b = np.array(S[k]["h1"])
    ax.scatter(a, b, s=22, color=col); lo = min(a.min(), b.min()) * 0.7; hi = max(a.max(), b.max()) * 1.4
    ax.plot([lo, hi], [lo, hi], color=GREY, lw=0.8, ls="--"); ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlabel("KL measured on half H0"); ax.set_ylabel("KL measured on half H1"); ax.set_title(title, fontsize=12)
    sp = S["stability"]["probe_spearman" if k == "probes" else "menu_spearman"]
    ax.text(0.04, 0.92, f"Spearman ρ = {sp:.3f}", transform=ax.transAxes, fontsize=11, color=CRIMSON)
fig.tight_layout(); fig.savefig(O + "R5_5_Stability.png", dpi=200); plt.close(fig)
# ---- R5.6 KL vs storage cap at B = 3.0
caps = [4.0, 4.5, 5.0, 5.5, 6.0, 8.0]
kh = [S["caps"][f"3.0|{c}"]["heldout"] for c in caps]; nn = [S["caps"][f"3.0|{c}"]["n_nested"] for c in caps]
st = [S["caps"][f"3.0|{c}"]["store"] for c in caps]
fig, ax = plt.subplots(figsize=(8.5, 4.4))
bars = ax.bar(range(len(caps)), kh, 0.6, color="white", edgecolor=ORANGE, hatch="\\\\\\")
for i in range(len(caps)):
    ax.text(i, kh[i] + 0.003, f"{kh[i]:.3f}\n{nn[i]:.0f}/48 nested", ha="center", fontsize=10)
ax.axhline(S["int4"]["all"], color=GREY, ls="--", lw=1); ax.text(-0.45, S["int4"]["all"] + 0.003, "dense INT4 at 4.0 b fetched", ha="left", fontsize=10, color=GREY)
ax.axhline(S["uniform"]["S3.0"]["all"], color=TEAL, ls=":", lw=1); ax.text(5.4, S["uniform"]["S3.0"]["all"] + 0.003, "uniform {4,skip} 3.0 b", ha="right", fontsize=10, color=TEAL)
ax.set_xticks(range(len(caps))); ax.set_xticklabels([f"≤ {c:g}" if c < 8 else f"none\n({st[i]:.1f})" for i, c in enumerate(caps)])
ax.set_xlabel("stored weight bits per weight (cap)"); ax.set_ylabel("held-out KL at B = 3.0 b fetched"); ax.set_ylim(0, 0.205)
ax.set_title("Footprint cap vs accuracy at a fixed 3.0 b/w fetch budget (GPT-2)", fontsize=12)
fig.tight_layout(); fig.savefig(O + "R5_6_Cap_Sweep.png", dpi=200); plt.close(fig)
print("charts ok")
