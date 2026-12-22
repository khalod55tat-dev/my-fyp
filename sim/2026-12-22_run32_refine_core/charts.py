"""Run 32 charts (Liberation Serif, teal / orange / maroon, hatched bars):
R32_2_head_timeline.png : (a) end of one real LM-head token, one descriptor: engine end, tracker words, pass-2 words,
                           token, vs the Run 29 + Run 31 serial sum; (b) cycles per refined row by run set [sim]
R32_3_verif.png         : positive runs / rejected descriptors / pass-2 bus error / planted faults [sim]
usage: python3 charts.py (after analyse.py)"""
import os, json, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
H = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(f"{H}/analysis.json"))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11, "hatch.linewidth": 0.6})
TEAL, ORANGE, MAROON, GREY = "#1b8db6", "#f2603d", "#a0526e", "#888888"

fig, ax = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw={"width_ratios": [1.7, 1]})
real = [e for e in A["real"]]
rows = {r[0]: r for r in []}
import csv
C = {os.path.basename(r[0]): r for r in csv.reader(open(f"{H}/cycles.csv")) if "real_" in r[0] and r[1] == "0"}
y = 0; labels = []
for e in real:
    r = C[e["name"]]; fin, ftk, ltk, frf, lrf, done = int(r[10]), int(r[11]), int(r[12]), int(r[13]), int(r[14]), int(r[8])
    t0 = fin - 2000
    ax[0].barh(y + 0.22, fin - t0, left=t0, height=0.36, color=TEAL, alpha=0.35, edgecolor=TEAL, hatch="//", label="pass 1 (engine; tail shown)" if y == 0 else None)
    ax[0].barh(y + 0.22, ltk - ftk, left=ftk, height=0.36, color="white", edgecolor=TEAL, hatch="xx", label="tracker words (extract-min)" if y == 0 else None)
    ax[0].barh(y - 0.18, lrf - frf, left=frf, height=0.36, color="white", edgecolor=ORANGE, hatch="\\\\", label="pass-2 refine words" if y == 0 else None)
    ax[0].plot([done, done], [y - 0.4, y + 0.45], color=MAROON, lw=2, label="token words, RUN ends" if y == 0 else None)
    if "serial_estimate" in e:
        ax[0].plot([e["serial_estimate"], e["serial_estimate"]], [y - 0.4, y + 0.45], color=GREY, lw=1.5, ls="--",
                   label="Run 29 + Run 31 serial" if y == 0 else None)
    nm = e["name"].replace("real_", "").split("_"); lab = f"{nm[0]} {nm[1]} " + ("Gumbel " if "S2G" in e["name"] else "greedy ") + " ".join(nm[3:])
    labels.append(lab + f"\n{e['done']} cyc")
    y += 1
ax[0].set_yticks(range(len(labels))); ax[0].set_yticklabels(labels, fontsize=9)
ax[0].set_xlabel("cycle since bs.run (250 MHz)"); ax[0].legend(fontsize=8.5, loc="upper right", framealpha=0.95)
ax[0].set_title("(a) end of one real Qwen3-0.6B LM-head token, one descriptor [sim]", fontsize=11)
ax[0].grid(axis="x", ls=":", alpha=0.5)
# (b) cycles per row, synthetic sets
sets = {}
for e in A["runs"]:
    key = ("real" if e["name"].startswith("real") else f"lat {e['lat']}" + (f", SBR {e['sbr']}" if e["sbr"] < 100 else ""))
    sets.setdefault(key, []).append(e["cyc_per_row"])
ks = sorted(sets, key=lambda k: sum(sets[k]) / len(sets[k]))
ax[1].bar(range(len(ks)), [sum(sets[k]) / len(sets[k]) for k in ks], color="white", edgecolor=ORANGE, hatch="//")
for i, k in enumerate(ks):
    ax[1].plot([i] * len(sets[k]), sets[k], "o", color=MAROON, ms=4)
ax[1].axhline(16.25, color=GREY, ls=":", lw=1.2); ax[1].text(len(ks) - 0.5, 16.6, "port bound 16.25", ha="right", fontsize=9, color=GREY)
ax[1].set_xticks(range(len(ks))); ax[1].set_xticklabels(ks, rotation=25, ha="right", fontsize=8.5)
ax[1].set_ylabel("pass-2 cycles per row (first row .. done) / K"); ax[1].set_title("(b) pass 2 inside bs_core, by BFM setting [sim]", fontsize=11)
plt.tight_layout(); plt.savefig(f"{H}/R32_2_head_timeline.png", dpi=150); plt.close()

fig, ax = plt.subplots(figsize=(9, 3.6))
cats = ["positive runs\n(syn + real)", "rejected refine\ndescriptors / CSRs", "pass-2 SLVERR\n(err, irq, no hang)", "planted faults\n9-13 caught"]
tot = [A["n_pos"], A["n_bad"], A["n_p2err"], A["n_fault"]]; ok = [A["n_pos_pass"], A["bad_rejected"], A["p2err_pass"], A["faults_caught"]]
ax.bar(range(4), tot, color="white", edgecolor=GREY, hatch="..", label="runs")
ax.bar(range(4), ok, color=TEAL, alpha=0.45, edgecolor=TEAL, hatch="//", label="as expected")
for i in range(4): ax.text(i, tot[i] + 0.3, f"{ok[i]} / {tot[i]}", ha="center", fontsize=11)
ax.set_xticks(range(4)); ax.set_xticklabels(cats, fontsize=10); ax.set_ylabel("runs"); ax.legend(fontsize=9)
ax.set_title("Run 32 verification of the two-pass head in bs_core (tb_head2, Run-12 BFM) [sim]", fontsize=11)
ax.set_ylim(0, max(tot) * 1.2); plt.tight_layout(); plt.savefig(f"{H}/R32_3_verif.png", dpi=150); plt.close(); print("charts ok")
