"""Run 40 charts: R40_2 (packets: link bytes, tok/s vs link rate), R40_3 (link formats and column split, quality).
usage (repo root): python3 sim/2026-12-26_run40_nm3_a4/charts.py"""
import os, json, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(f"{HERE}/analysis.json"))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11})
TEAL, ORANGE, MAROON, GREY, NAVY = "#1b8db6", "#f2603d", "#a0526e", "#8c8c8c", "#2f4b7c"
VC = {"P0": GREY, "P1": TEAL, "P2": NAVY, "P3": ORANGE, "P4": MAROON}; HT = {"P0": "", "P1": "//", "P2": "\\\\", "P3": "xx", "P4": ".."}
V = list(VC)

fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))
models = ["Qwen3-0.6B", "Qwen3-4B", "Qwen3-8B"]; x = np.arange(3); w = 0.16
for i, v in enumerate(V):
    mb = [A["main"][f"{m}|512|8"][v]["MB"] for m in models]
    b = ax[0].bar(x + (i - 2) * w, mb, w, color="white", edgecolor=VC[v], hatch=HT[v], lw=1.4, label=v)
    for xx, val in zip(x + (i - 2) * w, mb): ax[0].text(xx, val + 0.15, f"{val:.1f}", ha="center", fontsize=8)
ax[0].set_xticks(x, models); ax[0].set_ylabel("link MB per token"); ax[0].set_title("(a) link bytes per token, N = 8 [sim]")
ax[0].set_ylim(0, 16); ax[0].legend(ncol=5, fontsize=9, frameon=False, loc="upper left")
for j, (m, rtt) in enumerate([("Qwen3-0.6B", 100), ("Qwen3-0.6B", 1000)]):
    rates = [2, 4, 8, 16.2, 32, 64]
    for v in V:
        t = [A["sweep"][f"{m}|{r}|{rtt}"][v] for r in rates]
        ax[1 + j].plot(rates, t, "-o", color=VC[v], ms=4, lw=1.6, label=v)
    ax[1 + j].axhline(A["main"][f"{m}|512|8"]["P0"]["nolink"], color="k", ls=":", lw=1); ax[1 + j].text(2.1, A["main"][f"{m}|512|8"]["P0"]["nolink"] + 3, "no link", fontsize=9)
    ax[1 + j].set_xscale("log", base=2); ax[1 + j].set_xticks(rates, [str(r) for r in rates]); ax[1 + j].set_xlabel("host link rate (GB/s)")
    ax[1 + j].set_ylabel("tok/s"); ax[1 + j].set_title(f"({'bc'[j]}) {m}, N = 8, RTT {rtt} ns [sim]"); ax[1 + j].grid(alpha=.3)
ax[1].legend(fontsize=9, frameon=False)
fig.tight_layout(); fig.savefig(f"{HERE}/R40_2_a4_packets.png", dpi=150); plt.close(fig)

fig, ax = plt.subplots(1, 3, figsize=(16, 4.6))
Y = A["ynarrow"]; vs = list(Y); x = np.arange(len(vs))
for k, (s, col, h) in enumerate([("wiki", TEAL, "//"), ("code", ORANGE, "\\\\")]):
    ax[0].bar(x + (k - .5) * .38, [Y[v][s]["kl"] for v in vs], .38, color="white", edgecolor=col, hatch=h, lw=1.4, label=s)
    ax[1].bar(x + (k - .5) * .38, [Y[v][s]["kl_a8"] for v in vs], .38, color="white", edgecolor=col, hatch=h, lw=1.4, label=s)
for a, t in ((ax[0], "(a) KL(FP || variant), FP weights + INT8 x [meas]"), (ax[1], "(b) KL(A8 || variant); dotted = fp32 last-bit noise (E1c) [meas]")):
    a.set_xticks(x, vs, rotation=30, ha="right"); a.set_title(t, fontsize=11); a.legend(frameon=False, fontsize=9); a.grid(axis="y", alpha=.3)
ax[1].axhline(A["ydiag"]["mean"]["A8-jit"], color="k", ls=":", lw=1.2)
C = A["colsplit"]; cv = list(C); x2 = np.arange(len(cv))
for k, (s, col, h) in enumerate([("wiki", TEAL, "//"), ("code", ORANGE, "\\\\")]):
    ax[2].bar(x2 + (k - .5) * .38, [C[v][s]["kl"] for v in cv], .38, color="white", edgecolor=col, hatch=h, lw=1.4, label=s)
    for xx, v in zip(x2 + (k - .5) * .38, cv): ax[2].text(xx, C[v][s]["kl"] + .003, f"{C[v][s]['kl']:.3f}", ha="center", fontsize=8)
ax[2].set_xticks(x2, cv); ax[2].set_title("(c) N3.0 weights: o / down split by input columns (8 units) [meas]", fontsize=11)
ax[2].set_ylabel("KL(FP || variant)"); ax[2].legend(frameon=False, fontsize=9); ax[2].grid(axis="y", alpha=.3)
fig.tight_layout(); fig.savefig(f"{HERE}/R40_3_a4_quality.png", dpi=150); plt.close(fig); print("ok")
