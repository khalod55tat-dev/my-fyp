"""Run 23 charts: R23_2 (failing-test-first matrix + Yosys Plan RAM mapping), R23_3 (real-matrix cycles Run 22 vs 23,
scratchpad back-pressure). usage: python3 sim/2026-12-14_run23_astra_port/charts.py (after analyse.py)"""
import os, json, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(f"{H}/analysis.json"))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11})
TEAL, ORANGE, MAROON = "#1b8db6", "#f2603d", "#a0526e"
# ---------------- R23_2
rows = sorted(A["pre"])
def ok(v): return v is not None and str(v).startswith("PASS")
fig, (ax, bx) = plt.subplots(1, 2, figsize=(15, 6.4), gridspec_kw=dict(width_ratios=[1.25, 1]))
pre_v = []; post_v = []
for k in rows:
    p = A["pre"].get(k, {}).get("verdict") if k in A["pre"] else None
    q = A["post"].get(k) or (A["post"].get("6 rresp id 5") if k == "6 rresp" else None) or next((v for kk, v in A["post"].items() if kk.startswith(k.split(" (")[0])), None)
    if k.startswith("3 "): p = A["pre"].get(k, {}).get("verdict"); q = next((v for kk, v in A["post"].items() if kk.startswith("3 ")), None)
    pre_v.append(ok(p)); post_v.append(ok(q))
for i, k in enumerate(rows):
    for j, v in enumerate((pre_v[i], post_v[i])):
        ax.add_patch(plt.Rectangle((j, len(rows) - 1 - i), 0.95, 0.9, color=TEAL if v else MAROON, alpha=0.85 if v else 0.75,
                                   hatch=None if v else "//", ec="white"))
        ax.text(j + 0.47, len(rows) - 1 - i + 0.45, "PASS" if v else "FAIL", ha="center", va="center", color="white", fontsize=10, weight="bold")
    why = A["pre"].get(k, {}).get("why", "")
    ax.text(-0.05, len(rows) - 1 - i + 0.45, f"{k}" + (f"  [{why}]" if why else ""), ha="right", va="center", fontsize=10)
ax.set_xlim(-2.6, 2); ax.set_ylim(0, len(rows)); ax.axis("off")
ax.text(0.47, len(rows) + 0.2, "Run-22 RTL", ha="center", weight="bold"); ax.text(1.47, len(rows) + 0.2, "Run-23 RTL", ha="center", weight="bold")
ax.set_title("(a) new tests, old vs fixed RTL [sim]", fontsize=12, loc="left")
s = A["synth"]["bs_replay"]; b, a = s["before"], s["after"]
lab = ["logic LUT", "LUTRAM prims\n(RAM64M8 + RAM32M16)", "RAMB18E2 x 100"]
bv = [b.get("LUT", 0), b.get("RAM64M8", 0) + b.get("RAM32M16", 0), 100 * b.get("RAMB18E2", 0)]
av = [a.get("LUT", 0), a.get("RAM64M8", 0) + a.get("RAM32M16", 0), 100 * a.get("RAMB18E2", 0)]
x = np.arange(3)
bx.bar(x - 0.2, bv, 0.38, color=ORANGE, hatch="//", ec="black", lw=0.6, label="Run 22 + depth 4 128 (read in the grant loop)")
bx.bar(x + 0.2, av, 0.38, color=TEAL, hatch="..", ec="black", lw=0.6, label="Run 23 (one enabled read port)")
for xi, (p, q) in enumerate(zip(bv, av)):
    bx.text(xi - 0.2, p, f"{p:,}", ha="center", va="bottom", fontsize=10); bx.text(xi + 0.2, q, f"{q:,}", ha="center", va="bottom", fontsize=10)
bx.set_xticks(x); bx.set_xticklabels(lab); bx.legend(frameon=False, fontsize=10, loc="upper right")
bx.set_title("(b) bs_replay (4 slices) in Yosys 0.33 xcup [est, not Vivado]", fontsize=12, loc="left")
bx.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(f"{H}/R23_2_fail_first_matrix.png", dpi=150); plt.close(fig)
# ---------------- R23_3
rc = A["real_cmp"]; yb = A["ybp30"]
fig, (ax, bx) = plt.subplots(1, 2, figsize=(15, 5))
if rc["rows"]:
    d = [c - o for _, o, c in rc["rows"]]
    ax.hist(d, bins=range(min(d) - 1, max(d) + 3), color=TEAL, ec="black", hatch="//")
    ax.set_xlabel("cycles Run 23 − Run 22 (whole matrix, same seed, nominal BFM)"); ax.set_ylabel("real matrix runs")
    ax.set_title(f"(a) {rc['n']} real Qwen3-0.6B matrices: the port costs {rc['delta_mean']:+.1f} cycles on average [sim]", fontsize=12, loc="left")
if yb["rows"]:
    n = [r[0].replace("en.13.", "").replace(".t1", "") for r in yb["rows"]]; v = [100 * (c / o - 1) for _, o, c in yb["rows"]]
    o = np.argsort(n); bx.bar(range(len(n)), np.array(v)[o], color=MAROON, hatch="..", ec="black", lw=0.6)
    bx.set_xticks(range(len(n))); bx.set_xticklabels(np.array(n)[o], rotation=60, ha="right", fontsize=9)
    bx.set_ylabel("extra cycles, %"); bx.set_title("(b) scratchpad port B ready only 70 % of cycles (layer 13) [sim]", fontsize=12, loc="left")
for z in (ax, bx): z.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(f"{H}/R23_3_real_cycles.png", dpi=150); plt.close(fig)
print("charts ok")
