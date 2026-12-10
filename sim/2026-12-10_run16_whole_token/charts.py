"""Run 16 charts (Liberation Serif; teal #1b8db6 / orange #f2603d / maroon #a0526e; hatched bars).
R16_2 generation (per-step KL + agreement), R16_3 early positions, R16_4 end-to-end head variants, R16_5 beats per layer.
usage: python3 sim/2026-12-10_run16_whole_token/charts.py"""
import os, json, numpy as np, matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
HERE = os.path.dirname(os.path.abspath(__file__))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 10, "axes.spines.top": False, "axes.spines.right": False})
TE, OR, MA, GR = "#1b8db6", "#f2603d", "#a0526e", "#777777"
W = json.load(open(f"{HERE}/whole_token.json"))

# R16_2 generation
f, ax = plt.subplots(1, 2, figsize=(10, 3.4), dpi=150)
for a, (k, p) in zip(ax, W["prompts"].items()):
    st = p["steps"]; x = np.arange(len(st)); kl = [s["kl_merged"] for s in st]
    a.bar(x, kl, color="white", edgecolor=TE, hatch="///", label="KL(FP ‖ hardware head), same prefix")
    bad = [i for i, s in enumerate(st) if not s["agree"]]
    a.scatter(bad, [kl[i] for i in bad], color=OR, marker="v", s=60, zorder=3, label="greedy token ≠ FP argmax")
    for i in bad: a.annotate(f"FP rank {st[i]['fp_rank_of_token'] + 1}\nhw logit gap {st[i]['z_top2_gap']:.2f}", (i, kl[i]), xytext=(i + 1.2, kl[i] * 0.8), fontsize=8, arrowprops=dict(arrowstyle="-", color=GR))
    a.set_title(f"prompt {k}: \"{p['text']}\"  ({sum(s['agree'] for s in st)}/{len(st)} agree)", fontsize=10)
    a.set_xlabel("decode step"); a.set_ylabel("KL [meas]"); a.set_xticks(x[::2])
ax[0].legend(fontsize=8, frameon=False)
plt.tight_layout(); plt.savefig(f"{HERE}/R16_2_generation.png"); plt.close()

# R16_5 beats per layer (prompt A step 0, golden beat-level replay)
B = W["engine_beat_replay_promptA_step0"]["per_matrix"]
f, a = plt.subplots(figsize=(10, 3.0), dpi=150); bot = np.zeros(28)
for m, c, h in (("qkv", TE, "///"), ("o", MA, "\\\\"), ("gu", OR, "xx"), ("down", GR, "..")):
    v = np.array([B[f"{l}.{m}"]["beats"] for l in range(28)]) / 1e3
    a.bar(range(28), v, bottom=bot, color="white", edgecolor=c, hatch=h, label={"gu": "gate;up"}.get(m, m)); bot += v
a.set_xlabel("layer"); a.set_ylabel("16-B beats (thousands)"); a.set_ylim(0, 470); a.legend(ncol=4, fontsize=8, frameon=False, loc="upper center")
a.set_title(f"Golden beat-level replay, prompt A step 0: {W['engine_beat_replay_promptA_step0']['beats'] / 1e6:.2f} M beats "
            f"({W['engine_beat_replay_promptA_step0']['beats'] * 16 / 1e6:.0f} MB of planes) = int64 GEMV in 112/112 matrices [meas]", fontsize=9)
plt.tight_layout(); plt.savefig(f"{HERE}/R16_5_beats.png"); plt.close()

# R16_3 early positions
if os.path.exists(f"{HERE}/early_pos.json"):
    E = json.load(open(f"{HERE}/early_pos.json")); win = [k for k in E if k.startswith(("wiki", "code"))]
    VS = [("D4", "dense INT4 + ideal VU", GR, "--"), ("A_ideal", "N3.0 + ideal VU", TE, "-"), ("B3_spec_ksm10", "N3.0 + §7.5 VU + K smoothing", OR, "-"),
          ("C4_fpw_ksm10", "FP weights + §7.5 VU + K smoothing", MA, ":"), ("N4", "N4.0 + ideal VU", "#1d8c2a", "-.")]
    f, ax = plt.subplots(1, 2, figsize=(10, 3.4), dpi=150)
    for v, lab, c, ls in VS:
        if v not in E[win[0]]: continue
        kl = np.array([E[w][v]["kl"][:63] for w in win]); m = kl.mean(0)
        ax[0].plot(np.arange(len(m)), m, ls, color=c, label=lab, lw=1.4)
        bins = [(0, 4), (4, 8), (8, 16), (16, 32), (32, 63)]
        ax[1].plot(range(len(bins)), [kl[:, a:b].mean() for a, b in bins], ls, marker="o", color=c, lw=1.4)
    ax[0].set_yscale("log"); ax[0].set_xlabel("position in the window"); ax[0].set_ylabel("KL to FP (mean of 4 windows) [meas]")
    ax[1].set_xticks(range(5)); ax[1].set_xticklabels(["0–3", "4–7", "8–15", "16–31", "32–62"]); ax[1].set_yscale("log")
    ax[1].set_xlabel("position bucket"); ax[0].legend(fontsize=7.5, frameon=False)
    ax[1].set_title("Runs 6–15 scored positions ≥ 16 only", fontsize=9)
    plt.tight_layout(); plt.savefig(f"{HERE}/R16_3_early_positions.png"); plt.close()

# R16_4 end-to-end head variants
if os.path.exists(f"{HERE}/e2e_results.json"):
    R = json.load(open(f"{HERE}/e2e_results.json")); wins = [w for w in R]
    VAR = [("FPhead", "FP head"), ("I8full", "full INT8 head"), ("2P128", "two-pass K=128"), ("2P32", "two-pass K=32"), ("screen", "N3.0 screen only")]
    f, ax = plt.subplots(1, 2, figsize=(10, 3.4), dpi=150); x = np.arange(len(wins)); w = 0.16
    for i, ((v, lab), c, h) in enumerate(zip(VAR, [GR, TE, OR, MA, "#1d8c2a"], ["..", "///", "xx", "\\\\", "--"])):
        ax[0].bar(x + (i - 2) * w, [R[k][v]["kl"] for k in wins], w, color="white", edgecolor=c, hatch=h, label=lab)
        ax[1].bar(x + (i - 2) * w, [100 * R[k][v]["top1"] for k in wins], w, color="white", edgecolor=c, hatch=h)
    for a in ax: a.set_xticks(x); a.set_xticklabels(wins)
    ax[0].set_ylabel("KL to FP model [meas]"); ax[1].set_ylabel("greedy token = FP argmax (%) [meas]"); ax[1].set_ylim(60, 90)
    f.legend(*ax[0].get_legend_handles_labels(), fontsize=8, frameon=False, ncol=5, loc="upper center")
    plt.tight_layout(rect=(0, 0, 1, 0.92)); plt.savefig(f"{HERE}/R16_4_e2e_head.png"); plt.close()
print("charts done")
