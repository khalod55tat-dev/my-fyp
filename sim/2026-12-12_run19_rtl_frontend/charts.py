"""Run 19 charts: R19_2 RTL timeline (front-end + planner) on real matrices, R19_3 Yosys estimate per version
(LUT levels, LUTs), R19_4 plan entries per scale group vs the planner / slice rates.
usage (repo root): python3 sim/2026-12-12_run19_rtl_frontend/charts.py   (after analyse.py)"""
import os, json, csv, numpy as np, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11})
TEAL, ORANGE, MAROON, GREY = "#1b8db6", "#f2603d", "#a0526e", "#888888"
A = json.load(open(f"{HERE}/analysis.json"))
src = A["source"]; fn = f"{HERE}/cycles_{src}_bp0.csv"
rows = list(csv.DictReader(open(fn)))
ROOT = os.path.abspath(f"{HERE}/../.."); meta = json.load(open(f"{ROOT}/work/run19/vectors_real/cases.json" if src == "real" else f"{HERE}/vectors/real_mini/cases.json"))
# ---- R19_2 ----
fig, (ax, bx) = plt.subplots(1, 2, figsize=(13, 4.6), gridspec_kw=dict(width_ratios=[1.6, 1]))
sel = [(r, m) for r, m in zip(rows, meta) if m["name"].startswith("en.13.") and ".t1." in m["name"] and m["name"].endswith("N3.0")]
for i, (r, m) in enumerate(sel):
    d = int(r["d_in"]); sc, fi, fe, pl = int(r["scan"]), int(r["first"]), int(r["fe_done"]), int(r["pl_done"]); y = len(sel) - 1 - i
    ax.barh(y + 0.18, d // 4 + 2, left=0, height=0.32, color="white", edgecolor=TEAL, hatch="//", label="pass 1: histogram (4 col/cycle)" if i == 0 else None)
    ax.barh(y + 0.18, sc - d // 4 - 2, left=d // 4 + 2, height=0.32, color=MAROON, label="sum + scan + r (18 cycles)" if i == 0 else None)
    ax.barh(y + 0.18, fe - sc, left=sc, height=0.32, color="white", edgecolor=ORANGE, hatch="\\\\", label="pass 2: tier map" if i == 0 else None)
    ax.barh(y - 0.18, pl - fi, left=fi, height=0.32, color=ORANGE, alpha=0.85, label="planner: Plan RAM entries" if i == 0 else None)
    ax.plot([fi, fi], [y - 0.4, y + 0.4], color="k", lw=1.2)
    ax.text(pl + 15, y - 0.18, f"{m['entries']} entries", va="center", fontsize=9)
    ax.text(fi, y + 0.45, f"replay may start @ {fi}", fontsize=8, ha="center")
ax.set_yticks(range(len(sel))); ax.set_yticklabels([m["name"].split(".")[2] + f" (d_in {m['d_in']})" for _, m in sel][::-1])
ax.set_xlabel("cycles at 250 MHz from start (RTL, Icarus) [sim]"); ax.set_title("Layer 13, N3.0, real token: front-end + planner timeline")
ax.set_xlim(0, max(int(r["pl_done"]) for r, _ in sel) * 1.18); ax.legend(fontsize=8, loc="upper right"); ax.grid(axis="x", alpha=0.3)
pts = [p for p in ("N3.0", "N3.5", "D4") if p in A["token"]]
ex = [A["token"][p]["exposed_pct"] for p in pts]
b = bx.bar(range(len(pts)), ex, color="white", edgecolor=TEAL, hatch="//", width=0.55, label="RTL: start → first entry, summed over 112 matrices")
for k, v in enumerate(ex): bx.text(k, v + 0.05, f"{v:.2f} %\n({A['token'][pts[k]]['exposed_ms']:.3f} ms)", ha="center", fontsize=9)
bx.axhline(2.3, color=MAROON, ls="--", lw=1); bx.text(len(pts) - 0.5, 2.36, "Run 9 cycle model: front-end 2.3 % (N3.0)", color=MAROON, fontsize=9, ha="right")
bx.set_xticks(range(len(pts))); bx.set_xticklabels(pts); bx.set_ylabel("exposed front-end, % of engine time per token")
bx.set_ylim(0, 3.2); bx.set_title("Exposed front-end per token [sim]"); bx.legend(fontsize=8, loc="upper left"); bx.grid(axis="y", alpha=0.3)
fig.tight_layout(); fig.savefig(f"{HERE}/R19_2_rtl_timeline.png", dpi=160); plt.close(fig)
# ---- R19_3 ----
H = A["synth_history"]
fig, (ax, bx) = plt.subplots(1, 2, figsize=(11, 3.8))
for ax_, key, ttl in ((ax, "lut_levels", "longest path, 6-input LUT levels (ABC)"), (bx, "LUT", "LUTs (synth_xilinx, UltraScale+)")):
    labs, vals, cols, hs = [], [], [], []
    for h in H:
        if h[key] is None: continue
        labs.append(f"{h['block'].replace('bs_', '')}\n{h['version'].split()[0]}"); vals.append(h[key])
        cols.append(TEAL if "front" in h["block"] else ORANGE); hs.append("//" if h["version"] == "v1" else ("xx" if h["version"] == "v2" else ""))
    for k, (v, c, hh) in enumerate(zip(vals, cols, hs)):
        ax_.bar(k, v, color="white" if hh else c, edgecolor=c, hatch=hh, width=0.6); ax_.text(k, v * 1.02, str(v), ha="center", fontsize=9)
    ax_.set_xticks(range(len(labs))); ax_.set_xticklabels(labs, fontsize=9); ax_.set_title(ttl, fontsize=11); ax_.grid(axis="y", alpha=0.3)
ax.axhline(8, color=MAROON, ls="--", lw=1); ax.text(0, 9.5, "≈ 8–10 levels fit 4 ns (rule of thumb, not a timing report)", color=MAROON, fontsize=8)
fig.suptitle("RTL timing fixes in Run 19: Yosys 0.33 estimate (v1 first version, v2/v3 fixes; not Vivado) [est]", fontsize=11)
fig.tight_layout(); fig.savefig(f"{HERE}/R19_3_synth_versions.png", dpi=160); plt.close(fig)
# ---- R19_4 ----
if os.path.exists(f"{HERE}/entries_hist.json"):
    EH = json.load(open(f"{HERE}/entries_hist.json")); fig, ax = plt.subplots(figsize=(10, 3.8))
    for p, c in (("N3.0", TEAL), ("N3.5", MAROON), ("S2.5", ORANGE), ("D4", GREY)):
        h = np.array(EH[p]); x = np.arange(len(h)); m = h > 0
        ax.step(x[m], h[m] / h.sum(), where="mid", color=c, lw=1.8, label=f"{p} (max {x[m].max()})")
    ax.axvline(28, color="k", ls="--", lw=1); ax.text(29, 0.2, "28: planner slower than pass 2\n(32 cycles per group)", fontsize=9)
    ax.axvline(60, color=MAROON, ls="--", lw=1); ax.text(61, 0.02, "60: slower than 4 slices\n(≥ 64 cycles per group)", fontsize=9, color=MAROON)
    ax.set_yscale("log"); ax.set_xlabel("Plan RAM entries in one scale group (SC + N0 runs + N1 runs)"); ax.set_ylabel("fraction of groups")
    ax.set_title(f"Planner load on real activations ({A['n_cases']} matrix runs, 2 prompts × 2 tokens × 112 matrices × 4 points) [meas]")
    ax.legend(fontsize=9); ax.grid(alpha=0.3); fig.tight_layout(); fig.savefig(f"{HERE}/R19_4_entries_per_group.png", dpi=160); plt.close(fig)
print("ok")
