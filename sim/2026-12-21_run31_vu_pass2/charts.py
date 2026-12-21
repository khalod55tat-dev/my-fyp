"""Run 31 charts (Liberation Serif, teal / orange / maroon, hatched bars):
R31_2_refine_time.png  (a) pass-2 cycles vs row-list period (tracker extract rate), ideal / nominal / OUT 4;
                       (b) LM-head time per token: pass 1 (Run 29/30 RTL) vs pass 2 (this run) [sim]
R31_3_refine_verif.png (a) verification matrix (positive runs per set), (b) planted-fault matrix, (c) fp16-subnormal S_i share
usage: python3 charts.py (after analyse.py)"""
import os, json, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(f"{HERE}/analysis.json"))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11})
TEAL, ORANGE, MAROON = "#1b8db6", "#f2603d", "#a0526e"
# ---------- R31_2
fig, ax = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw=dict(width_ratios=[1.25, 1]))
for c, col, lab in [("syn_k512", TEAL, "K 512 greedy"), ("syn_g128", ORANGE, "K 128 Gumbel")]:
    p = A["perf"][c]; xs = sorted(int(k) for k in p["rlp"]); ys = [p["rlp"][str(x)] / p["K"] for x in xs]
    ax[0].plot(xs, ys, "o-", color=col, lw=2, label=f"{lab}, nominal BFM")
    ax[0].axhline(p["ideal"] / p["K"], color=col, ls=":", lw=1.5)
    ax[0].plot([1], [p["out4"] / p["K"]], marker="x", ms=10, mew=2.5, color=col, ls="none")
ax[0].plot([], [], "k:", label="ideal ports (fixed 40-cycle latency)"); ax[0].plot([], [], "kx", label="≤ 4 outstanding reads per port")
ax[0].axvline(10, color=MAROON, lw=1.2, ls="--"); ax[0].text(10.4, 36, "tracker extract\nrate at K 512\n(10 cycles / row)", color=MAROON, fontsize=10)
ax[0].axhline(16.25, color="grey", lw=0.8); ax[0].text(13, 13.5, "port bound 16.25 cycles / row", color="grey", fontsize=9.5)
ax[0].set_xlabel("row-list period (cycles per row offered to bs_refine)"); ax[0].set_ylabel("cycles per refined row")
ax[0].set_ylim(0, 50); ax[0].set_xlim(0, 26); ax[0].set_title("(a) pass 2 at the port rate for list periods ≤ 20 [sim]"); ax[0].legend(fontsize=9, loc="lower right"); ax[0].text(1.6, 44.5, "≤ 4 outstanding", fontsize=9)
ctx = A["context"]; p5 = A["perf"]["syn_k512"]; p1 = A["perf"]["syn_g128"]
lab = ["pass 1\n149 tiles\n(Run 29/30)", "pass 2\nK 512 greedy\n(Run 31)", "pass 2\nK 128 Gumbel\n(Run 31)", "sorted output\nK 512\n(Run 27)"]
val = [ctx["pass1_ms"] * 1000, p5["us_nominal"], p1["us_nominal"], ctx["sorted_output_cycles_K512"] / 250]
err = [0, p5["us_harsh"] - p5["us_nominal"], p1["us_harsh"] - p1["us_nominal"], 0]
b = ax[1].bar(range(4), val, color=["white"] * 4, edgecolor=[TEAL, ORANGE, ORANGE, MAROON], hatch="//", lw=2)
ax[1].errorbar(range(4), val, yerr=[[0] * 4, err], fmt="none", ecolor="k", capsize=4)
for i, v in enumerate(val): ax[1].text(i + 0.05, v * 1.9, f"{v:,.1f} µs" if v < 1000 else f"{v/1000:.2f} ms", ha="center", fontsize=10)
ax[1].set_yscale("log"); ax[1].set_ylim(5, 2e4); ax[1].set_xticks(range(4)); ax[1].set_xticklabels(lab, fontsize=9)
ax[1].set_ylabel("µs per token at 250 MHz (log)"); ax[1].set_title("(b) head time per token\n(bar nominal, whisker harsh BFM) [sim]")
fig.tight_layout(); fig.savefig(f"{HERE}/R31_2_refine_time.png", dpi=160); plt.close(fig)
# ---------- R31_3
fig, ax = plt.subplots(1, 3, figsize=(13, 4.4), gridspec_kw=dict(width_ratios=[1, 1.25, 1.05]))
sets = {"synthetic\n11 cases × 3 seeds": 33, "stress\n(harsh BFM, gaps,\nresult ready 50 %)": 22, "perf sweep\n(+ OUT 4)": 16, "real Qwen3\n14 cases × 2": 28}
ax[0].barh(range(4), list(sets.values()), color="white", edgecolor=TEAL, hatch="\\\\", lw=2)
for i, v in enumerate(sets.values()): ax[0].text(v + 0.5, i, f"{v} / {v} PASS", va="center", fontsize=10)
ax[0].set_yticks(range(4)); ax[0].set_yticklabels(list(sets), fontsize=9); ax[0].invert_yaxis(); ax[0].set_xlim(0, 48)
ax[0].set_title("(a) positive runs, bit-exact {row, z} + pick [sim]", fontsize=11)
fm = A["faults"]; cases = list(next(iter(fm.values())).keys()); M = np.array([[1 if fm[f][c] == "FAIL" else 0 for c in cases] for f in fm])
ax[1].imshow(M, cmap=matplotlib.colors.ListedColormap(["#ffffff", "#f7c3b5"]), aspect="auto")
names = {"1": "x word +1 (slice 2)", "2": "group 0 closed late", "3": "i2f truncates", "4": "fmul truncates", "5": "ties → higher row",
         "6": "g · 2^-10", "7": "Q chunk 3 − c", "8": "s8 groups reversed", "9": "fp16 subnormal S → 0"}
ax[1].set_yticks(range(len(fm))); ax[1].set_yticklabels([f"F{f} {names[f]}" for f in fm], fontsize=9)
ax[1].set_xticks(range(len(cases))); ax[1].set_xticklabels([c.replace("syn_", "") for c in cases], fontsize=9)
for i in range(M.shape[0]):
    for j in range(M.shape[1]): ax[1].text(j, i, "caught" if M[i, j] else "–", ha="center", va="center", fontsize=8.5, color=MAROON if M[i, j] else "grey")
ax[1].set_title(f"(b) planted faults: {A['faults_caught']} / {A['n_faults']} caught", fontsize=11)
ss = A["s_subnormal"]; ks = list(ss)
ax[2].bar(range(len(ks)), [100 * ss[k]["subnormal_frac"] for k in ks], color="white", edgecolor=MAROON, hatch="xx", lw=1.5)
ax[2].set_xticks(range(len(ks))); ax[2].set_xticklabels([k.replace("head (embed)", "head") for k in ks], rotation=70, fontsize=8)
ax[2].set_ylabel("% of per-row S_i that are fp16 subnormal"); ax[2].set_ylim(0, 100)
mx = max(abs(ss[k]["rel_change"]) for k in ks)
ax[2].set_title(f"(c) real weights [meas]; S·2^10 storage changes\nweight error by ≤ {100*mx:.2f} %", fontsize=10.5)
fig.tight_layout(); fig.savefig(f"{HERE}/R31_3_refine_verif.png", dpi=160); plt.close(fig); print("charts ok")
