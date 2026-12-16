#!/usr/bin/env python3
"""Run 26 charts. R26_2: RTL results (ORD 1 vs ORD 0 per run, attribution, model policies). R26_3: slice timelines of one
real matrix (layer-13 o, N3.0) under P0 / P1 / P3 from the unit-level model (tailmodel.py; simulated, model)."""
import os, json, sys
import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 9, "hatch.linewidth": 0.6})
TEAL, ORANGE, MAROON = "#1b8db6", "#f2603d", "#a0526e"
A = json.load(open(f"{H}/analysis.json")); TM = json.load(open(f"{H}/tailmodel.json"))
G = ["qkv", "o", "gate;up", "down"]; GK = {"qkv": "qkv", "o": "o", "gate;up": "gu", "down": "down"}

fig, ax = plt.subplots(1, 3, figsize=(11.5, 3.6), gridspec_kw=dict(width_ratios=[1.6, 1, 1.1]))
# (a) per-run cycle change
cs = A["cases"]; order = sorted(cs, key=lambda c: (G.index({"gu": "gate;up"}.get(c.split(".")[2], c.split(".")[2])), c))
col = {"qkv": TEAL, "o": ORANGE, "gu": MAROON, "down": "#555555"}; hat = {"N3.0": "", "N3.5": "///", "S2.5": "..."}
for i, c in enumerate(order):
    g = c.split(".")[2]; f = c.split(".", 4)[4]
    ax[0].bar(i, 100 * cs[c]["d"], color=col[g], hatch=hat.get(f, ""), edgecolor="black", lw=0.4)
ax[0].axhline(0, color="black", lw=0.6); ax[0].set_xticks([]); ax[0].set_ylabel("cycles, ORD 1 vs ORD 0 (%)")
ax[0].set_title("(a) every real run (layers 0/13/27 × format)", fontsize=9)
from matplotlib.patches import Patch
ax[0].legend([Patch(facecolor=col[k], edgecolor="black") for k in ("qkv", "o", "gu", "down")] +
             [Patch(facecolor="white", hatch=hat[k], edgecolor="black") for k in hat], ["qkv", "o", "gate;up", "down"] + list(hat),
             fontsize=7, ncol=2, loc="lower right")
# (b) imbalance before/after
x = np.arange(4); bg = A["by_group"]
ax[1].bar(x - 0.2, [100 * bg[g]["imb0"] for g in G], 0.4, color="white", edgecolor=ORANGE, hatch="///", label="imbalance, ORD 0")
ax[1].bar(x + 0.2, [100 * bg[g]["imb1"] for g in G], 0.4, color=TEAL, edgecolor="black", label="imbalance, ORD 1")
ax[1].plot(x, [100 * bg[g]["tail0"] for g in G], "k_", ms=18, mew=1.5, label="fixed tail (both)")
ax[1].set_xticks(x); ax[1].set_xticklabels(G); ax[1].set_ylabel("% of slice-cycles"); ax[1].legend(fontsize=7)
ax[1].set_title("(b) end-of-matrix attribution (RTL)", fontsize=9)
# (c) model policies
mb = TM["by_group"]; w = 0.2
for k, (p, lab, c, h) in enumerate((("P1", "largest-first after plan (= ORD 1)", TEAL, ""), ("P2", "oracle largest-first", "white", "///"),
                                     ("P3", "+ Stream-K tail split", ORANGE, ""), ("IDEAL", "perfect balance", "white", "..."))):
    ax[2].bar(x + (k - 1.5) * w, [100 * mb[GK[g]][p] for g in G], w, color=c, hatch=h, edgecolor="black", lw=0.4, label=lab)
ax[2].set_xticks(x); ax[2].set_xticklabels(G); ax[2].set_ylabel("cycles vs plan order (%)"); ax[2].axhline(0, color="k", lw=0.6); ax[2].set_ylim(-13, 0.5)
ax[2].legend(fontsize=6.5, loc="lower right"); ax[2].set_title(f"(c) unit model (fit r={TM['fit']['r']}, L={TM['fit']['L']})", fontsize=9)
plt.tight_layout(); plt.savefig(f"{H}/R26_2_dispatch_order.png", dpi=170); plt.close()

# R26_3: timelines from the model
import tailmodel as T
case = "en.13.o.t1.N3.0"; m = T.load(case); r, L = TM["fit"]["r"], TM["fit"]["L"]
def timeline(pol):
    ub, nu, av, pd = m["ub"], m["nu"], m["avail"], m["plan_done"]
    free = [0.0] * 4; idle = [True] * 4; segs = []; left = list(range(nu)); t_scan = pd + nu + 1
    while left:
        s = int(np.argmin(free)); t = free[s]
        if pol != "P0" and max(t, av[left[0]]) >= t_scan: u = max(left, key=lambda k: (ub[k], -k)); t = max(t, t_scan)
        else: u = left[0]
        t = max(t, av[u]); lat = L if (t > free[s] + 1e-9 or idle[s]) else 0
        segs.append((s, t + lat, ub[u] / r, u)); free[s] = t + lat + ub[u] / r; idle[s] = False; left.remove(u)
    split = []
    if pol == "P3":
        for _ in range(16):
            sf = int(np.argmin(free)); sl = int(np.argmax(free)); rem = free[sl] - free[sf]
            if rem / 2 - (L + 64 / r) / 2 <= 32: break
            give = (rem - (L + 64 / r)) / 2; split.append((sf, free[sf] + L, 64 / r + give)); free[sl] -= give; free[sf] += L + 64 / r + give
    return segs, split, max(free)
fig, ax = plt.subplots(3, 1, figsize=(7.2, 4.4), sharex=True)
for a, (pol, tt) in zip(ax, (("P0", "plan order (ORD 0)"), ("P1", "largest unit first once the plan is complete (ORD 1)"), ("P3", "ORD 1 + Stream-K split of the tail (model only)"))):
    segs, split, mk = timeline(pol)
    for s, t0, d, u in segs:
        a.broken_barh([(t0, d)], (s - 0.4, 0.8), facecolors=TEAL if u % 2 else "#8cc8de", edgecolor="black", lw=0.4)
        if d > 500: a.text(t0 + d / 2, s, str(u), ha="center", va="center", fontsize=6)
    for s, t0, d in split: a.broken_barh([(t0, d)], (s - 0.4, 0.8), facecolors=ORANGE, edgecolor="black", lw=0.4)
    a.axvline(mk, color=MAROON, lw=1.2); a.text(mk, 3.55, f" end {mk:.0f}", color=MAROON, fontsize=7, va="top")
    a.set_yticks(range(4)); a.set_yticklabels([f"slice {k}" for k in range(4)], fontsize=7); a.set_ylim(-0.6, 3.6)
    a.set_title(tt, fontsize=8.5, loc="left")
ax[-1].set_xlabel("cycle (unit-level model, real layer-13 o N3.0 unit sizes; numbers = unit index; before the 519-cycle tail)")
plt.tight_layout(); plt.savefig(f"{H}/R26_3_slice_timeline.png", dpi=170); plt.close(); print("charts ok")
