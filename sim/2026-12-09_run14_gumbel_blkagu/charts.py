"""Run 14 charts: R14_3 exact TV per noise-ROM design, R14_4 TV vs entropy per position, R14_5 coupling mismatch vs ROM width.
Inputs: tv_full_T1.0.json, tv_full_T0.7.json, gnu_quality.json (all [meas], real Qwen3-0.6B logits).
usage (repo root): python3 sim/2026-12-09_run14_gumbel_blkagu/charts.py"""
import os, json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 10})
TEAL, ORANGE, MAROON = "#1b8db6", "#f2603d", "#a0526e"
T1 = json.load(open(f"{HERE}/tv_full_T1.0.json")); T7 = json.load(open(f"{HERE}/tv_full_T0.7.json"))
DES = [("u12", "flat u12\n4 096 entries"), ("u16", "flat u16 (Run 13)\n65 536 entries"), ("seg6", "segmented b=6\n2 048 entries"),
       ("seg8", "segmented b=8\n8 192 entries"), ("seg10", "segmented b=10\n32 768 entries")]
DES = [(k, l) for k, l in DES if f"{k} T1.0" in T1 and f"{k} T0.7" in T7]
fig, ax = plt.subplots(figsize=(8.2, 3.8), dpi=200); x = np.arange(len(DES)); w = 0.36
for j, (src, T, c, h) in enumerate(((T1, "1.0", TEAL, "//"), (T7, "0.7", ORANGE, "\\\\"))):
    m = [src[f"{k} T{T}"]["tv_mean"] for k, _ in DES]; mx = [src[f"{k} T{T}"]["tv_max"] for k, _ in DES]
    b = ax.bar(x + (j - 0.5) * w, m, w, color="white", edgecolor=c, hatch=h, lw=1.2, label=f"T = {T}: mean of 16 positions")
    ax.errorbar(x + (j - 0.5) * w, m, yerr=[np.zeros(len(m)), np.array(mx) - np.array(m)], fmt="none", ecolor=c, capsize=3, lw=1)
ax.axhline(0.028, color=MAROON, ls="--", lw=1); ax.text(len(DES) - 0.5, 0.032, "INT8 head vs FP head, T1 full (Run 13) 0.028", ha="right", fontsize=8, color=MAROON)
ax.set_yscale("log"); ax.set_ylim(1e-6, 2); ax.set_xticks(x); ax.set_xticklabels([l for _, l in DES], fontsize=8.5)
ax.set_ylabel("exact TV to softmax(z/T)\n(full 151 936-row vocabulary)"); ax.legend(fontsize=8, loc="upper right", frameon=False, bbox_to_anchor=(1, 0.93))
ax.set_title("Gumbel noise ROM: exact sampler error on real Qwen3-0.6B logits [meas]; whisker = worst position", fontsize=10)
plt.tight_layout(); plt.savefig(f"{HERE}/R14_3_tv_designs.png"); plt.close()
fig, ax = plt.subplots(figsize=(5.2, 3.6), dpi=200)
for k, c, mk in (("u12", MAROON, "s"), ("u16", ORANGE, "^"), ("seg6", TEAL, "o")):
    if f"{k} T1.0" in T1: ax.scatter(T1[f"{k} T1.0"]["entropy"], T1[f"{k} T1.0"]["tv"], c=c, marker=mk, s=22, label=k)
ax.set_yscale("log"); ax.set_xlabel("entropy of softmax(z) at T = 1 (nats)"); ax.set_ylabel("exact TV (full vocabulary)")
ax.set_title("Flat ROMs fail where many tokens compete [meas]", fontsize=10); ax.legend(fontsize=8, frameon=False); ax.grid(alpha=.3)
plt.tight_layout(); plt.savefig(f"{HERE}/R14_4_tv_vs_entropy.png"); plt.close()
if os.path.exists(f"{HERE}/gnu_quality.json"):
    Q = json.load(open(f"{HERE}/gnu_quality.json"))["results"]
    fig, ax = plt.subplots(figsize=(5.2, 3.6), dpi=200)
    for T, c, h in (("1.0", TEAL, "o-"), ("0.7", ORANGE, "s-")):
        ub = [8, 10, 12, 14, 16, 20]; ax.plot(ub, [Q[f"T{T}|LUT u{u} F11"]["mismatch"] for u in ub], h, color=c, label=f"flat ROM, T = {T}")
        for b in (6, 8):
            k = f"T{T}|LUT seg{b}"
            if k in Q: ax.scatter([22 + (b - 6)], [max(Q[k]["mismatch"], 1e-5)], color=c, marker="*", s=90)
    ax.set_xticks([8, 10, 12, 14, 16, 20, 22, 24]); ax.set_xticklabels(["8", "10", "12", "14", "16", "20", "seg6", "seg8"])
    ax.axvline(21, color="#999999", lw=0.8, ls=":")
    ax.set_yscale("log"); ax.set_xlabel("flat ROM index bits  |  segmented ROM (stars)"); ax.set_ylabel("P(token ≠ exact Gumbel sample)\n(coupling, upper bound on TV)")
    ax.set_title("Coupled Monte-Carlo, 6 144 draws per T [meas]", fontsize=10); ax.legend(fontsize=8, frameon=False); ax.grid(alpha=.3)
    plt.tight_layout(); plt.savefig(f"{HERE}/R14_5_coupling.png"); plt.close()
print("ok")
