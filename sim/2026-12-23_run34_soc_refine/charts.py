"""Run 34 charts from analysis.json:
  R34_2_soc_refine_timeline.png  (a) synthetic program: bs.run -> token cycles per record, split pass 1 / pass 2 [sim];
                                 (b) firmware control cost per record (CSR writes, bs.cfg + bs.run) in CPU cycles [sim];
                                 (c) real head from firmware vs the Run-32 bs_core testbench [sim]
  R34_3_soc_refine_verif.png     verification matrix: every record x check, plus the planted CSR faults [sim]
usage (repo root): python3 sim/2026-12-23_run34_soc_refine/charts.py"""
import os, json
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt; import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(f"{HERE}/analysis.json"))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11, "hatch.linewidth": 0.6})
TEAL, ORANGE, MAROON = "#1b8db6", "#f2603d", "#a0526e"
R = A["runs"]; s = R["syn_s1"]
fig, ax = plt.subplots(1, 3, figsize=(13, 4.6), gridspec_kw=dict(width_ratios=[1.25, 1.1, 1]))
# (a)
names = {0: "0 bad RQ", 1: "1 K64", 2: "2 G16", 3: "3 K256\ny_dst 7678", 4: "4 y_dst\n7679", 5: "5 G128", 6: "6 K64"}
lab, p1, p2 = [], [], []
di = 0
for x in s["records"]:
    lab.append(names[x["record"]])
    if x["status"] == "00010005":
        d = s["descs"][di]; di += 1; p2.append(d["p2cyc"]); p1.append(d["to_token"] - d["p2cyc"])
    else: p1.append(x["run_wait"]); p2.append(0)
xx = np.arange(len(lab))
ax[0].bar(xx, p1, color="white", edgecolor=TEAL, hatch="///", label="pass 1 + overlap (until pass 2 starts)")
ax[0].bar(xx, p2, bottom=p1, color="white", edgecolor=ORANGE, hatch="\\\\\\", label="pass-2 cycles (refine unit busy)")
for i, (a, b) in enumerate(zip(p1, p2)): ax[0].text(i, a + b + 300, f"{a + b:,}" if b else "rejected", ha="center", fontsize=8.5)
ax[0].set_xticks(xx); ax[0].set_xticklabels(lab, fontsize=8.5); ax[0].set_ylabel("cycles from bs.run (250 MHz)")
ax[0].set_title("(a) synthetic program, seed 1 [sim]", fontsize=11); ax[0].legend(fontsize=8, loc="upper left"); ax[0].set_ylim(0, max(p1[i] + p2[i] for i in range(len(p1))) * 1.25)
# (b)
csr = [x["csr"] for x in s["records"]]; cr = [x["cfg_run"] for x in s["records"]]
ax[1].bar(xx, csr, color="white", edgecolor=MAROON, hatch="xx", label="CSR writes (+ rk_ok poll)")
ax[1].bar(xx, cr, bottom=csr, color="white", edgecolor=TEAL, hatch="///", label="bs.cfg + bs.run")
for i in range(len(xx)): ax[1].text(i, csr[i] + cr[i] + 5, str(csr[i] + cr[i]), ha="center", fontsize=8.5)
ax[1].set_xticks(xx); ax[1].set_xticklabels(lab, fontsize=8.5); ax[1].set_ylabel("CPU cycles per record")
ax[1].set_title("(b) firmware control per head record [sim]", fontsize=11); ax[1].legend(fontsize=8, loc="upper left"); ax[1].set_ylim(0, max(csr) * 1.5)
# (c)
r32 = A["run32_real"]; bars = []
for t, case, nm in (("real_a", "real_en_p37_S2_K512", "greedy K 512"), ("real_b", "real_en_p37_S2G_K128_T0.7", "Gumbel K 128\nT 0.7")):
    rr = [x for x in R.get(t, {}).get("records", []) if x["status"] == "00010005"]
    if rr and case in r32: bars.append((nm, r32[case]["done"], rr[-1]["run_wait"]))
if bars:
    xb = np.arange(len(bars)); w = 0.36
    ax[2].bar(xb - w / 2, [b[1] / 1e3 for b in bars], w, color="white", edgecolor=TEAL, hatch="///", label="Run 32: bs_core testbench")
    ax[2].bar(xb + w / 2, [b[2] / 1e3 for b in bars], w, color="white", edgecolor=ORANGE, hatch="\\\\\\", label="Run 34: firmware on bs_soc")
    for i, b in enumerate(bars):
        ax[2].text(i - w / 2, b[1] / 1e3 + 10, f"{b[1]:,}", ha="center", fontsize=8, rotation=90, va="bottom")
        ax[2].text(i + w / 2, b[2] / 1e3 + 10, f"{b[2]:,}", ha="center", fontsize=8, rotation=90, va="bottom")
    ax[2].set_xticks(xb); ax[2].set_xticklabels([b[0] for b in bars]); ax[2].set_ylim(0, 1100)
    ax[2].set_ylabel("k cycles per head token"); ax[2].legend(fontsize=8, loc="lower center")
else:
    ax[2].text(0.5, 0.5, "real runs not finished", ha="center", transform=ax[2].transAxes)
ax[2].set_title("(c) real Qwen3-0.6B head, 'en' p37 [sim]", fontsize=11)
for a in ax: a.spines[["top", "right"]].set_visible(False)
fig.tight_layout(); fig.savefig(f"{HERE}/R34_2_soc_refine_timeline.png", dpi=150); plt.close(fig)

# verification matrix
checks = ["status", "BEATS", "AXI reads", "JOBS", "check word", "token row", "score", "z", "words once"]
rows, M = [], []
for t, r in R.items():
    if t.startswith("fault"): continue
    for x in r["records"]:
        rows.append(f"{t} r{x['record']}"); M.append([1 if r["verdict"] == "PASS" else 0] * len(checks))
fig, ax = plt.subplots(1, 2, figsize=(13, 0.2 * max(len(rows), 8) + 1.6), gridspec_kw=dict(width_ratios=[2.2, 1]))
if rows:
    ax[0].imshow(np.array(M), cmap=matplotlib.colors.ListedColormap(["#f6c5b8", "#cfe8f3"]), vmin=0, vmax=1, aspect="auto")
    ax[0].set_yticks(range(len(rows))); ax[0].set_yticklabels(rows, fontsize=8); ax[0].set_xticks(range(len(checks)))
    ax[0].set_xticklabels(checks, rotation=30, ha="right", fontsize=9)
    for i in range(len(rows)):
        for j in range(len(checks)): ax[0].text(j, i, "✓" if M[i][j] else "✗", ha="center", va="center", fontsize=8, fontfamily="DejaVu Sans", color=TEAL if M[i][j] else ORANGE)
ax[0].set_title(f"(a) positive runs: {A['n_pos_pass']} / {A['n_pos']} PASS (every field = golden) [sim]", fontsize=11)
fl = [(t, r) for t, r in R.items() if t.startswith("fault")]
desc = {5: "RQ_BASE write ignored", 6: "RSC_BASE → RQ_BASE", 7: "RSX write ignored", 8: "RINVT write ignored"}
for i, (t, r) in enumerate(fl):
    ax[1].barh(i, 1, color="#cfe8f3" if r["verdict"] == "FAIL" else "#f6c5b8", edgecolor="black", lw=0.5)
    ax[1].text(0.5, i, f"FAULT_CSR {r['fault_csr']}: {desc.get(r['fault_csr'], '')}\n→ {'caught (FAIL)' if r['verdict'] == 'FAIL' else 'MISSED'}", ha="center", va="center", fontsize=9)
ax[1].set_xlim(0, 1); ax[1].set_yticks([]); ax[1].set_xticks([]); ax[1].invert_yaxis()
ax[1].set_title(f"(b) planted faults: {A['n_neg_fail']} / {A['n_neg']} caught [sim]", fontsize=11)
for sp in ax[1].spines.values(): sp.set_visible(False)
fig.tight_layout(); fig.savefig(f"{HERE}/R34_3_soc_refine_verif.png", dpi=150); plt.close(fig)
print("charts ok")
