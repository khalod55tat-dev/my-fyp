"""Run 33 charts from analysis.json (matplotlib, Liberation Serif, teal / orange / maroon, hatched bars).
R33_2_cost.png : (a) Yosys LUT / FF of one lane block and of bs_ctrl, Run 32 vs Run 33 [est]; (b) CI wall time: the single
                 GitHub job (Runs 26-32, cancelled at 20 min from Run 30) vs the 4 parts [meas]
R33_3_verif.png: (a) verification of the Run-33 changes (counts) [sim]; (b) lane pipeline cost in cycles per matrix [sim]
usage: python3 charts.py"""
import os, json, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(os.path.join(H, "analysis.json")))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11})
TE, OR, MA = "#1b8db6", "#f2603d", "#a0526e"
Y = A["yosys"]
fig, ax = plt.subplots(1, 2, figsize=(13, 4.6))
lab, o, n = [], [], []
for blk, nm in [("bs_lanes", "lane block\nLUT"), ("bs_lanes", "lane block\nFF"), ("bs_ctrl", "bs_ctrl\nLUT")]:
    k = "ff" if "FF" in nm else "lut"
    if Y.get(f"{blk}_run32") and Y.get(f"{blk}_run33"):
        lab.append(nm); o.append(Y[f"{blk}_run32"][k]); n.append(Y[f"{blk}_run33"][k])
x = range(len(lab))
b1 = ax[0].bar([i - 0.2 for i in x], o, 0.4, color="white", edgecolor=TE, hatch="//", label="Run 32 (2 adds + carry add per lane)")
b2 = ax[0].bar([i + 0.2 for i in x], n, 0.4, color="white", edgecolor=OR, hatch="xx", label="Run 33 (one adder, +2 stages; bounds check)")
for bb in (b1, b2):
    for r in bb: ax[0].text(r.get_x() + r.get_width() / 2, r.get_height(), f"{int(r.get_height()):,}", ha="center", va="bottom", fontsize=9.5)
ax[0].set_xticks(list(x)); ax[0].set_xticklabels(lab); ax[0].set_ylabel("cells (Yosys 0.33, xcup) [est]")
ax[0].set_title("(a) one replay slice's lane block and bs_ctrl [est]"); ax[0].legend(fontsize=9, loc="upper right"); ax[0].grid(axis="y", alpha=.3)
gb = [r for r in A["gh_before"] if r["sha"]][:8][::-1]
names = [r["sha"] for r in gb]; mins = [r["minutes"] for r in gb]
cols = [MA if r["conclusion"] == "cancelled" else TE for r in gb]
ax[1].bar(range(len(gb)), mins, 0.6, color="white", edgecolor=cols, hatch="//")
for i, r in enumerate(gb): ax[1].text(i, mins[i] + 0.3, r["conclusion"][:4], ha="center", fontsize=8.5, color=cols[i])
k0 = len(gb) + 0.6
ga = [r for r in A["gh_after"]]
if ga:
    for j, r in enumerate(ga):
        ax[1].bar(k0 + j, r["minutes"], 0.6, color="white", edgecolor=OR, hatch="xx")
        ax[1].text(k0 + j, r["minutes"] + 0.3, r["conclusion"][:4], ha="center", fontsize=8.5, color=OR)
    names += [r["name"].replace("icarus ", "") for r in ga]
else:
    ci = A["ci_local"]
    for j, p in enumerate(sorted(ci)):
        ax[1].bar(k0 + j, ci[p]["s"] / 60, 0.6, color="white", edgecolor=OR, hatch="xx"); names.append(f"part {p}\n(local, 2 CPUs)")
ax[1].axhline(20, color="k", ls=":", lw=1); ax[1].text(0, 20.4, "old job limit 20 min", fontsize=9)
ax[1].set_xticks([i for i in range(len(gb))] + [k0 + j for j in range(len(names) - len(gb))]); ax[1].set_xticklabels(names, rotation=45, fontsize=8.5, ha="right")
ax[1].set_ylabel("wall time [min]"); ax[1].set_title("(b) sv-regression CI: one job (Runs 26–32) vs 4 parallel parts [meas]"); ax[1].grid(axis="y", alpha=.3)
plt.tight_layout(); plt.savefig(os.path.join(H, "R33_2_cost.png"), dpi=170); plt.close()
# ---- verification
fig, ax = plt.subplots(1, 2, figsize=(13, 4.4), gridspec_kw={"width_ratios": [1.3, 1]})
b = A["bounds"]
rows = [("bounds: Run-32 RTL fails first\n(BAD 9, 10 run and wrap)", sum(r["verdict"] == "FAIL" for r in b if r["rtl"] == "pre"), sum(1 for r in b if r["rtl"] == "pre")),
        ("bounds: Run-33 RTL\n(BAD 9, 10, 11)", sum(r["verdict"] == "PASS" for r in b if r["rtl"] in ("post", "post8k") and r["bad"]), sum(1 for r in b if r["rtl"] in ("post", "post8k") and r["bad"])),
        ("bounds: FAULT_CTL 14\n(check off, must FAIL)", sum(r["verdict"] == "FAIL" for r in b if r["rtl"] == "F14"), sum(1 for r in b if r["rtl"] == "F14")),
        ("lane: engine + core runs\n(Run-33 RTL)", A["lane_pos"]["new_pass"], A["lane_pos"]["new_n"]),
        ("lane: faults 7–9 caught", sum(v == "caught" for v in A["lane_faults"].values()), len(A["lane_faults"])),
        (f"bs_core fuzz (new seeds 100–{99 + A['fuzz']['n']})", A["fuzz"]["passed"], A["fuzz"]["n"])]
for i, (nm, ok, n) in enumerate(rows):
    ax[0].barh(i, n, color="white", edgecolor="#999", hatch="..")
    ax[0].barh(i, ok, color="white", edgecolor=TE if ok == n else MA, hatch="//")
    ax[0].text(max(n, 1) * 1.01, i, f"{ok} / {n}", va="center", fontsize=10)
ax[0].set_yticks(range(len(rows))); ax[0].set_yticklabels([r[0] for r in rows], fontsize=9.5); ax[0].invert_yaxis()
ax[0].set_xscale("symlog", linthresh=10); ax[0].set_xlabel("runs (hatched teal = as expected)")
ax[0].set_title(f"(a) Run-33 verification [sim]; lane update exhaustive: {A['lane_equiv']['cases']/1e6:.1f} M cases, {A['lane_equiv']['mismatches']} mismatches", fontsize=10.5)
P = A["lane_pairs"]
if P:
    ax[1].scatter([p["old"] for p in P], [p["d"] for p in P], c=[TE if p["set"] == "base" else (OR if p["set"] == "perf" else MA) for p in P], s=28)
    ax[1].set_xscale("log"); ax[1].set_xlabel("Run-32 cycles per run (log)"); ax[1].set_ylabel("Run 33 − Run 32 [cycles]")
    for s, c in [("base", TE), ("perf", OR), ("core", MA)]: ax[1].scatter([], [], c=c, label=s)
    ax[1].legend(fontsize=9); ax[1].grid(alpha=.3)
ax[1].set_title("(b) cost of the 2 extra lane stages per run [sim]", fontsize=10.5)
plt.tight_layout(); plt.savefig(os.path.join(H, "R33_3_verif.png"), dpi=170); plt.close(); print("charts ok")
