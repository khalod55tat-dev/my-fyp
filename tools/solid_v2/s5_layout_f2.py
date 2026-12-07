"""S5 v2 (Run 9): BitSieve DRAM layout (A3.1 §5) redrawn in reference format F2 (hierarchy zoom, Zafri Fig 2.9), KV260
version: PS DDR controller -> DDR4 x64 (4 x16 chips, stacked bank groups) -> BitSieve region (N0 / N1 / SC, 4 KB aligned)
-> one row tile tau of a stacked matrix -> one column j (P0 + P1 chunks) -> one chunk (16 beats) -> one beat (64 lanes x 2 b).
White boxes with thin outlines, stacked copies for depth, big curved navy zoom arrows, one highlighted element per level.
Addresses of the worked example come from the golden model's packer (model/golden/bitsieve_a3.pack_image layout rule)."""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); sys.path.insert(0, os.path.join(ROOT, "model", "golden"))
from zref import *
import bitsieve_a3 as A
# worked example: layer-0 q;k;v (d_in 1024, d_out 4096 -> 4 tiles), M1 image; column j = 300, tile tau = 2, plane P1, beat 5
d_in, nt = 1024, 4
t = np.zeros((nt * 1024, d_in), np.int8); r = np.zeros_like(t); s8 = np.ones((nt * 1024, d_in // 128), np.uint8)
_, lay = A.pack_image(t, r, s8, A.M1)
j, tau, b = 300, 2, 5
a_n0 = lay["N0_base"] + tau * d_in * 512 + j * 512; a_p1 = a_n0 + 256; a_beat = a_p1 + 16 * b
a_n1 = lay["N1_base"] + tau * d_in * 512 + j * 512; a_sc = lay["SC_base"] + tau * (d_in // 128) * 1024 + (j // 128) * 1024
hx = lambda v: f"0x{v:06X}"
d = ZR("S5v2_DRAM_Layout_KV260_F2", 1640, 1000)
d.zt(20, 8, "BitSieve DRAM layout on the KV260 (A3.1 §5): from the DDR controller down to one lane's 2-bit code", 20, w=1400, align="left", bold=True)
# ---- level 0: PS DDR controller + 4 HP ports
MC = d.ob(30, 70, 150, 70, "PS DDR controller\n(DDRC, 6 ports)", size=13)
for k in range(4):
    d.ob(30 + k * 38, 170, 34, 46, f"HP{k}", size=11, fill=("#ffffff"))
d.zt(20, 220, "4 engine slices,\none HP port each (128 b)", 12, w=180)
d.tl(MC, "r", (230, 105), None, sw=3)
d.zt(180, 80, "×64", 11, w=50)
# ---- level 1: DDR4 x64 = 4 chips x16, bank groups stacked
d.ob(232, 60, 330, 190, "", fill="#f4f4f4", stroke="#666666")
d.zt(240, 64, "KV260 DDR4-2400 ×64, 4 GB (4 chips ×16)", 12, w=320, align="left")
for c in range(4):
    x0 = 246 + c * 78
    d.stack3d(x0, 120, 62, 100, n=4, dx=4, dy=-4, fill="#ffffff", stroke="#555555")
    for bg in range(4):
        hl = (c == 1 and bg == 2)
        d.ob(x0 + 4, 124 + bg * 23, 54, 20, f"BG{bg}", size=9, sw=(2.5 if hl else 1), stroke=(NAVY if hl else "#000000"))
    d.zt(x0, 222, f"chip {c}", 10, w=62)
d.zt(240, 236, "bank-group-interleaving address map (Run 3)", 10, w=320, italic=True, color=GREY)
# ---- level 2: BitSieve region map
d.curved((520, 58), (690, 62), (600, 44))
d.ob(640, 60, 330, 360, "", rounded=1, stroke=NAVY, sw=1.5)
d.zt(650, 66, "BitSieve region (PS-reserved, 40-b base CSR)", 12, w=310, align="left")
regs = [("descriptors + firmware window", "#ffffff", 30), ("N0 region  (P0, P1 planes, all modes)", ORANGE, 70),
        ("N1 region  (R0, R1 planes, M1 only)", "#ffffff", 70), ("SC region  (8-b scales, 1 KB / group / tile)", "#ffffff", 34),
        ("SS super-scales (FP16 / row)", "#ffffff", 24), ("KV cache (VU, via HPC0)", "#ffffff", 34)]
y = 96
for name, fill, h in regs:
    d.ob(660, y, 290, h, name, fill=fill, size=11, fc=("#ffffff" if fill == ORANGE else "#000000"), sw=(1.5 if fill == ORANGE else 1))
    y += h + 4
d.zt(660, y + 2, "each region 4 KB aligned; one stacked matrix per input group (q;k;v, gate;up)", 10, w=300, h=30, italic=True, color=GREY)
# ---- level 3: one tile tau of N0 (columns)
d.curved((960, 150), (1050, 110), (1010, 100))
d.ob(1040, 60, 580, 250, "", rounded=1, stroke=NAVY, sw=1.5)
d.zt(1050, 66, f"N0 of layer-0 q;k;v: tile τ = {tau} of {nt} (stride d_in·512 B = 512 KB)", 12, w=560, align="left")
d.stack3d(1060, 120, 540, 110, n=4, dx=-6, dy=-6, fill="#ffffff", stroke="#555555")
for k in range(24):
    hl = (k == 14)
    d.ob(1068 + k * 22, 128, 18, 94, "", fill=(ORANGE if hl else "#ffffff"), stroke=("#000000"))
d.zt(1060, 230, "columns j = 0 … 1023, 512 B each ([P0_j | P1_j]); a plan run = consecutive columns", 11, w=540, align="left")
d.zt(1060, 252, f"column j = {j}:  N0 addr = N0_base + τ·512 KB + j·512 = {hx(a_n0)}   (N1 twin at {hx(a_n1)}, scales at {hx(a_sc)})", 11, w=550, align="left", h=34)
# ---- level 4: one column = two chunks
d.curved((1600, 312), (1560, 388), (1620, 350))
d.ob(1150, 390, 470, 150, "", rounded=1, stroke=NAVY, sw=1.5)
d.zt(1160, 396, f"Column j = {j}: two 2-bit plane chunks, 256 B each (T = 1024 rows × 2 b)", 12, w=450, align="left")
d.ob(1170, 440, 200, 60, "P0_j = {sign, m2}\n256 B", size=12)
d.ob(1390, 440, 200, 60, "P1_j = {m1, m0}\n256 B", size=12, fill=ORANGE, fc="#ffffff", sw=1.5)
d.zt(1170, 506, "one chunk = one 16-beat HP read = 4 DDR4 BL8 bursts (64 B)", 11, w=420, align="left")
# ---- level 5: chunk = 16 beats
d.curved((1440, 540), (1180, 640), (1360, 650))
d.ob(700, 600, 470, 170, "", rounded=1, stroke=NAVY, sw=1.5)
d.zt(710, 606, f"Chunk P1_j: 16 beats × 128 b; beat b holds rows 64b … 64b+63 (example: beat {b} at {hx(a_beat)})", 12, w=450, align="left", h=32)
for k in range(16):
    hl = (k == b)
    d.ob(720 + k * 27, 660, 23, 64, f"{k}", size=10, fill=(ORANGE if hl else "#ffffff"), fc=("#ffffff" if hl else "#000000"))
d.zt(720, 730, "AGU streams the 16 beats in order; router tags {region, plane, col}", 11, w=430, align="left")
# ---- level 6: beat = 64 lanes x 2 b
d.curved((870, 770), (560, 840), (720, 860))
d.ob(60, 790, 560, 130, "", rounded=1, stroke=NAVY, sw=1.5)
d.zt(70, 796, f"Beat {b}: 64 lanes × 2-bit code; lane l uses bits [2l+1 : 2l] → row 64·{b} + l of the tile", 12, w=540, align="left")
d.grid(80, 830, 2, 32, cell=13, gap=3, color=lambda rr, cc: ORANGE if (rr, cc) == (0, 9) else "#ffffff", stroke="#777777")
d.zt(80, 868, f"lane 9 → row {64*b+9} of tile {tau} = output row {tau*1024 + 64*b + 9}; code → operand table (S7 v2)", 11, w=540, align="left")
# ---- notes
d.ob(40, 300, 560, 420, "", fill="none", dashed="2 3", sw=1)
d.zt(50, 306, "Layout rules (A3.1 §5, Runs 3 and 8)", 13, w=540, align="left", bold=True)
notes = ["N0 holds the INT4 sign-magnitude planes of every column; N1 (separate region, Run 3 'sep') the residual planes of nested (M1) matrices.",
         "Same plan for every tile: the tile stride is d_in·512 B, so one plan entry (start col, n cols) maps to one address range per tile.",
         "Runs never cross a 128-column scale group; the AGU splits at 4 KB = 8 columns of one region.",
         "Scale burst: 1 KB per (tile, group) = 1024 rows × s8, read first in each work unit.",
         f"Worked example: layer-0 q;k;v, column {j}, tile {tau}: N0 {hx(a_n0)}, P1 chunk {hx(a_p1)}, beat {b} {hx(a_beat)} (offsets in the region; golden-model packer).",
         "Run 9: on the KV260 the PS slices HP bursts longer than 16 beats, so the engine issues one 256-B read per chunk; at most 16 in flight per port."]
for k, s in enumerate(notes):
    d.zt(56, 336 + k * 62, "• " + s, 11.5, w=530, align="left", h=58)
d.zt(20, 950, "Figure S5 v2 (format F2, hierarchy zoom). The KV260 DRAM layout of one stacked BitSieve matrix, zooming from the PS DDR controller to "
     "one lane's 2-bit code; one element is highlighted at each level. Addresses are offsets in the BitSieve region from the golden-model packer.", 12, w=1580, align="left", h=40)
d.save(os.path.join(ROOT, "diagrams", "solid_v2", "S5v2_DRAM_Layout_KV260_F2.drawio")); print("ok", hx(a_n0), hx(a_p1), hx(a_beat), lay)
