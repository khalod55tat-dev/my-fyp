"""Charts for BitSieve_R3_Engineering_Report.pdf, drawn from result files.   usage: python3 charts.py <r2 trace> <r3 trace> <r2 probe log>"""
import json, sys
from pathlib import Path
from statistics import geometric_mean as gm
import numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = Path(__file__).resolve().parent; OUT = H / "fig"; OUT.mkdir(exist_ok=True)
B, O, A, G, INK, MUT = "#257de0", "#f47230", "#00b894", "#d5d9dd", "#222222", "#666666"
plt.rcParams.update({"font.family": "Liberation Sans", "font.size": 11, "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": "#999999", "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK})
def save(f, n): f.savefig(OUT / f"{n}.png", dpi=200, bbox_inches="tight", facecolor="white"); plt.close(f)
P = json.load(open(H / "../sim/predict.json")); CPU = json.load(open(H / "../host/cpu_us.json")); AB = json.load(open(H / "ablation.json"))
arm1, arm4 = gm(CPU["1"].values()), gm(CPU["4"].values()); r2 = P["r2_board"]; OH, OHC = 213, 20
tot = lambda d, f, oh: gm(v / f + oh for v in d.values())
# 1 headline
f, a = plt.subplots(figsize=(7.4, 3.5)); rows = []
for mhz in (50, 100):
    rows += [(f"{mhz} MHz  R2 today, measured", {50: 1121.6, 100: 686.6}[mhz], G, "#9aa3ab"), (f"{mhz} MHz  R3, today's host script", tot(P["r3"][f"{mhz}_1"], mhz, OH), B, B), (f"{mhz} MHz  R3, C host path", tot(P["r3"][f"{mhz}_1"], mhz, OHC), O, O)]
y = [6.6, 5.7, 4.8, 3.3, 2.4, 1.5]
for yy, (n, v, c, _) in zip(y, rows): a.barh(yy, v, .68, color=c); inside = 200 < v < 339; a.text(v - 12 if inside else v + 12, yy, f"{v:,.0f} µs", va="center", ha="right" if inside else "left", color="white" if inside else INK, fontweight="bold" if inside else "normal")
a.axvline(arm4, color=INK, lw=1.4, ls="--", zorder=2); a.text(arm4 + 8, 7.35, f"ARM, 4 threads: {arm4:.0f} µs", va="center"); a.set_yticks(y, [r[0] for r in rows]); a.set(xlim=(0, 1260), ylim=(1, 7.6), xlabel="time for one matrix, host included (µs)"); a.tick_params(axis="y", length=0); save(f, "c1_headline")
# 2 where R2's cycles go
rowsl = [l.split(",") for l in open(sys.argv[3])]; core = np.mean([[int(v) for v in r[1:]] for r in rowsl if r[0] == "CORE"], 0); sl = np.mean([[int(v) / 4 for v in r[1:]] for r in rowsl if r[0] == "SLICE"], 0)
parts = [("Codes to sums, 8 weights per cycle", sl[8]), ("Waiting for a plane, one read at a time", sl[6] + sl[7]), ("Reading x and choosing planes", core[3]), ("Adding group sums into y", sl[10]), ("Idle: another port is still busy", sl[0]), ("Writing y", core[5]), ("Skipping columns, clearing, scales, other", core.sum() - core[3] - core[5] - core[0] + 0 - (sl[8] + sl[6] + sl[7] + sl[10] + sl[0]))]
f, a = plt.subplots(figsize=(7.4, 3.1)); y = np.arange(len(parts))[::-1]; T = sum(v for _, v in parts)
a.barh(y, [v for _, v in parts], .68, color=[O, O] + [G] * 5)
for yy, (_, v) in zip(y, parts): a.text(v + 200, yy, f"{v:,.0f}  ({v / T:.0%})", va="center")
a.set_yticks(y, [n for n, _ in parts]); a.set(xlim=(0, 21500), xlabel=f"cycles per matrix at 100 MHz, average of the nine cases (total {T:,.0f})"); a.tick_params(axis="y", length=0); save(f, "c2_r2_breakdown"); print({n: round(v) for n, v in parts}, round(T))
# 3 real traces, whole job
t2 = [l.split() for l in open(sys.argv[1])]; t3 = [l.split() for l in open(sys.argv[2])]
s2 = np.array([int(r[1]) for r in t2]); st2 = np.array([[int(c.split(",")[0]) for c in r[3:7]] for r in t2]); w2 = np.array([int(r[2]) for r in t2])
s3 = np.array([int(r[1]) for r in t3]); w3 = np.array([int(r[2]) for r in t3]); p3 = np.array([[[int(v) for v in c.split(",")] for c in r[3:7]] for r in t3])
i2, i3 = np.argmax(s2 == 1), np.argmax(s3 == 1)
def spans(m):
    d = np.diff(np.r_[0, m.astype(int), 0]); return [(i, j - i) for i, j in zip(np.where(d == 1)[0], np.where(d == -1)[0])]
def smooth(m, g):                                             # close gaps shorter than g cycles so that thin bars stay visible in print
    out = m.copy(); z = spans(~m.astype(bool)); [out.__setitem__(slice(i, i + n), True) for i, n in z if n <= g]; return out
f, ax = plt.subplots(2, 1, figsize=(7.4, 3.9), gridspec_kw=dict(height_ratios=[5, 5], hspace=.75))
def lane(a, y, m, c, i0, g=0): a.broken_barh([(i - i0, n) for i, n in spans(smooth(m, g))], (y - .36, .72), color=c, lw=0)
a = ax[0]; lane(a, 5, s2 == 3, B, i2)
for p in range(4): lane(a, 4 - p, (s2 == 4) & np.isin(st2[:, p], (6, 7, 3, 2)), "#b9c1c8", i2); lane(a, 4 - p, (s2 == 4) & np.isin(st2[:, p], (8, 9)), O, i2); lane(a, 4 - p, (s2 == 4) & np.isin(st2[:, p], (10, 11)), A, i2)
lane(a, 0, w2 > 0, INK, i2, 40)
a.set(xlim=(0, 44800), ylim=(-.6, 5.6), title="R2: 44,089 cycles"); a.set_yticks(range(5, -1, -1), ["x, choice", "port 0", "port 1", "port 2", "port 3", "y out"])
a = ax[1]; lane(a, 5, s3 == 3, B, i3)
for p in range(4): lane(a, 4 - p, p3[:, p, 1] == 1, "#b9c1c8", i3); lane(a, 4 - p, p3[:, p, 1] == 2, O, i3, 1)
lane(a, 0, w3 > 0, INK, i3, 3)
a.set(xlim=(0, 44800), ylim=(-.6, 5.6), title="R3 on the same scale: 3,165 cycles", xlabel="cycles since launch"); a.set_yticks(range(5, -1, -1), ["x, choice", "port 0", "port 1", "port 2", "port 3", "y out"])
for a in ax: a.set_title(a.get_title(), loc="left", fontsize=11, fontweight="bold"); a.title.set_text(""); a.tick_params(axis="y", length=0); a.xaxis.set_major_formatter(lambda v, _: f"{v:,.0f}")
h = [plt.Rectangle((0, 0), 1, 1, color=c) for c in (B, "#b9c1c8", O, A, INK)]; ax[0].legend(h, ["reading x, choosing planes", "waiting for data or loading scales", "summing", "adding sums into y", "writing y"], frameon=False, ncol=3, fontsize=9.5, loc="lower left", bbox_to_anchor=(-.02, 1.14), handlelength=1, columnspacing=1.2); save(f, "c3_whole_job")
# 4 zoom: 420 cycles of port 0
f, ax = plt.subplots(2, 1, figsize=(7.4, 3.4), gridspec_kw=dict(hspace=.95)); rd2 = np.array([int(r[3].split(",")[1]) for r in t2]); N = 420
z2 = np.argmax((s2 == 4) & (st2[:, 0] == 6)) ; z3 = np.argmax(p3[:, 0, 2] > 0) - 130
a = ax[0]; lane(a, 1, (rd2 > 0) & (s2 == 4), B, z2); lane(a, 0, np.isin(st2[:, 0], (8,)) & (s2 == 4), O, z2); a.set(xlim=(0, N), ylim=(-.6, 1.6)); a.set_yticks([1, 0], ["data arrives", "summing"]); a.set_title("R2, port 0: three planes in 420 cycles" , loc="left", fontsize=11, fontweight="bold")
n2 = len(spans(np.isin(st2[z2:z2 + N, 0], (8,)))); 
a = ax[1]; lane(a, 2, p3[:, 0, 0] > 0, B, z3); lane(a, 1, p3[:, 0, 1] == 2, O, z3); lane(a, 0, p3[:, 0, 2] > 0, A, z3); a.set(xlim=(0, N), ylim=(-.6, 2.6), xlabel="cycles"); a.set_yticks([2, 1, 0], ["data arrives", "summing", "scaling into y"])
n3 = int((p3[z3:z3 + N, 0, 1] == 2).sum() // 16); ax[0].set_title(f"R2, port 0: {n2} planes started in {N} cycles", loc="left", fontsize=11, fontweight="bold"); a.set_title(f"R3, port 0: {n3} planes in {N} cycles", loc="left", fontsize=11, fontweight="bold")
for a in ax: a.tick_params(axis="y", length=0)
save(f, "c4_zoom"); print("zoom planes", n2, n3)
# 5 ablation
f, ax = plt.subplots(1, 2, figsize=(7.4, 3.2), gridspec_kw=dict(width_ratios=[1, 1.05], wspace=1.0))
a = ax[0]; L = [8, 16, 32, 64]; v = [AB["lanes"][str(n)] for n in L]; a.bar(range(4), v, .66, color=[G] * 3 + [O]); [a.text(i, x + 350, f"{x:,}", ha="center", fontsize=10) for i, x in enumerate(v)]; a.set_xticks(range(4), L); a.set(xlabel="lanes per port", ylabel="cycles", ylim=(0, 26000)); a.set_yticks([]); a.spines["left"].set_visible(False)
a = ax[1]; it = [("R3 as built", AB["r3"], O), ("fixed group map, tuned layout", AB["fixed_map"], G), ("drain 4 rows per cycle", AB["drain4"], G), ("fixed group map, natural layout", AB["natural_fixed"], G), ("one sum buffer", AB["one_bank"], G), ("2 reads in flight", AB["inflight"]["2"], G), ("1 read in flight", AB["inflight"]["1"], G)]; y = np.arange(len(it))[::-1]
a.barh(y, [v for _, v, _ in it], .66, color=[c for *_, c in it]); [a.text(x + 150, yy, f"{x:,}", va="center", fontsize=10) for yy, (_, x, _) in zip(y, it)]; a.set_yticks(y, [n for n, *_ in it]); a.set(xlim=(0, 12200), xlabel="cycles"); a.tick_params(axis="y", length=0); a.set_xticks([]); a.spines["bottom"].set_visible(False); save(f, "c5_ablation")
# 6 clock
f, a = plt.subplots(figsize=(7.4, 3.2)); F = [50, 100, 150, 200, 250]; c = [gm(P["r3"][f"{m}_1"].values()) / m for m in F]; e = [tot(P["r3"][f"{m}_1"], m, OHC) for m in F]
a.plot(F, e, "-o", color=O, lw=2, ms=8, mec="white", mew=1.5); a.plot(F, c, "-o", color=B, lw=2, ms=8, mec="white", mew=1.5)
for x, v in zip(F, e): a.text(x, v + 4.5, f"{v:.0f}", ha="center")
for x, v in zip(F, c): a.text(x, v - 10.5, f"{v:.1f}", ha="center")
a.text(258, e[-1], "with the C host path", va="center", color=INK); a.text(258, c[-1], "core only", va="center", color=INK); a.set(xlim=(38, 318), ylim=(0, 112), xlabel="PL clock (MHz)", ylabel="µs per matrix"); a.set_xticks(F); a.grid(axis="y", color="#eeeeee"); a.set_axisbelow(True); save(f, "c6_clock")
# 7 host
f, a = plt.subplots(figsize=(7.4, 1.75)); it = [("cache flush", 109, O), ("commands", 44, B), ("reading y", 35, A), ("polling", 19, "#8a939b"), ("x", 5, "#c3c9ce")]; left = 0
for n, v, c in it:
    a.barh(1, v, .6, left=left, color=c, edgecolor="white", lw=1.5); a.text(left + v / 2, 1.42, f"{n}\n{v}" if v > 10 else f"{n}\n{v}", ha="center", va="bottom", fontsize=10); left += v
a.barh(0, 20, .6, color=INK); a.text(24, 0, "about 20 expected, not measured", va="center"); a.set_yticks([1, 0], ["bs37_fast.py", "C host path"]); a.set(xlim=(0, 222), ylim=(-.45, 2.2), xlabel="host time outside the core, per job (µs)"); a.tick_params(axis="y", length=0); save(f, "c7_host")
# 8 three designs   9 what steering saves
C = json.load(open(H / "compare.json")); names = list(C["R2"]); down, big = names[:9], names[9:]; g = lambda k, l: gm(C[k][n][0] for n in l)
f, ax = plt.subplots(1, 2, figsize=(7.4, 2.3), gridspec_kw=dict(wspace=.28))
for a, l, t in zip(ax, (down, big), ("down matrix, mostly zero x (9 cases)", "QKV and O, dense x (6 cases)")):
    v = [g(k, l) for k in ("R2", "R3P", "R3")]; a.barh([2, 1, 0], v, .66, color=[G, B, O]); [a.text(x + max(v) * .02, y, f"{x:,.0f}", va="center") for x, y in zip(v, (2, 1, 0))]
    a.set_yticks([2, 1, 0], ["R2", "R3P", "R3"]); a.set_xlim(0, max(v) * 1.24); a.set_title(t, loc="left", fontsize=10.5, fontweight="bold"); a.tick_params(axis="y", length=0); a.set_xticks([]); a.spines["bottom"].set_visible(False); a.set_xlabel("cycles per matrix")
save(f, "c8_three_designs")
f, ax = plt.subplots(1, 2, figsize=(7.4, 2.9), gridspec_kw=dict(wspace=.12), sharey=True)
s = lambda l, q: [n for n in l if ("D4" in n or n.endswith("_4") if q == 4 else str(q) in n)]
lab = ["INT4, read everything", "INT4, skip zero inputs", "A5 3.3, steered", "A5 2.7, steered"]
for a, l, t in zip(ax, (down, big), ("down matrix, mostly zero x", "QKV and O, dense x")):
    v = [g("R3_everything", s(l, 4)), g("R3", s(l, 4)), g("R3", s(l, 33)), g("R3", s(l, 27))]; y = [3, 2, 1, 0]; a.barh(y, v, .66, color=[G, "#9aa3ab", O, O]); print(t, [round(x) for x in v], [round(v[0] / x, 2) for x in v], [round(v[1] / x, 2) for x in v])
    [a.text(x + max(v) * .02, yy, f"{x:,.0f}", va="center") for x, yy in zip(v, y)]; a.set_yticks(y, lab); a.set_xlim(0, max(v) * 1.26); a.set_title(t, loc="left", fontsize=10.5, fontweight="bold"); a.tick_params(axis="y", length=0); a.set_xticks([]); a.spines["bottom"].set_visible(False); a.set_xlabel("cycles per matrix")
save(f, "c9_steering")
