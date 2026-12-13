"""Run 21 charts. R21_2: port utilisation on the real matrices, Run 20 (behavioural lanes) vs Run 21 (RTL lanes / drain /
reduce), and the exposed matrix tail. R21_3: Yosys estimate of the engine (blocks 1-6) and the lane-block versions.
usage (repo root): python3 sim/2026-12-13_run21_rtl_lanes/charts.py"""
import os, json
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(os.path.join(HERE, "analysis.json")))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11})
TEAL, ORANGE, MAROON = "#1b8db6", "#f2603d", "#a0526e"
rp = [p for p in A["vs_run20"] if p["set"] == "real"]
order = {"qkv": 0, "o": 1, "gu": 2, "down": 3}
def k(p):
    f = p["case"].split("."); return (order.get(f[2], 9), f[1].zfill(2), f[-1])
rp.sort(key=k)
fig, ax = plt.subplots(1, 2, figsize=(13, 4.5), gridspec_kw={"width_ratios": [3, 1.25]})
x = range(len(rp)); w = 0.42
ax[0].bar([i - w / 2 for i in x], [p["u20"] for p in rp], w, color="white", edgecolor=TEAL, hatch="///", label="Run 20: RTL replay + behavioural lanes")
ax[0].bar([i + w / 2 for i in x], [p["u21"] for p in rp], w, color=ORANGE, edgecolor="black", lw=0.4, label="Run 21: everything RTL (lanes, drain, reduce)")
ax[0].set_xticks(list(x)); ax[0].set_xticklabels([p["case"].replace("en.", "L").replace(".t1", "").replace(".t4", "").replace(".t6", "") for p in rp], rotation=90, fontsize=7)
ax[0].set_ylim(0.6, 1.0); ax[0].set_ylabel("port utilisation (beats / 4·cycles)")
ax[0].set_title("(a) 48 real Qwen3-0.6B matrix runs, nominal BFM, same seed [sim]")
ax[0].legend(loc="upper center", bbox_to_anchor=(0.5, -0.33), ncol=2, fontsize=9, frameon=False)
for s, lab in ((0, "qkv"), (12, "o"), (24, "gate;up"), (36, "down")):
    ax[0].axvline(s - 0.5, color="#999999", lw=0.6); ax[0].text(s + 0.2, 0.985, lab, fontsize=9, va="top")
tails = [p["tail21"] for p in rp]; pct = [100 * p["tail21"] / p["cyc21"] for p in rp]
ax[1].scatter([p["cyc21"] / 1000 for p in rp], pct, color=MAROON, s=18)
ax[1].set_xlabel("matrix cycles (thousands)"); ax[1].set_ylabel("exposed tail, % of the matrix")
ax[1].set_title(f"(b) last beat → last y: {min(tails)}–{max(tails)} cycles")
ax[1].grid(alpha=0.3)
fig.tight_layout(); fig.savefig(os.path.join(HERE, "R21_2_util_tail.png"), dpi=150); plt.close(fig)

E = A["synth_engine"]; S = A["synth"]
fig, ax = plt.subplots(1, 2, figsize=(13, 4.0), gridspec_kw={"width_ratios": [1.4, 1]})
names = list(E["blocks_LUT"].keys()); vals = list(E["blocks_LUT"].values())
cols = [TEAL, "#0d4f6c", "#7fc3dc", ORANGE, MAROON]
left = 0
for n, v, c in zip(names, vals, cols):
    ax[0].barh(0, v, left=left, color=c, edgecolor="black", lw=0.5, hatch=("//" if c == ORANGE else None))
    if v > 5000: ax[0].text(left + v / 2, 0.42, f"{v/1000:.1f} k", ha="center", fontsize=9)
    left += v
ax[0].text(left + 1500, 0.0, f"{(sum(vals) - vals[3])/1000:.1f} k\nother blocks", fontsize=9, va="center")
ax[0].axvline(117120, color="black", ls="--", lw=1); ax[0].text(116000, -0.45, "XCK26: 117 k LUT", ha="right", fontsize=9)
ax[0].set_ylim(-0.6, 0.7); ax[0].set_yticks([]); ax[0].set_xlabel("logic LUTs (Yosys 0.33, synth_xilinx xcup) [est]")
ax[0].set_title(f"(a) engine blocks 1–6 ≈ {E['total_LUT']/1000:.1f} k LUT ({E['total_pct']} %), lanes {E['lanes_share']} %")
from matplotlib.patches import Patch
ax[0].legend([Patch(facecolor=c, edgecolor="black", hatch=("//" if c == ORANGE else None)) for c in cols], [n.replace(" (Run", "\n(Run") for n in names], fontsize=7, loc="upper left", frameon=False, ncol=3, bbox_to_anchor=(0, 1.0))
vs = [("v1", "bs_lanes v1"), ("v2 carry-in", "bs_lanes v2"), ("v4 one 24-b acc\n(final)", "bs_lanes (final v4)")]
xi = range(len(vs))
ax[1].bar([i - 0.2 for i in xi], [S[k]["LUT"] for _, k in vs], 0.4, color="white", edgecolor=TEAL, hatch="///", label="logic LUT")
ax[1].bar([i + 0.2 for i in xi], [S[k]["LUTRAM_LUT"] for _, k in vs], 0.4, color=ORANGE, edgecolor="black", lw=0.4, label="LUTRAM LUT")
ax[1].set_xticks(list(xi)); ax[1].set_xticklabels([a for a, _ in vs], fontsize=9); ax[1].legend(frameon=False, fontsize=9, loc="upper center", ncol=2); ax[1].set_ylim(0, 14500)
ax[1].set_title("(b) one lane block (64 lanes + drain) [est]"); ax[1].set_ylabel("LUTs")
fig.tight_layout(); fig.savefig(os.path.join(HERE, "R21_3_synth_engine.png"), dpi=150); plt.close(fig)
print("ok")
