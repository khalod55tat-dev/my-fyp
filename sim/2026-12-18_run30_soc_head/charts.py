"""Run 30 charts from analysis.json:
R30_2 (a) firmware view of each head record (CSR writes / bs.cfg + bs.run / engine until bs.wait returns) for the synthetic
      program and the real S2.0 head; (b) control cost per record in CPU cycles (hatched bars) [sim].
R30_3 (a) verification matrix: records x runs (PASS cells carry the engine cycles); (b) planted faults (mismatches) [sim]."""
import os, json, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import Patch
HERE = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(f"{HERE}/analysis.json"))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11})
TEAL, ORANGE, MAROON, GREY = "#1b8db6", "#f2603d", "#a0526e", "#9a9a9a"
R = A["runs"]
SYNLAB = ["0 Gumbel desc.\nbefore GSEED", "1 S2.0 K 64\ngreedy", "2 GSEED + TOK t\nS2.0 Gumbel K 16", "3 TOK t+1\n(no re-seed)",
          "4 N3.0 Gumbel\nK 32", "5 greedy again\n(CSRs set)"]
REALLAB = ["R0 Gumbel desc.\nbefore GSEED", "R1 real S2.0\nK 512 greedy", "R2 real S2.0\nGumbel K 128"]

fig, ax = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw=dict(width_ratios=[1.6, 1]))
rows = [(SYNLAB[x["record"]], x) for x in R["syn_s3"]["records"]]
if "real_s2" in R and R["real_s2"]["records"]: rows += [(REALLAB[x["record"]], x) for x in R["real_s2"]["records"]]
for i, (lab, x) in enumerate(rows):
    a = x["csr"]; b = a + x["cfg_run"]; c = b + x["run_wait"]
    for lo, hi, col, h in ((0, a, MAROON, None), (a, b, ORANGE, "////"), (b, c, TEAL, None)):
        ax[0].barh(i, hi - lo, left=lo + 1, color=col, hatch=h, edgecolor="black", lw=0.5)
    ctl = x["csr"] + x["cfg_run"]
    txt = "rejected: err + irq, 0 beats" if x["status"] == "00000007" else f"{x['run_wait']:,} cyc engine · control {ctl} cyc ({100 * ctl / (ctl + x['run_wait']):.2f} %)"
    ax[0].text(c * 1.15 + 1, i, txt, va="center", fontsize=9)
ax[0].set_xscale("log"); ax[0].set_xlim(1, 3e10)
ax[0].set_yticks(range(len(rows))); ax[0].set_yticklabels([r[0] for r in rows], fontsize=8.5); ax[0].invert_yaxis()
ax[0].set_xlabel("PicoRV32 cycles per record (log; 250 MHz) [sim]")
ax[0].legend(handles=[Patch(color=MAROON, label="CSR writes (GSEED + rk_ok poll, TOK, GSCALE, GSH; 33-cycle loop baseline)"),
                      Patch(facecolor=ORANGE, hatch="////", label="bs.cfg + bs.run"), Patch(color=TEAL, label="bs.run → bs.wait returns")],
             fontsize=8.5, loc="upper center", bbox_to_anchor=(0.45, -0.14), ncol=3, frameon=False)
ax[0].set_title("(a) firmware head runs through bs_soc: synthetic program (seed 3) + real head")
s = R["syn_s3"]["records"]
cats = [("no CSR\nwrite", s[1]["csr"]), ("TOK, GSCALE,\nGSH", s[3]["csr"]), ("GSEED + poll\n+ 3 CSRs", s[2]["csr"]),
        ("bs.cfg +\nbs.run", s[1]["cfg_run"])]
ax[1].bar(range(len(cats)), [v for _, v in cats], color=[GREY, MAROON, MAROON, ORANGE], hatch=[None, "\\\\", "xx", "////"], edgecolor="black", lw=0.6)
for i, (_, v) in enumerate(cats): ax[1].text(i, v + 3, f"{v}", ha="center", fontsize=10)
ax[1].set_xticks(range(len(cats))); ax[1].set_xticklabels([c for c, _ in cats], fontsize=9)
ax[1].set_ylabel("CPU cycles (incl. 2 rdcycle reads)"); ax[1].set_title(f"(b) control cost per head record; rk_ok after {s[2]['polls']} poll(s)")
plt.tight_layout(); plt.savefig(f"{HERE}/R30_2_soc_head_timeline.png", dpi=170); plt.close()

# R30_3
pos = [k for k in R if not k.startswith("fault")]; order = [k for k in ("syn_s1", "syn_s2", "syn_s3", "syn_harsh", "real_s2") if k in pos]
nrec = max(len(R[k]["records"]) for k in order)
M = np.full((len(order), nrec), np.nan); T = [["" for _ in range(nrec)] for _ in order]
for i, k in enumerate(order):
    ok = R[k]["final"] and R[k]["final"]["result"] == "PASS"
    for x in R[k]["records"]:
        M[i, x["record"]] = 1.0 if ok else 0.0
        T[i][x["record"]] = ("rej." if x["status"] == "00000007" else f"{x['run_wait'] / 1e3:.1f}k") if ok else "FAIL"
fig, ax = plt.subplots(1, 2, figsize=(13, 3.8), gridspec_kw=dict(width_ratios=[1.5, 1]))
from matplotlib.colors import ListedColormap
ax[0].imshow(M, cmap=ListedColormap(["#f6c9c0", "#cfe8f3"]), vmin=0, vmax=1, aspect="auto")
for i in range(len(order)):
    for j in range(nrec): ax[0].text(j, i, T[i][j], ha="center", va="center", fontsize=9)
lab = {"syn_s1": "syn seed 1", "syn_s2": "syn seed 2", "syn_s3": "syn seed 3", "syn_harsh": "syn harsh BFM", "real_s2": "real S2.0 head"}
ax[0].set_yticks(range(len(order))); ax[0].set_yticklabels([lab[k] for k in order])
ax[0].set_xticks(range(nrec)); ax[0].set_xticklabels([f"rec {j}" for j in range(nrec)])
ax[0].set_title("(a) every record PASS (cells: engine cycles bs.run → bs.wait; rej. = rejected as intended)", fontsize=10.5)
fl = [k for k in sorted(R) if k.startswith("fault")]
names = {"fault_csr1": "CSR1 GSEED_HI does\nnot start key sched.", "fault_csr2": "CSR2 TOK\nignored", "fault_csr3": "CSR3 GSEED\nhalves swapped",
         "fault_csr4": "CSR4 GSH write\n→ GSCALE", "fault_pcpi1": "PCPI1 wait\ndoes not wait", "fault_pcpi2": "PCPI2 cfg\naddr + 1", "fault_pcpi3": "PCPI3 job id\nnot counted"}
v = [R[k]["final"]["mismatches"] if R[k]["final"] else 0 for k in fl]
cols = [MAROON if R[k]["final"] and R[k]["final"]["result"] == "FAIL" else GREY for k in fl]
ax[1].barh(range(len(fl)), v, color=cols, hatch="//", edgecolor="black", lw=0.5)
for i, x in enumerate(v): ax[1].text(x + 3, i, f"{x} → FAIL" if cols[i] == MAROON else "not caught", va="center", fontsize=9)
ax[1].set_yticks(range(len(fl))); ax[1].set_yticklabels([names.get(k, k) for k in fl], fontsize=8); ax[1].invert_yaxis()
ax[1].set_xlim(0, max(v) * 1.35 if v else 1); ax[1].set_xlabel("mismatches reported by tb_soc_head")
ax[1].set_title(f"(b) planted faults: {sum(c == MAROON for c in cols)} / {len(fl)} caught")
plt.tight_layout(); plt.savefig(f"{HERE}/R30_3_soc_head_verif.png", dpi=170); plt.close(); print("charts ok")
