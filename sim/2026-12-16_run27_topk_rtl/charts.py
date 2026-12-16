#!/usr/bin/env python3
"""Run 27 charts. R27_2: RTL top-K tracker on real head screens (inserts / reduce stalls vs the golden model, time budget
per token, planted-fault matrix) [sim]. R27_3: inserts per tile in the RTL reduce order (real screens, exact replay =
RTL insert count) [sim]."""
import os, json
import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 9, "hatch.linewidth": 0.6})
TEAL, ORANGE, MAROON = "#1b8db6", "#f2603d", "#a0526e"
A = json.load(open(f"{H}/analysis.json")); R = A["real"]
fig, ax = plt.subplots(1, 3, figsize=(12, 3.7), gridspec_kw=dict(width_ratios=[1.7, 1.1, 0.9]))
cs = [t for t in sorted(R, key=lambda t: (t.split("_")[-1], t.split("_")[-2], t)) if not t.endswith("_bb")]
x = np.arange(len(cs)); lab = [t.replace("real_", "").replace("_K512", "").replace("_K128", "") for t in cs]
ax[0].bar(x - 0.2, [R[t]["ins"] for t in cs], 0.4, color=TEAL, edgecolor="black", lw=0.4, label="heap inserts, RTL")
ax[0].bar(x + 0.2, [R[t]["g_ins"] for t in cs], 0.4, color="white", edgecolor=TEAL, hatch="///", lw=0.4, label="inserts, golden (row order)")
a2 = ax[0].twinx(); a2.plot(x, [R[t]["stall"] for t in cs], "o", color=ORANGE, ms=4, label="reduce stall cycles, RTL")
a2.plot(x, [R[t]["g_stall"] for t in cs], "x", color=MAROON, ms=4, label="stall, golden")
a2.set_ylabel("stall cycles per token"); ax[0].set_ylabel("inserts per token")
ax[0].set_xticks(x); ax[0].set_xticklabels(lab, rotation=60, ha="right", fontsize=6.5)
h1, l1 = ax[0].get_legend_handles_labels(); h2, l2 = a2.get_legend_handles_labels(); ax[0].legend(h1 + h2, l1 + l2, fontsize=6.5, loc="upper left")
ax[0].set_title("(a) 15 real head screens (K = 512 / 128)", fontsize=9)
G = A["real_groups"]; ks = ["S2.0 K=512 (normal)", "S2.0 Gumbel K=128", "N3.0 K=128"]; xx = np.arange(3)
fill = [G[k]["fill"][1] for k in ks]; hp = [G[k]["heapify"][1] for k in ks]; so = [G[k]["sort"][1] for k in ks]; st = [G[k]["stall"][1] for k in ks]
ax[1].bar(xx - 0.2, fill, 0.4, color="white", edgecolor="black", hatch="...", label="fill (hidden)")
ax[1].bar(xx - 0.2, hp, 0.4, bottom=fill, color=TEAL, edgecolor="black", label="heapify (hidden)")
ax[1].bar(xx - 0.2, so, 0.4, bottom=np.add(fill, hp), color=ORANGE, edgecolor="black", label="sorted output (exposed)")
ax[1].bar(xx + 0.2, st, 0.4, color="white", edgecolor=MAROON, hatch="///", label="reduce stall, all tiles (hidden)")
for i, k in enumerate(ks): ax[1].hlines([4418 if "S2" in k else 6443], i - 0.45, i + 0.45, color="black", lw=1.2, linestyles="--")
ax[1].set_xticks(xx); ax[1].set_xticklabels(["S2.0\nK 512", "S2.0 Gumbel\nK 128", "N3.0\nK 128"]); ax[1].set_ylabel("cycles per token (250 MHz)")
ax[1].legend(fontsize=6.5, loc="upper right"); ax[1].set_title("(b) tracker time per token (-- = one tile period)", fontsize=9)
F = A["faults"]; cases = sorted(next(iter(F.values()))); M = np.array([[1 if F[f][c] == "FAIL" else 0 for c in cases] for f in F])
ax[2].imshow(M, cmap=matplotlib.colors.ListedColormap(["#ffffff", ORANGE]), vmin=0, vmax=1, aspect="auto")
for i in range(M.shape[0]):
    for j in range(M.shape[1]): ax[2].text(j, i, "caught" if M[i, j] else "–", ha="center", va="center", fontsize=6.5)
ax[2].set_yticks(range(len(F))); ax[2].set_yticklabels([f"F{i+1}" for i in range(len(F))], fontsize=8)
ax[2].set_xticks(range(len(cases))); ax[2].set_xticklabels([c.replace("syn_", "") for c in cases], rotation=40, ha="right", fontsize=7)
ax[2].set_title("(c) planted faults (7 / 7 caught)", fontsize=9)
plt.tight_layout(); plt.savefig(f"{H}/R27_2_topk_rtl_results.png", dpi=170); plt.close()

PT = A["per_tile_inserts"]; fig, ax = plt.subplots(figsize=(7.5, 2.8))
sty = {"S2_K512": (TEAL, "S2.0 screen, K = 512 (normal mode)"), "S2G_K128": (ORANGE, "S2.0 + Gumbel keys, K = 128"), "N3_K128": (MAROON, "N3.0 screen, K = 128")}
for t, v in PT.items():
    k = "_".join(t.split("_")[-2:]); c, l = sty[k]; v = np.array(v)
    ax.step(np.arange(len(v)), np.maximum(v, 0.8), where="mid", color=c, lw=1.2, label=f"{l}: {v.sum()} inserts, {np.argmax(np.cumsum(v) >= 0.9 * v.sum())} tiles hold 90 %")
ax.set_yscale("log"); ax.set_xlabel("tile τ (1 024 vocabulary rows each, reduce order)"); ax.set_ylabel("heap inserts in the tile")
ax.set_xlim(-1, 149); ax.legend(fontsize=7); ax.set_title("Inserts per tile, real Qwen3-0.6B head screen, prompt 'en' position 37 [sim, exact replay = RTL count]", fontsize=9)
plt.tight_layout(); plt.savefig(f"{H}/R27_3_inserts_per_tile.png", dpi=170); plt.close(); print("charts ok")
