"""Run 20 charts (Liberation Serif; teal #1b8db6 / orange #f2603d / maroon #a0526e; hatched bars, heat map).
R20_2: port utilisation of the RTL read path (dynamic dispatch, look-ahead claim) vs the Run-12 behavioural path with the
       golden forced assignment, 3 real cases x 4 profiles [sim].
R20_3: real matrix runs: port utilisation heat map (group x operating point) [sim] + per-block Yosys estimate [est].
usage (repo root): python3 sim/2026-12-12_run20_rtl_replay/charts.py"""
import os, json, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(f"{HERE}/analysis.json"))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11})
TEAL, ORANGE, MAROON = "#1b8db6", "#f2603d", "#a0526e"
# ---- R20_2
cases = ["real_L0_qkv_N30", "real_L13_o_N35", "real_L27_down_S25"]; profs = ["ideal", "nominal", "harsh", "OUT4"]
fig, axs = plt.subplots(1, 3, figsize=(12, 3.8), sharey=True)
for ax, c in zip(axs, cases):
    P = {p["profile"]: p for p in A["perf"] if p["case"] == c}
    x = np.arange(len(profs)); rt = [P.get(p, {}).get("rtl") or 0 for p in profs]; r12 = [P.get(p, {}).get("run12") or 0 for p in profs]
    ax.bar(x - 0.2, r12, 0.38, color="white", edgecolor=TEAL, hatch="///", label="Run 12: behavioural, golden forced assignment")
    ax.bar(x + 0.2, rt, 0.38, color=ORANGE, edgecolor="black", hatch="..", label="Run 20: RTL, dynamic dispatch")
    for i, v in enumerate(rt): ax.text(i + 0.2, v + 0.01, f"{v:.2f}", ha="center", fontsize=9)
    ax.set_xticks(x); ax.set_xticklabels(["ideal", "nominal", "harsh", "O = 4"]); ax.set_title(c.replace("real_", "real "), fontsize=11)
    ax.set_ylim(0, 1.08); ax.grid(axis="y", alpha=0.3)
axs[0].set_ylabel("port utilisation (beats / 4 ports / cycle)")
axs[0].legend(loc="lower left", fontsize=8.5, frameon=True)
fig.suptitle("R20.2  Read-path utilisation under the Run-12 AXI profiles [sim, Icarus, real Qwen3-0.6B plans]", fontsize=12)
fig.tight_layout(); fig.savefig(f"{HERE}/R20_2_util_rtl_vs_run12.png", dpi=170); plt.close(fig)
# ---- R20_3
fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.2), gridspec_kw=dict(width_ratios=[1, 1.25]))
G = ["qkv", "o", "gu", "down"]; Pn = ["N3.0", "N3.5", "S2.5", "D4"]
M = np.array([[A["real_util"].get(f"{g}|{p}", np.nan) for p in Pn] for g in G])
im = a1.imshow(M, cmap="Blues", vmin=0.6, vmax=1.0)
for i in range(4):
    for j in range(4): a1.text(j, i, f"{M[i, j]:.2f}", ha="center", va="center", fontsize=10, color="black" if M[i, j] < 0.85 else "white")
a1.set_xticks(range(4)); a1.set_xticklabels(Pn); a1.set_yticks(range(4)); a1.set_yticklabels(["qkv", "o", "gate;up", "down"])
a1.set_title("RTL port utilisation, real layers 0/13/27 (mean)\nnominal AXI profile [sim]", fontsize=11); fig.colorbar(im, ax=a1, fraction=0.046)
S = A["synth"]; bl = ["bs_agu", "bs_router", "bs_dispatch", "bs_stream_merge"]; lab = ["AGU", "router", "dispatcher", "STREAM merge"]
x = np.arange(len(bl)); lut = [S[b]["LUT"] for b in bl]; ff = [S[b]["FF"] for b in bl]
a2.bar(x - 0.2, lut, 0.38, color=TEAL, edgecolor="black", hatch="//", label="LUT")
a2.bar(x + 0.2, ff, 0.38, color="white", edgecolor=MAROON, hatch="xx", label="FF")
for b, xi in zip(bl, x):
    a2.text(xi, max(S[b]["LUT"], S[b]["FF"]) + 30, f"{S[b]['lut_levels']} lvl", ha="center", fontsize=9, color=MAROON)
    if b + "_v1" in S: a2.text(xi, max(S[b]["LUT"], S[b]["FF"]) + 90, f"v1: {S[b+'_v1']['LUT']} LUT\n{S[b+'_v1']['FF']} FF", ha="center", fontsize=8, color="grey")
a2.set_ylim(0, 1.32 * max(max(lut), max(ff))); a2.set_xticks(x); a2.set_xticklabels(lab); a2.set_ylabel("cells (one instance)"); a2.legend(fontsize=9, loc="upper left")
a2.set_title("Yosys 0.33 per block [est, not Vivado]; lvl = LUT levels FF→FF", fontsize=11); a2.grid(axis="y", alpha=0.3)
fig.tight_layout(); fig.savefig(f"{HERE}/R20_3_real_util_synth.png", dpi=170); plt.close(fig)
print("charts ok")
