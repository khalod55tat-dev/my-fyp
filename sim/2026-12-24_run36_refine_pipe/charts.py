"""Run 36 charts from analysis.json: R36_2_refine_pipe_results.png (cycle change, real heads, faults) and
R36_3_refine_pipe_synth.png (stage-B schedule timeline, LUT levels, resources). usage: python3 charts.py"""
import json, os, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt; import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(os.path.join(H, "analysis.json")))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11})
TE, OR, MA = "#1b8db6", "#f2603d", "#a0526e"
# ---------------- R36_2
fig, ax = plt.subplots(1, 3, figsize=(16, 4.6), gridspec_kw={"width_ratios": [1.4, 1, 1.2]})
L = [l for l in open(os.path.join(H, "cmp_results.txt"))]
new = [l for l in L if l.startswith("new ")]; old = [l for l in L if l.startswith("old ")]
import re
c = lambda l: int(re.search(r"done (\d+) cycles", l).group(1)) if re.search(r"done (\d+) cycles", l) else None
pts = {"tb_refine": [], "tb_head2": []}
for a, b in zip(new, old):
    if re.search(r"FAULT [1-9]", a) or c(a) is None or c(b) is None or not a.rstrip().endswith("PASS"): continue
    pts["tb_head2" if "tb_head2" in a else "tb_refine"].append((c(b), c(a) - c(b)))
for k, col, m in (("tb_refine", TE, "o"), ("tb_head2", OR, "s")):
    if pts[k]: x, d = zip(*pts[k]); ax[0].scatter(x, d, s=22, c=col, marker=m, label=f"{k} ({len(d)} runs)", alpha=.8, edgecolors="k", linewidths=.3)
ax[0].axhline(13, color=MA, ls="--", lw=1); ax[0].text(0.02, 0.04, "dashed: +13 cycles = stage B 18 vs 5 cycles", transform=ax[0].transAxes, color=MA, fontsize=9)
ax[0].set_xscale("log"); ax[0].set_xlabel("cycles, Run-35 RTL"); ax[0].set_ylabel("Δ cycles (Run 36 − Run 35)")
ax[0].set_title("(a) same runs, before / after [sim]"); ax[0].legend(fontsize=9); ax[0].grid(alpha=.3)
R = A["real"]; lab = []; v35 = []; v36 = []
for r in R:
    if not r.get("cycles"): continue
    lab.append("greedy K 512" if "K512" in r["case"] else "Gumbel K 128 T 0.7"); v35.append(r["run35_cycles"]); v36.append(r["cycles"])
if lab:
    x = np.arange(len(lab)); b1 = ax[1].bar(x - .2, v35, .4, color="white", edgecolor=TE, hatch="//", label="Run 35 RTL")
    b2 = ax[1].bar(x + .2, v36, .4, color="white", edgecolor=OR, hatch="xx", label="Run 36 RTL")
    for i in range(len(lab)): ax[1].text(x[i] + .2, v36[i] * 1.002, f"{v36[i]:,}\n(Δ {v36[i] - v35[i]:+d})", ha="center", fontsize=9)
    ax[1].set_xticks(x); ax[1].set_xticklabels(lab); ax[1].set_ylim(min(v35 + v36) * .985, max(v35 + v36) * 1.008)
ax[1].set_ylabel("cycles bs.run → done"); ax[1].set_title("(b) real Qwen3-0.6B head 'en' p37 [sim]"); ax[1].legend(fontsize=9, loc="lower right")
# faults: run31 F1-9 from cmp (new), F10/F11 from fault_results
F = {}
for a in new:
    m = re.search(r"tb_refine vectors/(\S+) FAULT (\d+)", a)
    if m and m.group(2) != "0": F[(int(m.group(2)), m.group(1))] = a.rstrip().endswith("FAIL") or "TIMEOUT" in a
for f in A["faults"]:
    if f["fault"]: F[(f["fault"], f["case"].replace("vectors/", "") + (" ZR3" if f["zr3"] else ""))] = f["verdict"] == "FAIL"
cases = sorted({k[1] for k in F}); fs = sorted({k[0] for k in F})
M = np.full((len(fs), len(cases)), np.nan)
for (f, cc), v in F.items(): M[fs.index(f), cases.index(cc)] = 1 if v else 0
ax[2].imshow(M, cmap=matplotlib.colors.ListedColormap(["#f6d5cc", "#bfe3ef"]), vmin=0, vmax=1, aspect="auto")
for i in range(len(fs)):
    for j in range(len(cases)):
        if not np.isnan(M[i, j]): ax[2].text(j, i, "caught" if M[i, j] else "pass", ha="center", va="center", fontsize=7)
ax[2].set_yticks(range(len(fs))); ax[2].set_yticklabels([f"F{f}" for f in fs]); ax[2].set_xticks(range(len(cases)))
ax[2].set_xticklabels(cases, rotation=40, ha="right", fontsize=8); ax[2].set_title("(c) planted faults, Run-36 RTL [sim]")
fig.tight_layout(); fig.savefig(os.path.join(H, "R36_2_refine_pipe_results.png"), dpi=150); plt.close(fig)
# ---------------- R36_3
fig, ax = plt.subplots(1, 3, figsize=(16, 4.6), gridspec_kw={"width_ratios": [1.5, 1, 1]})
ops = [("fp16→fp32 S_i (hS)", 0, 1, TE), ("i2f y2 → fa", 0, 4, TE), ("i2f g·2^-11 → fg", 0, 4, TE), ("fmul sxq·hS → fc", 1, 4, OR),
       ("fmul fa·fc → fz", 4, 7, OR), ("fmul fz·1/T → ft", 7, 10, OR), ("fadd ft + fg → fs", 10, 17, MA), ("key / pick / FIFO", 17, 18, "#888888")]
for i, (n, a, b, col) in enumerate(ops):
    ax[0].barh(i, b - a, left=a, color="white", edgecolor=col, hatch="//", lw=1.5); ax[0].text(b + .2, i, n, va="center", fontsize=9.5)
ax[0].barh(len(ops), 6, left=0, color="#f6d5cc", edgecolor=OR); ax[0].text(6.2, len(ops), "Run 35: FSM, 5–6 cycles, 1 cycle per op", va="center", fontsize=9.5)
ax[0].set_yticks([]); ax[0].set_xlim(0, 30); ax[0].set_xlabel("cycles after b_take (t0)"); ax[0].invert_yaxis()
ax[0].set_title("(a) stage B, Run 36 schedule (one row; next row ≥ 9 cycles later)")
S = A["synth"]; o = S.get("run35", {}).get("bs_refine", {}); n = S.get("run36", {}).get("bs_refine", {})
lv = [("bs_refine\n(Run 35)", o.get("levels", 41), OR), ("bs_refine\n(Run 36)", n.get("levels", 0), TE)]
for k in ("bs_fp_mul(no-product)", "bs_fp_i2f", "bs_fp_add"):
    if k in S.get("run36", {}): lv.append((k.replace("bs_fp_", "").replace("(no-product)", "\n(excl. DSP\nproduct)"), S["run36"][k]["levels"], MA))
ax[1].bar(range(len(lv)), [v for _, v, _ in lv], color="white", edgecolor=[c_ for *_, c_ in lv], hatch="xx", lw=1.5)
for i, (_, v, _) in enumerate(lv): ax[1].text(i, v + .5, str(v), ha="center")
ax[1].axhline(10, color="k", ls=":", lw=1); ax[1].text(len(lv) - .5, 10.5, "Run-19 guide ≈ 10", ha="right", fontsize=9)
ax[1].set_xticks(range(len(lv))); ax[1].set_xticklabels([l for l, *_ in lv], fontsize=8.5); ax[1].set_ylabel("LUT levels [est]")
ax[1].set_title("(b) Yosys LUT-level depth [est]")
keys = ["LUT", "FF", "DSP48E2", "SRL16E", "RAM32M16"]; x = np.arange(len(keys))
if o and n:
    rel = [n[k] / o[k] if o[k] else 0 for k in keys]
    ax[2].bar(x, rel, .55, color="white", edgecolor=[OR if r > 1.001 else TE for r in rel], hatch="xx", lw=1.5)
    for i, k in enumerate(keys): ax[2].text(i, rel[i] + .05, f"{o[k]:,}\n→ {n[k]:,}", ha="center", fontsize=8.5)
    ax[2].axhline(1, color="k", lw=.8); ax[2].set_ylim(0, max(rel) * 1.3)
ax[2].set_xticks(x); ax[2].set_xticklabels(keys, fontsize=9); ax[2].set_ylabel("Run 36 / Run 35"); ax[2].set_title("(c) bs_refine resources [est]")
fig.tight_layout(); fig.savefig(os.path.join(H, "R36_3_refine_pipe_synth.png"), dpi=150); plt.close(fig); print("charts ok")
