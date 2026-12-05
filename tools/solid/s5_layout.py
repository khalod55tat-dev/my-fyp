"""S5 - weight formats and DRAM layout as a hierarchy zoom (A3 §4-5): DRAM map -> input group -> tile -> column -> chunk -> beat -> weight."""
from s_common import *
d = Z("S5_BitPlane_Layout_Zoom", 1700, 1020)
def zoom(a, b):           # a = (x, y0, y1) right edge of the highlighted part; b = (x, y0, y1) left edge of the next level
    d.line((a[0], a[1]), (b[0], b[1]), color=GREY, dash="4 3", sw=1.2); d.line((a[0], a[2]), (b[0], b[2]), color=GREY, dash="4 3", sw=1.2)
# L1 DRAM map
d.zt(20, 40, "(a) DDR3 512 MB", 15, w=170, bold=True)
segs = [("Descriptors", 16, "#4a0b22"), ("Layer 0: qkv · o\ngate;up · down", 50, MAROON), ("Layers 1 … 26", 95, "#8e2a4f"),
        ("Layer 27", 34, MAROON), ("Embedding /\nLM head (tied)\n≥ 8-bit · 156.8 MB", 100, "#7a3b55"), ("KV cache INT8\n58.7 MB @ 1 k ctx", 50, "#5b2a40"),
        ("FW data · free ≈ 95 MB", 36, "#3c1426")]
y = 75
for lab, hgt, f in segs:
    d.zb(30, y, 150, hgt - 3, lab, fill=f, size=11); y += hgt
d.zt(20, y + 4, "layers {4,skip}: 223.6 MB; total ≈ 439 MB [est]", 10, w=190, h=28)
d.box(28, 89, 154, 52, "", "rounded=0;html=1;fillColor=none;strokeColor=#000000;strokeWidth=2.5;")
zoom((182, 89, 141), (240, 75, 455))
# L2 input group
d.zpanel(240, 75, 290, 380, "", color=BLACK, dash="2 3")
d.zt(240, 40, "(b) Input group qkv (stacked)", 15, w=290, bold=True)
d.zt(250, 82, "q;k;v → 4096 rows × d_in = 1024", 12, w=270)
for t in range(4):
    d.zb(262, 108 + t * 52, 160, 46, f"tile τ = {t}\nrows {t*1024}…{t*1024+1023}", fill=(TEAL if t % 2 == 0 else TEAL_D), size=11)
d.zb(432, 108, 86, 98, "N0\nregion\n4 × 512 KB", fill=MAROON, size=11)
d.zb(432, 210, 86, 66, "N1 region\n(M1 only)", fill="#a0526e", size=11)
d.zb(432, 280, 86, 38, "SC 4 × 8 KB", fill="#c47f99", size=10)
d.zt(250, 330, "One descriptor, one plan,\none budget per input group.\nTiles share the plan.", 12, w=270, h=56)
d.zt(250, 395, "Groups: qkv (4 tiles) · o (1)\ngate;up (6) · down (1) · LM head (149)", 11, w=270, h=40)
d.box(430, 106, 90, 102, "", "rounded=0;html=1;fillColor=none;strokeColor=#000000;strokeWidth=2.5;")
zoom((520, 106, 208), (580, 75, 455))
# L3 one tile, N0 region
d.zpanel(580, 75, 400, 380, "", color=BLACK, dash="2 3")
d.zt(580, 40, "(c) Tile τ, N0 region (512 KB)", 15, w=400, bold=True)
d.zt(590, 82, "column j → 512 B = [ P0_j | P1_j ]", 12, w=380)
for j in range(8):
    yy = 112 + j * 34
    d.zt(588, yy + 4, f"j = {j}" if j < 7 else "…", 11, w=46, align="left")
    d.zb(640, yy, 150, 28, f"P0_{j}" if j < 7 else "", fill=MAROON, size=11)
    d.zb(794, yy, 150, 28, f"P1_{j}" if j < 7 else "", fill="#8e2a4f", size=11)
d.zt(590, 390, "offset = τ·(d_in·512) + j·512 + {0 | 256}\nN1 region identical with R0_j | R1_j", 12, w=380, h=40)
d.box(792, 144, 154, 32, "", "rounded=0;html=1;fillColor=none;strokeColor=#000000;strokeWidth=2.5;")
zoom((946, 144, 176), (1030, 75, 455))
# L4 one chunk = 16 beats
d.zpanel(1030, 75, 250, 380, "", color=BLACK, dash="2 3")
d.zt(1030, 40, "(d) Chunk P1_j = 256 B", 15, w=250, bold=True)
d.zt(1040, 82, "16 beats × 16 B (one burst of 16)", 12, w=230)
for bt in range(16):
    d.zb(1045, 108 + bt * 21, 220, 18, f"beat b = {bt}: rows {64*bt}…{64*bt+63}", fill=(MAROON if bt != 2 else ORANGE), size=10)
d.box(1043, 148, 224, 22, "", "rounded=0;html=1;fillColor=none;strokeColor=#000000;strokeWidth=2.5;")
zoom((1267, 148, 170), (1330, 75, 455))
# L5 one beat = 64 rows x 2-bit
d.zpanel(1330, 75, 350, 380, "", color=BLACK, dash="2 3")
d.zt(1330, 40, "(e) Beat b = 2 (128 b)", 15, w=350, bold=True)
d.zt(1340, 82, "64 two-bit codes, one per lane", 12, w=330)
d.grid(1352, 110, 8, 8, cell=30, gap=4, color=lambda r, c: (ORANGE if (r == 0 and c == 5) else MAROON))
for r in range(8):
    d.zt(1626, 113 + r * 34, f"l = {8*r}…{8*r+7}", 10, w=52, align="left")
d.zt(1340, 385, "row 64b + l → bits [2l+1 : 2l]\nlane l = 5 → row 133: P1 code = 10", 12, w=330, h=40)
# ---------------- bottom: (f) one weight, formats ----------------
d.zpanel(30, 520, 1000, 440, "(f) One weight, row 133 / column j (s = group scale): formats and planes", tsize=15)
d.zt(50, 560, "w / s = −5.6875", 16, w=200, bold=True, align="left")
d.zt(50, 600, "INT4 sign-magnitude:  t = round(w/s) = −6", 14, w=420, align="left")
d.bits(480, 598, list("1110"), cell=30, fills=[ORANGE, ORANGE, MAROON, MAROON], size=14)
d.zt(610, 600, "P0 = {sign, m2} = 11   ·   P1 = {m1, m0} = 10", 13, w=400, align="left")
d.zt(50, 650, "Nested residual (M1):  r = round(16·(w/s − t)) = +5", 14, w=420, align="left")
d.bits(480, 648, list("0101"), cell=30, fills=["#a0526e"] * 4, size=14)
d.zt(610, 650, "R0 = {r3, r2} = 01   ·   R1 = {r1, r0} = 01", 13, w=400, align="left")
rows = [("tier", "planes fetched", "value rebuilt", "error"), ("skip", "—", "0", "5.69"), ("lo (4-b)", "P0, P1", "t = −6", "0.31"),
        ("hi (8-b)", "P0, P1, R0, R1", "t + r/16 = −5.6875", "0"), ("2-b (M2, optional)", "P0 only", "sign · 5.5 = −5.5", "0.19")]
for i, r in enumerate(rows):
    for k, (c, wd) in enumerate(zip(r, (190, 220, 260, 120))):
        xx = 60 + sum((190, 220, 260, 120)[:k])
        d.zb(xx, 700 + i * 46, wd - 4, 42, c, fill=(BLACK if i == 0 else ([SKIPC, LOC, HIC, "#f7a48c"][i - 1] if k == 0 else "#f2f2f2")),
             fc=("#ffffff" if i == 0 or (k == 0 and i in (2, 3)) else "#000000"), size=13, bold=(i == 0))
d.zt(60, 935, "Zero stays zero in every tier (no midpoint bias, Day 1); the 4-bit tier is exactly INT4; 8-bit = INT4 + signed residual nibble (step s/16).", 12, w=960, align="left")
# ---------------- (g) addresses ----------------
d.zpanel(1070, 520, 610, 440, "(g) Address generation (replay AGU)", tsize=15)
txt = ("N0 : N0_base + τ·(d_in·512) + j·512 + {0: P0, 256: P1}\n"
       "N1 : N1_base + τ·(d_in·512) + j·512 + {0: R0, 256: R1}\n"
       "SC : SC_base + τ·(n_grp·1024) + g·1024 (+ row)\n"
       "SS : SS_base + 2·row_global   (FP16 super-scale)")
d.zb(1090, 560, 570, 150, txt, fill=BLACK, size=13, extra="align=left;spacingLeft=12;")
d.zt(1090, 725, "Why this layout", 14, w=560, bold=True, align="left")
pts = ["P0 then P1 of a column are adjacent: the lane latches the sign from P0 and uses it for P1.",
       "N1 in its own region (Run 3 'sep'): 2.45× fewer AXI transactions than interleaving [sim].",
       "A run of k needed columns is one contiguous k·512 B read; the AGU splits at 4 KB (8 columns).",
       "Stacking q;k;v (gate;up) makes one plan serve every tile of the group."]
for k, p in enumerate(pts):
    d.zt(1090, 755 + k * 48, "▪ " + p, 12, w=575, align="left", h=40)
d.save(OUT + "S5_BitPlane_Layout_Zoom.drawio"); print("ok")
