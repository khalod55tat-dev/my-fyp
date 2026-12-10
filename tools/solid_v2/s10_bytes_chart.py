"""S10 v2 (Run 15): bytes and time per decoded token for Qwen3-0.6B on the KV260 (replaces the A7-Lite estimate of S1-S10).
Left: weight + KV bytes per token (layers, tied LM head, KV cache at context 512) [est from the Qwen3 shapes and the A3 formats].
Right: time per token split into engine layers, LM head, attention, VU element ops, firmware [sim: Run-11 full-token model,
sim/2026-12-08_run11_vu_token/results.json E1 'fixed' = A3 after Run 11, context 512], with tok/s.
Format: chart (house palette, hatched bars, Liberation Serif). usage: python3 tools/solid_v2/s10_bytes_chart.py"""
import os, json, matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
plt.rcParams.update({"font.family": "Liberation Serif", "font.size": 12})
R = json.load(open(os.path.join(ROOT, "sim", "2026-12-08_run11_vu_token", "results.json")))["E1"]
TEAL, ORANGE, MAROON, GREY, LT = "#1b8db6", "#f2603d", "#a0526e", "#8a8a8a", "#cfe6f0"
LIN, EMB = 440.40192e6, 155.582464e6                   # Qwen3-0.6B layer weights, tied head (A3 §5)
KV = 28 * 2 * 8 * 512 * 130                            # INT8 K and V + FP16 scale per (pos, kv head), ctx 512
cfg = [("D4+INT8", "Dense INT4 + INT8 head", 4.0, 8 + 0.06), ("D4+INT4", "Dense INT4 + INT4 head", 4.0, 4.06),
       ("N3.0+INT8", "N3.0 + INT8 head", 3.0, 8.06), ("N3.0+2P", "N3.0 + two-pass head\n(thesis point)", 3.0, None),
       ("S2.5+2P", "S2.5 + two-pass head", 2.5, None)]
def head_bytes(k, hb):
    if hb is not None: return EMB * hb / 8
    return EMB * 3.0 / 8 + 128 * 1034                    # N3.0 screen + K = 128 rows of the row-major copy
fig, (a1, a2) = plt.subplots(1, 2, figsize=(14, 5.6), dpi=200, gridspec_kw=dict(width_ratios=[1, 1.15]))
for i, (k, lab, lb, hb) in enumerate(cfg):
    y = len(cfg) - 1 - i
    L = LIN * (lb + 1 / 16) / 8 / 1e6; Hh = head_bytes(k, hb) / 1e6; Kv = KV / 1e6
    a1.barh(y, L, color=TEAL, height=.6, edgecolor="white", lw=2, label="layers (+ scales)" if i == 0 else None)
    a1.barh(y, Hh, left=L, color=ORANGE, height=.6, hatch="//", edgecolor="white", lw=2, label="tied LM head" if i == 0 else None)
    a1.barh(y, Kv, left=L + Hh, color=MAROON, height=.6, hatch="..", edgecolor="white", lw=2, label="KV cache (ctx 512)" if i == 0 else None)
    a1.text(L + Hh + Kv + 4, y, f"{L + Hh + Kv:.0f} MB", va="center", fontsize=11)
    b = R[k]["fixed"]["br_ms"]; parts = [("engine", "engine layers", TEAL, ""), ("head", "LM head", ORANGE, "//"),
                                         ("attention", "attention (KV stream)", MAROON, ".."), ("vu_elem", "VU element ops", GREY, "")]
    x0 = 0
    for key, nm, c, h in parts:
        a2.barh(y, b[key], left=x0, color=c, height=.6, hatch=h, edgecolor="white", lw=2, label=nm if i == 0 else None); x0 += b[key]
    a2.text(x0 + .4, y, f"{R[k]['fixed']['ms']:.1f} ms → {R[k]['fixed']['tok_s']:.1f} tok/s", va="center", fontsize=11,
            fontweight="bold" if k == "N3.0+2P" else None)
for a in (a1, a2):
    a.set_yticks(range(len(cfg))); a.set_yticklabels([c[1] for c in cfg][::-1])
    for s in ("top", "right"): a.spines[s].set_visible(False)
    a.grid(axis="x", color="#e5e5e5", lw=.8); a.set_axisbelow(True)
a2.set_yticklabels([])
a1.set_xlabel("bytes read per decoded token (MB) [est]"); a1.set_xlim(0, 480)
a2.set_xlabel("time per decoded token (ms) [sim, Run-11 model, ctx 512]"); a2.set_xlim(0, 36)
a1.legend(loc="lower center", bbox_to_anchor=(.5, 1.0), frameon=False, ncol=3, fontsize=10.5)
a2.legend(loc="lower center", bbox_to_anchor=(.5, 1.0), frameon=False, ncol=4, fontsize=10.5)
fig.suptitle("Figure S10 v2 (chart). Qwen3-0.6B decode on the KV260: bytes and time per token (A3 after Run 11)", fontsize=13, y=.99)
fig.text(.01, .01, "Bytes [est]: 440.4 M layer weights at the mode's b/w + 1/16 b/w scales; 155.6 M tied head; two-pass head = N3.0 screen + 128 rows × 1 034 B; "
         "KV = 28 layers × 2 × 8 heads × 512 pos × 130 B. Time [sim]: cycle-level engine on real plans + op-level VU, nominal DRAM.", fontsize=8.5, color="#555555")
plt.tight_layout(rect=(0, .04, 1, .95))
out = os.path.join(ROOT, "diagrams", "solid_v2", "S10v2_Bytes_Time_KV260_chart.png"); plt.savefig(out); print(out)
