"""Run 28 charts (Liberation Serif, teal / orange / maroon, hatched bars).
R28_2_gumbel_rtl_results.png : (a) heap inserts per real token, RTL chain vs Run-27 tracker alone vs golden; (b) Yosys
  resources [est] of the key schedule, one lane, the 4-lane unit and Run-27 bs_topk; (c) planted faults x tests.
R28_3_noise_hist.png         : g from the segmented ROM on 5 real head screens (759 680 rows, T = 1, the keys the RTL
  produced bit-exactly) vs the exact Gumbel law, log scale; marks the largest value a flat u16 LUT can produce."""
import os, re, json, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 10})
TE, OR, MA = "#1b8db6", "#f2603d", "#a0526e"
A = json.load(open(f"{HERE}/analysis.json"))

fig, ax = plt.subplots(1, 3, figsize=(13, 3.9), gridspec_kw=dict(width_ratios=[1.25, 1.2, 1]))
R = [e for e in A["real"] if e["tag"].endswith("_T1.0")]
lab = [e["tag"].replace("real_", "").replace("_T1.0", "") for e in R]; x = np.arange(len(R)); w = 0.27
ax[0].bar(x - w, [e["ins"] for e in R], w, color="white", edgecolor=TE, hatch="///", label="RTL bs_gumbel → bs_topk")
ax[0].bar(x, [e.get("run27_ins", 0) for e in R], w, color="white", edgecolor=OR, hatch="\\\\\\", label="Run 27: bs_topk alone, golden keys")
ax[0].bar(x + w, [e["golden_ins"] for e in R], w, color="white", edgecolor=MA, hatch="xx", label="golden tracker (row order)")
ax[0].set_xticks(x, lab, rotation=20); ax[0].set_ylabel("heap inserts per token (K = 128)")
ax[0].set_title("(a) real S2.0 screens, Gumbel T = 1 [sim]", fontsize=10); ax[0].set_ylim(0, 860); ax[0].legend(fontsize=7.5, loc="upper left", ncol=1)
S = A["synth"]; tops = [("bs_gnu_ks", "key schedule"), ("bs_gnu_lane_carry0", "1 lane"), ("bs_gumbel", "unit (4 lanes)")]
tk = {"LUT": 2600, "FF": 1200, "SRL": 0, "DSP": 0, "RAMB36": 2}            # Run-27 bs_topk LK = 9 [est]
mets = ["LUT", "FF", "SRL"]; x = np.arange(len(mets)); w = 0.2
for i, (t, n) in enumerate(tops):
    ax[1].bar(x + (i - 1.5) * w, [S[t][m] for m in mets], w, color="white", edgecolor=[TE, OR, MA][i], hatch=["///", "\\\\\\", "xx"][i], label=n)
ax[1].bar(x + 1.5 * w, [tk[m] for m in mets], w, color="#dddddd", edgecolor="k", label="Run 27 bs_topk")
ax[1].set_xticks(x, mets); ax[1].set_ylabel("cells (Yosys 0.33, xcup) [est]")
ax[1].set_title(f"(b) resources [est]: unit {S['bs_gumbel']['DSP']} DSP, {S['bs_gumbel']['RAMB36']} RAMB36, {S['bs_gumbel']['levels']} LUT levels", fontsize=9.5)
ax[1].legend(fontsize=7.5)
F = A["faults"]; names = ["1 ROR 8", "2 no round", "3 no sat", "4 v swap", "5 KS no i", "6 row 4k", "7 no back-pr."]
M = np.array([[v["failed"] / v["runs"] for f, v in sorted(F.items(), key=lambda t: int(t[0]))]])
ax[2].imshow(M.T, cmap=matplotlib.colors.LinearSegmentedColormap.from_list("o", ["white", OR]), vmin=0, vmax=1, aspect=0.35)
for i, (f, v) in enumerate(sorted(F.items(), key=lambda t: int(t[0]))):
    ax[2].text(0, i, f"{v['failed']} / {v['runs']} runs FAIL", ha="center", va="center", fontsize=9)
ax[2].set_yticks(range(len(names)), names[:len(F)]); ax[2].set_xticks([])
ax[2].set_title("(c) planted faults (orange = caught) [sim]", fontsize=10)
plt.tight_layout(); plt.savefig(f"{HERE}/R28_2_gumbel_rtl_results.png", dpi=170); plt.close()

H = json.load(open(f"{ROOT}/work/run28/g_hist.json")); g0 = H["g_min"]
cnt = None
for k, h in H["hist"].items():
    if k.endswith("_T1.0"): cnt = np.array(h) if cnt is None else cnt + np.array(h)
vals = (np.arange(len(cnt)) + g0) / 2048.0; N = cnt.sum()
edges = np.arange(-2.0, 22.5, 0.25); hb, _ = np.histogram(vals, edges, weights=cnt)
F = lambda g: np.exp(-np.exp(-g)); pe = (F(edges[1:]) - F(edges[:-1])) * N
fig, ax = plt.subplots(1, 2, figsize=(12, 3.8))
for a, lg in zip(ax, [False, True]):
    c = 0.5 * (edges[1:] + edges[:-1])
    a.bar(c, hb, 0.25, color="white", edgecolor=TE, hatch="///", label=f"RTL / golden ROM values, {int(N):,} rows")
    a.plot(c, pe, color=OR, lw=1.6, label="exact Gumbel(0,1) per bin")
    if lg:
        a.set_yscale("log"); a.set_ylim(0.3, None)
        a.axvline(11.78, color=MA, ls="--", lw=1.2); a.text(11.9, N / 30, "flat u16 LUT max 11.78\n(Run 13, rejected Run 14)", color=MA, fontsize=8.5)
        a.axvline(21.78, color="k", ls=":", lw=1); a.text(19.2, N / 300, "segmented\nROM max 21.78", fontsize=8.5)
    a.set_xlabel("g = ROM value / 2^11"); a.set_ylabel("rows per 0.25 bin")
    a.legend(fontsize=8)
ax[0].set_title("(a) noise values on 5 real head screens (T = 1), linear [sim, bit-exact RTL]", fontsize=10)
ax[1].set_title("(b) same, log scale: the tail matters with 151 936 competing rows", fontsize=10)
plt.tight_layout(); plt.savefig(f"{HERE}/R28_3_noise_hist.png", dpi=170); plt.close()
json.dump(dict(N=int(N), max_g=float(vals[cnt > 0].max()), min_g=float(vals[cnt > 0].min())),
          open(f"{HERE}/noise_hist.json", "w"), indent=1)
print("charts ok")
