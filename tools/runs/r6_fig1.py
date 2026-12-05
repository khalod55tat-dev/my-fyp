"""Run 6 Figure R6.1 (format F3, layer stack + plot): the Qwen3-0.6B decoder stack as BitSieve sees it
(4 input groups per layer, 28 layers) with 'Measure' lines into the real measured plots of Run 6.
usage (repo root): python3 tools/runs/r6_fig1.py  -> diagrams/daily/R6_1_Qwen3_Layer_Stack_F3.drawio"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-05_run6_qwen3_validation")
d = ZR("R6_1_Qwen3_Layer_Stack_F3", 1500, 900)
d.zt(20, 14, "Qwen3-0.6B through BitSieve: which input group is sensitive, and what each format costs", 18, w=1100, align="left", bold=True)
X = 120
d.zt(X - 10, 52, "Embedding (tied, 151 936 × 1024)", 13, w=260)
d.zline((X + 120, 74), None, (X + 120, 96), None, sw=3)
rows = [("RMSNorm", None), ("qkv  1024 → 4096\n(q 2048 · k 1024 · v 1024)", "qkv"), ("RoPE · q/k-norm · GQA attention", None),
        ("o  2048 → 1024", "o"), ("RMSNorm", None), ("gate;up  1024 → 6144", "gu"), ("SiLU(gate) · up", None), ("down  3072 → 1024", "down")]
y = 100; ys = {}
for L, shade in ((0, RED_GRAD[0]), (27, RED_GRAD[2])):
    top = y
    for t, key in rows:
        h = 44 if key else 26
        d.ob(X, y, 240, h, t, fill=(shade if key else "#ffffff"), size=12 if key else 11, dashed=(not key))
        if key and L == 0: ys[key] = y + h / 2
        y += h + 6
    d.arc((X, top + 150), (X, top + 4), (X - 60, top + 70)); d.arc((X, y - 10), (X, top + 160), (X - 60, top + 250))
    d.zt(X - 105, top + 140, f"Layer {L}", 13, w=60, bold=True)
    if L == 0:
        d.zt(X, y + 2, "⋮   layers 1 – 26 (same four groups)", 13, w=240); y += 34
d.zline((X + 120, y), None, (X + 120, y + 22), None, sw=3); d.zt(X - 20, y + 24, "final RMSNorm → LM head (kept FP in Run 6)", 12, w=280)
# measure lines from the layer-0 groups to the heat map
for key in ("qkv", "o", "gu", "down"):
    d.tri((X + 242, ys[key]), (X + 380, ys[key]), "Measure" if key == "qkv" else "", size=12)
d.image(X + 385, 70, 520, 340, os.path.join(SIM, "R6_3_isolated_heatmap.png"))
d.zt(X + 385, 412, "(a) measured: one group type quantised at a time (all 28 layers), KL on WikiText-2 windows", 12, w=520, italic=True)
d.tri((X + 650, 440), (X + 650, 480), "Correlate", size=12)
d.image(X + 300, 490, 700, 280, os.path.join(SIM, "R6_2_uniform_formats.png"))
d.zt(X + 300, 772, "(b) measured: every group at one format; faded = GPT-2 (Day 2) at the same bits", 12, w=700, italic=True)
d.box(1040, 80, 420, 215, "Reading the figure\n\n• Each layer has four BitSieve input groups (A3 §5):\n   qkv, o, gate;up, down — one budget and one plan each.\n"
      "• Plot (a): which group hurts most when its bytes are cut.\n• Plot (b): the nested {8,4,skip} mode at 3 b/w vs dense INT4 at 4 b/w.\n"
      "• All numbers: real Qwen3-0.6B weights, INT8 per-token activations,\n   hardware log-bin scan, simulated datapath [meas].",
      "text;html=1;whiteSpace=wrap;align=left;verticalAlign=top;strokeColor=#000000;fillColor=#ffffff;fontFamily=Times New Roman;fontSize=14;spacing=10;")
d.zt(20, 840, "Figure R6.1 (format F3, layer stack + plot). Qwen3-0.6B decoder stack with BitSieve's four input groups per layer; "
     "'Measure' lines lead to the measured sensitivity heat map (a) and the format curves (b).", 15, w=1460, align="left", h=44)
d.save(os.path.join(ROOT, "diagrams", "daily", "R6_1_Qwen3_Layer_Stack_F3.drawio")); print("ok")
