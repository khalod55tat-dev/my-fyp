"""Figure D2.2 - decision + system composite: per-column tier decision for {8-b, 4-b, skip} with nested nibbles,
the DRAM plane layout it implies inside the chassis, and the lane datapath (side panel)."""
import sys; sys.path.insert(0, "/home/claude/day1/tools")
from zstyle import *
d = Z("D2_2_Nested_Tier_Decision", 1500, 860)
# ---------- left: decision cascade ----------
d.zpanel(20, 50, 470, 740, "(a) Per-column tier decision (each token)", dash="2 3", tsize=15)
S = d.pill(155, 80, 200, 44, "column j, |x_j|")
D1 = d.diamond(130, 160, 250, 110, "bin_j above the\nN8 boundary?", size=13)
D2 = d.diamond(130, 330, 250, 110, "bin_j above the\nN48 boundary?", size=13)
d.zline(S, "b", D1, "t", sw=2.5)
d.zline(D1, "b", D2, "t", sw=2.5, label="no")
F8 = d.zb(300, 560, 170, 60, "8-b tier\nfetch N0 + N1", fill=CRIMSON, size=14)
F4 = d.zb(160, 560, 120, 60, "4-b tier\nfetch N0", fill=ORANGE, size=14)
SK = d.zb(40, 560, 100, 60, "skip\nno fetch", fill="#9a9a9a", size=14)
d.zline(D1, "r", F8, "t", sw=2.5, label="yes", pts=[(420, 215)])
d.zline(D2, "b", F4, "t", sw=2.5, label="yes")
d.zline(D2, "l", SK, "t", sw=2.5, label="no", pts=[(90, 385)])
d.zt(40, 640, "Boundaries come from the same 15-bin histogram\nscan (Ckt-1), run twice: N8 then N48 = N8 + N4.\nBudget: 8·N8 + 4·N4 = B·d bits, exact every token.", 13, w=430, align="left", h=60)
d.zb(40, 712, 430, 60, "Example (simulated, real GPT-2 weights): B = 4.0 b/col,\n20 % 8-b · 60 % 4-b · 20 % skip → KL 0.046 (INT4: 0.115)", fill="#fbe3dc", fc="#000000", size=13)
# ---------- middle: chassis + DRAM layout ----------
d.zpanel(520, 50, 470, 740, "(b) Where the nibbles live", dash="2 3", tsize=15)
c = d.chassis(560, 90, 380, 380, cpu="PicoRV32 (control)", mem="DDR3 ×16", storage="SD / flash", bus="AXI", cache="L1 / BRAM",
              engine_cells=8, engine_label="BitSieve")
d.zt(540, 500, "Plane regions per row tile (one matrix):", 13, w=420, align="left", bold=True)
for k, (nm, fill, note) in enumerate([("N0 plane-pair (q4)", ORANGE, "read for 8-b and 4-b columns"),
                                       ("N1 plane-pair (residual r)", CRIMSON, "read only for 8-b columns")]):
    y = 535 + k * 80
    d.grid(545, y, 2, 16, cell=14, gap=3, color=lambda r, cc, f=fill: f)
    d.zt(820, y - 2, nm, 13, w=160, align="left", bold=True)
    d.zt(820, y + 16, note, 12, w=160, align="left")
d.zb(545, 700, 425, 70, "Footprint: 8 b stored per weight (2× INT4).\nQwen3-0.6B ≈ 640 MB does NOT fit 512 MB on A7-Lite;\nSmolLM2-360M fits; KV260 (4 GB) fits.", fill="#fbe3dc", fc=CRIMSON, size=12, stroke=CRIMSON)
# ---------- right: lane datapath ----------
d.zpanel(1020, 50, 460, 740, "(c) Lane datapath (one row)", dash="2 3", tsize=15)
d.zb(1045, 90, 410, 34, "Control Unit (tier map, beat counter)", fill=BLACK, size=13)
OT = d.zb(1045, 150, 180, 120, "Operand table\n±{0, x, 2x, 3x}\n+ {−x, −2x} for\nr's signed plane", fill=PURPLE, size=13)
BE = d.zb(1265, 150, 190, 120, "Plane beats\nN0: 2 beats\nN1: 2 beats (8-b only)", fill=TEAL, size=13)
M = d.circ(1175, 330, 56, "⊗", fill=GREEN, size=20)
d.zt(1300, 385, "4:1 select\n(no multiplier)", 12, w=120, align="left", h=40)
d.zline(OT, "b", M, "l", sw=2, pts=[(1135, 358)])
d.zline(BE, "b", M, "r", sw=2, pts=[(1360, 358)])
A1 = d.circ(1110, 450, 50, "⊕", fill=ORANGE, size=20); A2 = d.circ(1260, 450, 50, "⊕", fill=ORANGE, size=20)
d.zline(M, "b", A1, "t", sw=2, label="N0 terms"); d.zline(M, "b", A2, "t", sw=2, label="N1 terms")
SH = d.zb(1235, 535, 100, 40, "≫ 4", fill=PURPLE, size=15)
d.zline(A2, "b", SH, "t", sw=2)
A3 = d.circ(1180, 615, 56, "⊕", fill=ORANGE, size=20)
d.zline(A1, "b", A3, "l", sw=2, pts=[(1135, 643)]); d.zline(SH, "b", A3, "r", sw=2, pts=[(1285, 643)])
d.zb(1100, 705, 220, 50, "acc (16 rows / lane) → scale", fill=TEAL_D, size=13)
d.barrow((1208, 672), (1208, 703), width=10)
d.zt(1045, 760, "Two accumulators (N0, N1) avoid losing r's 4 fraction bits.", 12, w=420, align="left")
d.save("/home/claude/day1/drawio/D2_2_Nested_Tier_Decision.drawio"); print("saved")
