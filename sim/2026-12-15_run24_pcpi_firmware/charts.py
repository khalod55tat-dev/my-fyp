"""Run 24 charts from analysis.json [sim]. R24_2: firmware timeline of one real layer + PCPI control cost;
R24_3: one hardware chain vs three separate runs, and the engine counters per matrix.
usage (repo root): python3 sim/2026-12-15_run24_pcpi_firmware/charts.py"""
import os, json, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(f"{HERE}/analysis.json"))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11})
TEAL, ORANGE, MAROON, GREY = "#1b8db6", "#f2603d", "#a0526e", "#bbbbbb"
L13 = A["L13"]["records"]
# ---------------- R24_2
fig, ax = plt.subplots(1, 2, figsize=(14, 5.2), gridspec_kw=dict(width_ratios=[1.6, 1]))
a = ax[0]; t = 0
for r in L13:
    y = -r["record"]
    segs = [(r["copy"], GREY, "x copy + descriptor write (VU stand-in)", None), (r["cfg_run"], ORANGE, "bs.cfg + bs.run", None),
            (r["cyc_busy"], TEAL, "engine busy (CYC_BUSY)", None), (r["wait_extra"], MAROON, "bs.wait returns", None),
            (r["stat8"], ORANGE, "8 × bs.stat", "///")]
    x0 = 0
    for w, c, lab, h in segs:
        a.barh(y, w, left=x0, color=c, hatch=h, edgecolor="black", lw=0.5, label=lab if r["record"] == 0 else None); x0 += w
    a.text(x0 + 400, y, f"{r['cyc_busy']} + {r['control']} ctl", va="center", fontsize=9)
a.set_yticks([-r["record"] for r in L13]); a.set_yticklabels([f"{r['record']}: {r['what']}" for r in L13])
a.set_xlabel("PL cycles (250 MHz) from the start of the run's firmware step"); a.set_xlim(0, 1.25 * max(r["copy"] + r["cyc_busy"] for r in L13))
a.set_title("(a) Layer 13, N3.0: firmware runs (one row per mailbox record) [sim]"); a.legend(fontsize=8, loc="lower right")
b = ax[1]; Ls = [k for k in ("L0", "L13", "L27") if k in A]
import numpy as np
xs = np.arange(len(Ls)); w = 0.38
busy = [A[k]["layer_busy"] for k in Ls]; ctl = [A[k]["layer_control"] for k in Ls]
b.bar(xs - w / 2, busy, w, color=TEAL, hatch="//", edgecolor="black", label="engine busy, 4 matrices")
b.bar(xs + w / 2, ctl, w, color=ORANGE, hatch="\\\\", edgecolor="black", label="PCPI control (cfg+run, wait, 8 stat) × 4")
for i, k in enumerate(Ls): b.text(xs[i] + w / 2, ctl[i] * 1.4, f"{A[k]['control_pct']:.2f} %", ha="center", fontsize=10, color=MAROON)
b.set_yscale("log"); b.set_xticks(xs); b.set_xticklabels([f"layer {k[1:]}" for k in Ls]); b.set_ylabel("cycles (log)")
b.set_title("(b) Control cost vs engine time per layer [sim]"); b.legend(fontsize=8, loc="center right")
fig.tight_layout(); fig.savefig(f"{HERE}/R24_2_firmware_timeline.png", dpi=150)
# ---------------- R24_3
fig, ax = plt.subplots(1, 2, figsize=(14, 4.8))
a = ax[0]
for i, k in enumerate(Ls):
    rr = A[k]["records"]; sep = sum(rr[j]["cyc_busy"] for j in (0, 1, 3)); ch = rr[4]["cyc_busy"]
    sep_all = sep + sum(rr[j]["control"] + rr[j]["copy"] for j in (0, 1, 3)); ch_all = ch + rr[4]["control"] + rr[4]["copy"]
    a.bar(i - 0.2, sep, 0.38, color=TEAL, hatch="//", edgecolor="black", label="3 separate runs: engine busy" if i == 0 else None)
    a.bar(i + 0.2, ch, 0.38, color=MAROON, hatch="..", edgecolor="black", label="1 chain (w6 links): engine busy" if i == 0 else None)
    a.text(i + 0.2, ch * 1.01, f"{100 * (sep - ch) / sep:+.2f} %\nfaster", ha="center", va="bottom", fontsize=9)
a.set_xticks(range(len(Ls))); a.set_xticklabels([f"layer {k[1:]}\nqkv + o + down" for k in Ls]); a.set_ylabel("cycles"); a.set_ylim(0, 85000)
a.set_title("(a) Descriptor chain vs three bs.run / bs.wait pairs [sim]"); a.legend(fontsize=9, loc="lower right")
b = ax[1]; names = ["qkv", "o", "gate;up", "down"]
for i, k in enumerate(Ls):
    rr = A[k]["records"]
    b.plot(names, [rr[j]["util"] for j in range(4)], marker="os^"[i], color=[TEAL, ORANGE, MAROON][i], label=f"layer {k[1:]}")
b.set_ylim(0.6, 1.0); b.set_ylabel("BEATS_TOTAL / (4 · CYC_BUSY)"); b.grid(alpha=0.3)
b.set_title("(b) HP-port utilisation read by firmware (bs.stat) [sim]"); b.legend(fontsize=9)
fig.tight_layout(); fig.savefig(f"{HERE}/R24_3_chain_util.png", dpi=150); print("charts ok")
