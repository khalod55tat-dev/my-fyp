"""Run 25 chart R25_2: formal results per job. (a) solver time (hatched bars; teal = PASS to the bound, orange = FAIL as
expected, maroon = unexpected); (b) counterexample length in cycles for every caught bug / planted fault.
usage: python3 charts.py  (after analyse.py)"""
import os, json
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11})
HERE = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(os.path.join(HERE, "analysis.json")))
TEAL, ORANGE, MAROON = "#1b8db6", "#f2603d", "#a0526e"
jobs = [j for j in A if "block" in A[j]]
fig, ax = plt.subplots(1, 2, figsize=(14, 5.6), gridspec_kw={"width_ratios": [1.25, 1]})
lab = [j.replace("fv_", "") for j in jobs]
col = [(TEAL if A[j]["status"] in ("PASS", "BOUNDED") else ORANGE) if A[j]["as_expected"] else MAROON for j in jobs]
y = range(len(jobs))
ax[0].barh(y, [max(A[j]["seconds"], 1) for j in jobs], color=col, hatch=["//" if A[j]["status"] != "FAIL" else "xx" for j in jobs], edgecolor="black", lw=0.6)
for i, j in enumerate(jobs):
    r = A[j]; t = r["status"] + (f" (cex {r['cex_steps']} cyc)" if "cex_steps" in r else "")
    ax[0].text(max(r["seconds"], 1) * 1.08, i, t, va="center", fontsize=9)
ax[0].set_yticks(list(y)); ax[0].set_yticklabels(lab, fontsize=9.5); ax[0].invert_yaxis(); ax[0].set_xscale("log")
ax[0].set_xlabel("ABC bmc3 wall time (s, 1 CPU, log)"); ax[0].set_xlim(1, 4000)
ax[0].set_title("(a) every job: teal = no violation to the bound, orange = FAIL as expected", fontsize=11)
fj = [j for j in jobs if "cex_steps" in A[j]]
ax[1].bar(range(len(fj)), [A[j]["cex_steps"] for j in fj], color=[ORANGE if "pre" not in j else MAROON for j in fj], hatch="xx", edgecolor="black", lw=0.6)
ax[1].set_xticks(range(len(fj))); ax[1].set_xticklabels([j.replace("fv_", "") for j in fj], rotation=40, ha="right", fontsize=9.5)
ax[1].set_ylabel("counterexample length (cycles from reset)")
ax[1].set_title("(b) caught: maroon = real Run-22 bugs, orange = planted faults", fontsize=11)
for i, j in enumerate(fj): ax[1].text(i, A[j]["cex_steps"] + 0.6, str(A[j]["cex_steps"]), ha="center", fontsize=9)
ax[1].grid(axis="y", alpha=0.3); ax[0].grid(axis="x", alpha=0.3)
fig.tight_layout(); fig.savefig(os.path.join(HERE, "R25_2_formal_results.png"), dpi=150); print("ok")
