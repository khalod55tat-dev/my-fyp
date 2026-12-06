"""R7.1 (format F3, layer stack + plot): Qwen3-0.6B layer stack with measured block sensitivity (heat map) and the
per-layer plan at 3.5 b/w with the low-bit floor (both real Run-7 results, embedded with image())."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "drawio"))
from zref import *
SIM = os.path.join(HERE, "..", "..", "sim", "2026-12-06_run7_qwen3_perlayer")
OUT = os.path.join(HERE, "..", "..", "diagrams", "daily")
d = ZR("R7_1_Qwen3_Layer_Plan_F3", 1240, 850)
d.zt(20, 10, "Where Qwen3-0.6B needs its bits: measured block sensitivity → per-layer nested plan (Run 7)", 19, w=1200, align="left", bold=True)
names = ["qkv 1024×4096", "o 2048×1024", "gate;up 1024×6144", "down 3072×1024"]
X = 90; y = 90
d.zt(X, 54, "token embedding", 13, w=170); d.zline((X + 85, 74), None, (X + 85, y), None, sw=3)
blocks = [("L0–3", RED_GRAD[0], "edge: most sensitive"), ("L4–23", RED_GRAD[2], "middle: N3.0 is enough"), ("L24–27", RED_GRAD[1], "last: gate;up sensitive")]
for k, (lab, shade, note) in enumerate(blocks):
    top = y
    if k == 1:
        d.stack3d(X, y + 8, 170, 26, n=3, dx=6, dy=-6, fill=shade, label="… 20 layers …", size=11, back_dashed=True); y += 44
    for n in names:
        d.ob(X, y, 170, 26, n, fill=shade, size=11); y += 30
    d.arc((X, y - 4), (X, top + 4), (X - 60, (top + y) / 2))
    d.zt(X - 80, (top + y) / 2 - 10, lab, 12, w=50)
    d.zt(X + 190, top - 18, note, 11, w=150, italic=True, color=GREY, align="left")
    y += 26
d.zline((X + 85, y - 26), None, (X + 85, y), None, sw=3); d.zt(X, y + 2, "LM head (FP here; next study)", 12, w=200)
d.tri((X + 172, 160), (X + 360, 160), "Measure", size=13)
d.image(X + 365, 70, 330, 309, os.path.join(SIM, "R7_emb_probe_heat.png"))
d.zt(X + 365, 380, "28 probes, 4-layer block × group at {4,skip} 2 b, KL on WikiText-2 H0 (measured)", 11, w=330, h=30)
d.tri((X + 172, 520), (X + 360, 520), "Allocate", size=13)
d.zt(X + 190, 545, "2-D knapsack\n+ low-bit floor", 11, w=150, h=30)
d.image(X + 365, 420, 330, 371, os.path.join(SIM, "R7_emb_plan35.png"))
# results box
d.ob(800, 90, 420, 300, "", fill="#ffffff", stroke="#000000")
d.zt(812, 98, "Measured (real weights, KL to FP, held-out H1 / code)", 13, w=400, align="left", bold=True)
rows = [("3.5 b/w", "uniform N3.5", "0.180 / 0.134"), ("", "per-layer + floor", "0.168 / 0.126  (−6 % / −6 %)"),
        ("", "per-layer, no floor", "0.201 / 0.160  (+12 %)"), ("3.0 b/w", "uniform N3.0", "0.255 / 0.239"),
        ("", "per-layer + floor", "= uniform N3.0 (chosen)"), ("", "per-layer, no floor", "0.332 / 0.215  (+30 % H1)"),
        ("2.5 b/w", "uniform {4,skip}", "0.682 / 0.585"), ("", "per-layer", "0.544 / 0.410  (−20 % / −30 %)")]
for k, (b, a, v) in enumerate(rows):
    yy = 130 + k * 30
    d.zt(812, yy, b, 12, w=60, align="left", bold=True); d.zt(872, yy, a, 12, w=140, align="left"); d.zt(1015, yy, v, 12, w=200, align="left")
d.ob(800, 410, 420, 150, "Lessons\n• the local output-error proxy is almost flat over layers;\n   position (first / last block) and role (gate;up) dominate\n"
     "• skipping 50 % of any matrix at B ≥ 3 is a cliff the\n   additive model under-predicts (1.12–1.22×) → floor\n• GPTQ-rounded t breaks the residual nibble (r clips 22–31 %)",
     fill="#fff7e6", stroke=ORANGE, size=12, align="left", extra="spacingLeft=10;")
d.zt(20, 805, "Figure R7.1 (format F3). Layer stack of Qwen3-0.6B with measured block sensitivity (upper plot) and the per-layer plan at 3.5 b/w "
     "chosen with the low-bit floor (lower plot). Edge blocks receive N4.0–N5.0; the middle stays at N3.0.", 12, w=1200, align="left", h=34)
d.save(os.path.join(OUT, "R7_1_Qwen3_Layer_Plan_F3.drawio")); print("ok")
