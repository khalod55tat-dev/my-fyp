"""Run 7 charts (matplotlib, Liberation Serif, palette teal/orange/maroon, hatched bars, heat maps)."""
import json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.colors import ListedColormap
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 10})
TEAL, ORANGE, MAROON, GREY = "#1b8db6", "#f2603d", "#a0526e", "#8a8a8a"
R = json.load(open("results_run7.json")); PX = json.load(open("proxy.json"))["e"]
GR = ["qkv", "o", "gu", "down"]; GL = {"qkv": "qkv", "o": "o", "gu": "gate;up", "down": "down"}
MENU = ["S2.0", "S2.5", "S3.0", "S3.5", "I4", "N3.0", "N3.5", "N4.0", "N5.0"]
# ---- R7.2 plan heat maps ----
plans = [(k, t) for k, t in (("L|layer|B2.5|cap8.0", "B = 2.5 b/w, no cap"), ("L|layer|B3.0|cap8.0", "B = 3.0 b/w, no cap (KV260)"),
                             ("L|layer|B3.5|cap8.0", "B = 3.5 b/w, no cap"), ("F2|floor|B3.5", "B = 3.5, low-bit floor (F2)"), ("L|layer|B3.0|cap5.0", "B = 3.0 b/w, 5 b/w cap (A7-Lite)")) if k in R]
cols = ["#f7c4c1", "#ef9a95", "#e0605a", "#b8322c", "#cfcfcf", "#c9e6f0", "#7fc1db", "#1b8db6", "#0d4f6c"]
fig, axs = plt.subplots(1, len(plans), figsize=(3.0 * len(plans), 5.2), sharey=True)
for ax, (k, t) in zip(np.atleast_1d(axs), plans):
    M = np.array([[MENU.index(R[k]["plan"][g][l]) for g in GR] for l in range(28)])
    ax.imshow(M, cmap=ListedColormap(cols), vmin=-.5, vmax=len(MENU) - .5, aspect="auto")
    for l in range(28):
        for j, g in enumerate(GR): ax.text(j, l, MENU[M[l, j]], ha="center", va="center", fontsize=6.5)
    ax.set_xticks(range(4)); ax.set_xticklabels([GL[g] for g in GR]); ax.set_title(f"{t}\nfetched {R[k]['b']:.2f} · stored {R[k]['store']:.2f}", fontsize=9)
np.atleast_1d(axs)[0].set_yticks(range(0, 28, 3)); np.atleast_1d(axs)[0].set_ylabel("layer")
plt.suptitle("Per-layer × type plans chosen by the 2-D knapsack (Qwen3-0.6B, real weights; S = {4,skip}, N = nested, I4 = dense INT4)", fontsize=10)
plt.tight_layout(); plt.savefig("R7_2_layer_plans.png", dpi=170); plt.close()
# ---- R7.3 KL vs fetched bits (held-out H1 and code) ----
fig, axs = plt.subplots(1, 2, figsize=(10, 4))
for ax, s in zip(axs, ("h1", "code")):
    for fam, opts, c, mk in (("uniform {4,skip}", ["S2.5", "S3.0", "S3.5"], ORANGE, "s"), ("uniform nested", ["N3.0", "N3.5"], TEAL, "o")):
        pts = [(R[f"U|{o}"]["b"], R[f"U|{o}"][f"kl_{s}"]) for o in opts if f"U|{o}" in R]
        if pts: ax.plot(*zip(*pts), marker=mk, color=c, label=fam)
    if "U|I4" in R: ax.scatter([4], [R["U|I4"][f"kl_{s}"]], marker="D", color="black", zorder=5, label="dense INT4 (RTN)")
    if "U|N4.0" in R: ax.plot([3.5, 4.0], [R["U|N3.5"][f"kl_{s}"], R["U|N4.0"][f"kl_{s}"]], color=TEAL, marker="o")
    pts = [(R[k]["b"], R[k][f"kl_{s}"]) for k in ("L|layer|B2.5|cap8.0", "L|layer|B3.0|cap8.0", "L|layer|B3.5|cap8.0") if k in R]
    if pts: ax.plot(*zip(*pts), marker="^", color=MAROON, lw=2, label="per-layer plan (no cap)")
    if "L|layer|B3.0|cap5.0" in R: ax.scatter([R["L|layer|B3.0|cap5.0"]["b"]], [R["L|layer|B3.0|cap5.0"][f"kl_{s}"]], marker="v", s=60, color=MAROON, facecolors="none", label="per-layer plan, 5 b/w cap")
    pts = [(R[k]["b"], R[k][f"kl_{s}"]) for k in ("L|layer|B2.5|cap8.0", "F2|floor|B3.0", "F2|floor|B3.5") if k in R]
    if len(pts) == 3: ax.plot(*zip(*pts), marker="*", color="#1d8c2a", lw=1.5, ls="--", ms=11, label="per-layer + low-bit floor (fix F2)")
    for k, lab, mk in (("T|B2.5|cap8.0", "per-type plan (Run 6)", "x"), ("T|B3.0|cap5.0", None, "x")):
        if k in R: ax.scatter([R[k]["b"]], [R[k][f"kl_{s}"]], marker=mk, color=GREY, s=50, label=lab)
    for k, lab, mk in (("G|I4", "GPTQ dense INT4", "D"), ("G|N3.0", "GPTQ nested N3.0", "P"), ("G|L|layer|B3.0|cap8.0", "GPTQ per-layer 3.0", "*"), ("G|S3.0", "GPTQ {4,skip} 3.0", "s")):
        if k in R: ax.scatter([R[k]["b"]], [R[k][f"kl_{s}"]], marker=mk, color="#6a3d9a", s=55, facecolors="none" if mk != "*" else None, label=lab)
    ax.set_yscale("log"); ax.set_xlabel("fetched bits per weight (layers)"); ax.set_ylabel("KL to FP (nats/token)")
    ax.set_title({"h1": "held-out WikiText-2 (H1)", "code": "domain shift (numpy code)"}[s]); ax.grid(alpha=.3)
axs[0].legend(fontsize=7.5, ncol=1)
plt.suptitle("Run 7: quality vs bytes, Qwen3-0.6B (measured, real weights, simulated datapath)", fontsize=11)
plt.tight_layout(); plt.savefig("R7_3_kl_vs_bits.png", dpi=170); plt.close()
# ---- R7.4 per-layer sensitivity: proxy (lines) + measured block probes (hatched bars) ----
fig, axs = plt.subplots(2, 1, figsize=(10, 5.6), sharex=True)
for g, c in zip(GR, (TEAL, ORANGE, MAROON, "black")):
    axs[0].plot(range(28), [PX[f"{l}.{g}"]["S2.0"] for l in range(28)], marker=".", color=c, label=GL[g])
axs[0].set_ylabel("proxy e (rel. output\nerror², {4,skip} 2 b)"); axs[0].legend(ncol=4, fontsize=8); axs[0].grid(alpha=.3)
w = 0.9
for j, (g, c, h) in enumerate(zip(GR, (TEAL, ORANGE, MAROON, GREY), ("//", "\\\\", "xx", ".."))):
    v = [R.get(f"P|b{b}|{g}|S2.0", {}).get("kl_h0", np.nan) for b in range(7)]
    axs[1].bar(np.arange(7) * 4 + 1.5 + (j - 1.5) * w, v, w, color="white", edgecolor=c, hatch=h, label=GL[g])
axs[1].set_ylabel("measured KL (H0)\n4-layer block at S2.0"); axs[1].set_xlabel("layer (bars = block of 4 layers)")
axs[1].legend(ncol=4, fontsize=8); axs[1].grid(alpha=.3, axis="y")
plt.suptitle("Per-layer sensitivity of Qwen3-0.6B: calibration proxy vs measured block probes", fontsize=11)
plt.tight_layout(); plt.savefig("R7_4_layer_sensitivity.png", dpi=170); plt.close()
# ---- R7.5 predicted vs measured (additive model) ----
fig, ax = plt.subplots(figsize=(4.8, 4.2))
for k, v in R.items():
    if "pred" in v and "kl_h0" in v and not k.startswith("G|"):
        c = MAROON if k.startswith("L|") else (GREY if k.startswith("T|") else TEAL)
        ax.scatter(v["pred"], v["kl_h0"], color=c, s=30); ax.annotate(k.split("|")[1] if not k.startswith("L|") else k[8:].replace("|cap8.0", "").replace("|cap5.0", " c5"), (v["pred"], v["kl_h0"]), fontsize=7)
lim = [0.05, 2]; ax.plot(lim, lim, "k--", lw=.8); ax.set_xscale("log"); ax.set_yscale("log")
ax.set_xlabel("predicted KL (additive, calibrated proxy)"); ax.set_ylabel("measured KL (H0)"); ax.set_title("Additive KL model check", fontsize=10); ax.grid(alpha=.3)
plt.tight_layout(); plt.savefig("R7_5_pred_vs_meas.png", dpi=170); plt.close(); print("charts ok")
