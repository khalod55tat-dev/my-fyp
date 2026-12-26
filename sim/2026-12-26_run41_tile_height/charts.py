"""Run 41 charts: R41_2 (tile height in the RTL: cycles, reads, small matrices).  usage: python3 charts.py (after analyse.py)"""
import os, json, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(f"{HERE}/analysis.json"))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11, "hatch.linewidth": 0.6})
TEAL, ORANGE, MAROON = "#1b8db6", "#f2603d", "#a0526e"
H = [1024, 512, 256, 128]
fig, ax = plt.subplots(1, 3, figsize=(15, 4.6))
# (a) L13 o: RTL vs model, relative to h = 1024
R = A["real"]; Mo = A["model_L13o"]
r0 = R["en.13.o.t1.N3.0.hs0"]["cycles"]; m0 = Mo["1024"]["t_done"]
rt = [R[f"en.13.o.t1.N3.0.hs{i}"]["cycles"] / r0 for i in range(4)]; md = [Mo[str(h)]["t_done"] / m0 for h in H]
x = range(4)
ax[0].bar([i - 0.2 for i in x], rt, 0.4, color="white", edgecolor=TEAL, hatch="///", label="RTL (tb_core41, Run-12 BFM)")
ax[0].bar([i + 0.2 for i in x], md, 0.4, color="white", edgecolor=ORANGE, hatch="\\\\\\", label="Run-39 cycle model")
for i in x: ax[0].text(i - 0.2, rt[i] + 0.005, f"{R[f'en.13.o.t1.N3.0.hs{i}']['cycles']}", ha="center", fontsize=8.5)
O = A.get("out", {})
o32 = [(i, O[f"en.13.o.t1.N3.0.hs{i}"]["32"]["cycles"] / r0) for i in x if "32" in O.get(f"en.13.o.t1.N3.0.hs{i}", {})]
if o32: ax[0].plot([p[0] - 0.2 for p in o32], [p[1] for p in o32], "D", color=MAROON, ms=7, label="RTL, 32 outstanding reads (> HP limit)")
ax[0].set_xticks(list(x)); ax[0].set_xticklabels([str(h) for h in H]); ax[0].set_ylim(0.85, 1.13)
ax[0].set_xlabel("tile height h (rows)"); ax[0].set_ylabel("matrix cycles / cycles at h = 1 024")
ax[0].set_title("(a) real L13 o (N3.0, 1 024 × 2 048), one unit [sim]"); ax[0].legend(fontsize=8.5, loc="upper left", ncol=1)
# (b) mean AXI read length vs h
Rd = A["reads"]
for name, col, mk in (("en.13.o.t1.N3.0", TEAL, "o"), ("syn_m1_d512", ORANGE, "s"), ("syn_m0_d256", MAROON, "^")):
    pts = sorted([(v["h"], v["mean_len"]) for k, v in Rd.items() if k.startswith(name) and "shift" not in k], reverse=True)
    if pts: ax[1].plot([str(p[0]) for p in pts], [p[1] for p in pts], marker=mk, color=col, label=name.replace("en.13.o.t1.", "real L13 o "))
for k, v in Rd.items():
    if k.startswith("en.") and not k.startswith("en.13.o"):
        ax[1].scatter([str(v["h"])], [v["mean_len"]], marker="x", color="k", s=30)
        ax[1].annotate(k.split(".t1")[0].replace("en.", "L"), (str(v["h"]), v["mean_len"]), fontsize=8, xytext=(4, 3), textcoords="offset points")
ax[1].set_ylim(0, 17); ax[1].set_xlabel("tile height h (rows)"); ax[1].set_ylabel("mean AXI read length (16-B beats)")
ax[1].set_title("(b) same bytes, shorter reads at small h [golden]"); ax[1].legend(fontsize=9, loc="lower left")
# (c) synthetic small matrices: cycles per job
S = A["syn"]; w = 0.26
for j, (b, col, hat) in enumerate((("syn_m0_d256", TEAL, "///"), ("syn_m1_d512", ORANGE, "\\\\\\"), ("syn_m3_d256", MAROON, "xxx"))):
    v = S.get(b, {}); ys = [v.get(str(h), {}).get("cycles", 0) for h in H]
    ax[2].bar([i + (j - 1) * w for i in range(4)], ys, w, color="white", edgecolor=col, hatch=hat, label=b + " (units/tile: " + ("2" if "d256" in b else "4") + ")")
ax[2].set_xticks(range(4)); ax[2].set_xticklabels([str(h) for h in H]); ax[2].set_xlabel("tile height h (rows)")
ax[2].set_ylabel("cycles per matrix (d_out 1 024)"); ax[2].set_title("(c) synthetic matrices, 4 slices [sim]"); ax[2].legend(fontsize=8.5)
for a in ax: a.grid(axis="y", alpha=0.3)
fig.tight_layout(); fig.savefig(f"{HERE}/R41_2_tile_height_rtl.png", dpi=160); print("ok")
