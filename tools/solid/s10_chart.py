"""S10 - estimated weight bytes per token and tok/s for Qwen3-0.6B on the A7-Lite (A3 §9). [est]: weight streaming only,
96.3 % of 1.6 GB/s (Run-3 DDR3 efficiency, simulated); attention/KV/VU time excluded."""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 12})
LIN, EMB, BW = 440.40192e6, 155.582464e6, 1.6e9 * 0.963
cfg = [("Dense INT4 layers\n+ INT4 LM head", 4, 4), ("Dense INT4 layers\n+ INT8 LM head", 4, 8), ("BitSieve B = 3\n+ INT8 LM head", 3, 8),
       ("BitSieve B = 2\n+ INT8 LM head", 2, 8), ("BitSieve B = 2\n+ 4-b-avg LM head", 2, 4)]
C_L, C_H, C_S = "#1b8db6", "#f2603d", "#a0526e"
fig, ax = plt.subplots(figsize=(11, 5.2), dpi=200)
for i, (lab, lb, hb) in enumerate(cfg):
    a, b, c = LIN * lb / 8 / 1e6, EMB * hb / 8 / 1e6, (LIN + EMB) / 128 / 1e6
    y = len(cfg) - 1 - i
    ax.barh(y, a, color=C_L, height=0.6, edgecolor="white", linewidth=2, label="transformer layers" if i == 0 else None)
    ax.barh(y, b, left=a, color=C_H, height=0.6, hatch="//", edgecolor="white", linewidth=2, label="tied LM head" if i == 0 else None)
    ax.barh(y, c, left=a + b, color=C_S, height=0.6, edgecolor="white", linewidth=2, label="scales" if i == 0 else None)
    tot = a + b + c
    ax.text(tot + 6, y, f"{tot:.0f} MB  →  {BW / (tot * 1e6):.1f} tok/s", va="center", fontsize=12)
    ax.text(a / 2, y, f"{a:.0f}", va="center", ha="center", color="white", fontsize=11)
    ax.text(a + b / 2, y, f"{b:.0f}", va="center", ha="center", color="white", fontsize=11, fontweight="bold", bbox=dict(boxstyle="round,pad=0.2", fc="#c94a2c", ec="none"))
ax.set_yticks(range(len(cfg))); ax.set_yticklabels([c[0] for c in cfg][::-1])
ax.set_xlabel("weight bytes read per decoded token (MB)"); ax.set_xlim(0, 480)
for s in ("top", "right"): ax.spines[s].set_visible(False)
ax.grid(axis="x", color="#e5e5e5", linewidth=0.8); ax.set_axisbelow(True)
ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), frameon=False, ncol=3)
ax.set_title("Qwen3-0.6B decode on the A7-Lite: weight bytes per token and the tok/s they allow  [est]", fontsize=13, pad=30)
fig.text(0.01, 0.01, "Estimate: 440.4 M layer weights + 155.6 M tied LM head (Qwen3-0.6B shapes); 1 B scale per 128 weights; 1.6 GB/s × 96.3 % "
         "(Ramulator 2.1, Run 3). Excludes attention, KV cache and VU time.", fontsize=9, color="#555555")
plt.tight_layout(rect=(0, 0.04, 1, 1))
plt.savefig("/home/claude/solid/png/S10_Bytes_per_Token_Estimate.png"); print("ok")
