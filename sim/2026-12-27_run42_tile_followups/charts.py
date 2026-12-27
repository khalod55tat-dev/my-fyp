"""Run 42 charts (after analyse.py):
R42_2 model calibration against the RTL (errors before / after; O 32 / 64 check),
R42_3 outstanding reads vs HP latency (L13 o, one engine) and the NM2 token table with O / L.
usage (repo root): python3 sim/2026-12-27_run42_tile_followups/charts.py"""
import os, json, matplotlib
matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__)); A = json.load(open(f"{HERE}/analysis.json"))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 11, "hatch.linewidth": 0.6})
TEAL, ORANGE, MAROON = "#1b8db6", "#f2603d", "#a0526e"
C = A["calib"]["rows"]

def short(c): return c.replace("en.", "L").replace(".t1.", " ").replace(".hs", " hs")

# ---------------- R42_2
fig, ax = plt.subplots(1, 2, figsize=(15, 4.8), gridspec_kw=dict(width_ratios=[2.2, 1]))
o16 = [r for r in C if r["O"] == 16]; x = range(len(o16)); w = 0.27
e39 = [100 * (r["run39_model"] / r["rtl"] - 1) for r in o16]
e0 = [100 * (r["model_ord0"] / r["rtl"] - 1) for r in o16]
e1 = [100 * r["err"] for r in o16]
ax[0].bar([i - w for i in x], e39, w, color="white", edgecolor=MAROON, hatch="xxx", label="Run-39 model (DDR, 300 ns, plan order)")
ax[0].bar(list(x), e0, w, color="white", edgecolor=ORANGE, hatch="\\\\\\", label="BFM memory, plan order (ORD 0)")
ax[0].bar([i + w for i in x], e1, w, color="white", edgecolor=TEAL, hatch="///", label=f"BFM memory + ORD 1 (calibrated, pipe {A['calib']['best_pipe']})")
ax[0].axhline(0, color="k", lw=0.8)
ax[0].set_xticks(list(x)); ax[0].set_xticklabels([f"{short(r['case'])}\nh {r['h']}" for r in o16], fontsize=8.5)
ax[0].set_ylabel("model / RTL cycles − 1 (%)"); ax[0].legend(fontsize=9, loc="lower left")
ax[0].set_title("(a) engine model vs RTL (tb_core41, nominal BFM, 16 outstanding), real Qwen3-0.6B [sim]")
oo = [r for r in C if r["O"] != 16]
lab = [f"{short(r['case'])}\nO {r['O']}" for r in oo]
ax[1].bar([i - 0.2 for i in range(len(oo))], [r["rtl"] / 1000 for r in oo], 0.4, color="white", edgecolor=TEAL, hatch="///", label="RTL")
ax[1].bar([i + 0.2 for i in range(len(oo))], [r["model"] / 1000 for r in oo], 0.4, color="white", edgecolor=ORANGE, hatch="\\\\\\", label="calibrated model")
ax[1].set_xticks(range(len(oo))); ax[1].set_xticklabels(lab, fontsize=7.5, rotation=40, ha="right")
ax[1].set_ylabel("matrix cycles (thousands)"); ax[1].set_ylim(12, 30); ax[1].legend(fontsize=9)
ax[1].set_title(f"(b) check: 32 / 64 outstanding (not fitted)\nMAE all {len(C)} runs {100 * A['calib_mae']:.2f} %, max {100 * A['calib_max']:.2f} %")
for a in ax: a.grid(axis="y", alpha=0.3)
fig.tight_layout(); fig.savefig(f"{HERE}/R42_2_model_vs_rtl.png", dpi=160); plt.close(fig)

# ---------------- R42_3
L = A["lat_sweep"]; fig, ax = plt.subplots(1, 2, figsize=(15, 4.8))
cols = {1024: TEAL, 512: ORANGE, 256: MAROON, 128: "#333333"}
for h in L["h"]:
    for O, ls in ((16, "-"), (32, "--")):
        y = [L["cyc"][f"{h}|{O}|{l}"] / 1000 for l in L["L"]]
        ax[0].plot(L["L"], y, ls, color=cols[h], marker="o" if O == 16 else "s", ms=4,
                   label=f"h {h} (mean read {L['mean_read_beats'][str(h)]:.1f} beats), O {O}")
ax[0].axvspan(280, 600, color="#eeeeee", zorder=0); ax[0].set_ylim(12.4, 23.2); ax[0].text(290, 12.6, "published HP read latency ≈ 280–500+ ns (Run 9)", fontsize=8.5)
ax[0].set_xlabel("HP read latency L (ns)"); ax[0].set_ylabel("matrix cycles (thousands)")
ax[0].set_title("(a) real L13 o N3.0, one engine, calibrated model (DDR, ORD 1) [sim]"); ax[0].legend(fontsize=7.5, ncol=2, loc="upper left")
rows = [r for r in A["token"] if r["ctx"] == 512 and r["N"] == 8 and r["model"] == "Qwen3-0.6B"]
vars_ = ["R39", "O16_L300", "O16_L500", "O16_L600", "O32_L300", "O32_L500", "O32_L600"]
for j, (p, col, hat) in enumerate((("N3.0", TEAL, "///"), ("D4", ORANGE, "\\\\\\"))):
    ys = [[r for r in rows if r["var"] == v and r["point"] == p][0]["tok_s"] for v in vars_]
    ax[1].bar([i + (j - 0.5) * 0.4 for i in range(len(vars_))], ys, 0.4, color="white", edgecolor=col, hatch=hat,
              label=("BitSieve N3.0" if p == "N3.0" else "dense INT4 (D4)"))
    for i, yv in enumerate(ys): ax[1].text(i + (j - 0.5) * 0.4, yv + 3, f"{yv:.0f}", ha="center", fontsize=8)
ax[1].set_xticks(range(len(vars_))); ax[1].set_xticklabels(["Run 39\n(O16, 300,\nplan order)"] + [v.replace("_L", "\n") + " ns\nORD 1" for v in vars_[1:]], fontsize=8.5)
ax[1].set_ylim(250, 370); ax[1].set_ylabel("tok/s (ctx 512)"); ax[1].legend(fontsize=9, loc="upper right")
ax[1].set_title("(b) Qwen3-0.6B, N = 8 rank units, row slices, shared link 16.2 GB/s [sim]")
for a in ax: a.grid(axis="y", alpha=0.3)
fig.tight_layout(); fig.savefig(f"{HERE}/R42_3_outstanding_latency.png", dpi=160); print("ok")
