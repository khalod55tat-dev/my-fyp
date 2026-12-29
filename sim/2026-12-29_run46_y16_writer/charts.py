"""Run 46 chart R46_2: (a) max |z| per matrix and layer on real Qwen3-0.6B vs the fp16 range, (b) KL of the fp16 Y path
vs a 1-ulp control, (c) cycles added by the Y writer (ideal BFM), (d) per-token link bytes.  usage: python3 charts.py"""
import os, json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(f"{H}/analysis.json")); R = json.load(open(f"{H}/realdata.json"))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11, "hatch.linewidth": 0.6})
TEAL, ORG, MAR = "#1b8db6", "#f2603d", "#a0526e"
fig, ax = plt.subplots(1, 4, figsize=(19, 4.6), gridspec_kw=dict(width_ratios=[1.5, 1.1, 1.3, 0.8]))
a = ax[0]; mk = {"qkv": ("o", TEAL), "o": ("s", ORG), "gu": ("^", MAR), "down": ("D", "#444444")}
for g, (m, c) in mk.items():
    L = [(int(k.split(".")[0]), v["max_abs_z"]) for k, v in R["matrices"].items() if v["group"] == g]; L.sort()
    a.semilogy([x for x, _ in L], [y for _, y in L], marker=m, color=c, lw=1, ms=4, label=g)
a.axhline(65504, color="k", ls="--", lw=1); a.text(0.3, 65504 * 1.25, "fp16 max 65 504 (saturates above)", fontsize=9.5)
a.axhline(2 ** -14, color="k", ls=":", lw=1); a.text(0.3, 2 ** -14 * 1.4, "fp16 subnormal below 6.1e-5", fontsize=9.5)
a.set_xlabel("layer"); a.set_ylabel("max |z| over every position"); a.set_ylim(1e-5, 4e5)
a.set_title(f"(a) real matrix outputs: max {A['real']['max_abs_z']:.0f} (layer 2 down, pos. 0)\n0 saturated, {A['real']['sub']} subnormal of {A['real']['rows']/1e6:.1f} M rows [meas]", fontsize=10.5)
a.legend(fontsize=9, ncol=4, loc="lower right")
b = ax[1]; P = A["prompts"]; xs = np.arange(len(P)); w = 0.25
for i, (key, lab, c, ht) in enumerate([("kl_A_B_mean", "fp32 → fp16 (Y writer)", TEAL, "//"), ("kl_A_C_mean", "1-ulp flip (control)", ORG, "\\\\")]):
    b.bar(xs + (i - 0.5) * w, [P[p][key] for p in P], w, color=c, hatch=ht, edgecolor="k", label=lab)
b.set_xticks(xs); b.set_xticklabels(list(P)); b.set_ylabel("KL to the fp32 run (mean per position)")
b.set_title("(b) any 1-ulp change moves the quantised model\nby the same amount (INT8 x + budget scan) [meas]", fontsize=10.5); b.legend(fontsize=9)
for i, p in enumerate(P): b.text(i, max(P[p]["kl_A_B_mean"], P[p]["kl_A_C_mean"]) * 1.04, f"KL(FP, A) {P[p]['kl_FP_A_mean']:.3f}\nKL(FP, B) {P[p]['kl_FP_B_mean']:.3f}", ha="center", fontsize=8.5)
b.set_ylim(0, 0.17)
c = ax[2]; C = A["cost"]
if C:
    names = [x["case"].replace("syn_", "").replace("en.", "") for x in C]; v = [x["add"] for x in C]
    cols = [MAR if "real" in x["case"] or x["case"].startswith("en.") else TEAL for x in C]
    c.barh(range(len(C)), v, color=cols, edgecolor="k", hatch="//"); c.set_yticks(range(len(C))); c.set_yticklabels(names, fontsize=7.5)
    for i, x in enumerate(C): c.text(v[i] - 0.3, i, f"+{x['add']} cyc = {x['pct']:+.2f} %", va="center", ha="right", color="white", fontsize=8)
    c.axvline(0, color="k", lw=0.8)
c.set_xlabel("cycles added per descriptor (Y16 − y_int)")
c.set_title("(c) SS load before the first engine read\n(ideal BFM, latency 40; maroon = real) [sim]", fontsize=10.5)
d = ax[3]; Lk = A["link"]
d.bar([0, 1], [Lk["yint_MB"], Lk["y16_MB"]], color=[ORG, TEAL], edgecolor="k", hatch="//")
d.set_xticks([0, 1]); d.set_xticklabels(["y_int\n64-b words", "fp16\nY packet"]); d.set_ylabel("MB per token (all matrix rows)")
for i, y in enumerate([Lk["yint_MB"], Lk["y16_MB"]]): d.text(i, y + 0.05, f"{y:.2f}", ha="center")
d.set_title("(d) unit → host bytes,\nQwen3-0.6B [arith.]", fontsize=10.5)
plt.tight_layout(); plt.savefig(f"{H}/R46_2_y16_writer.png", dpi=160); print("ok")
