"""Figure R5.1 - data-movement storyboard (Zafri Fig 2.3 type): one decode token through
(a) GRINQH on a GPU (calibrated thresholds, variable bytes, b_max footprint) and
(b) BitSieve near memory (budget-exact scan, fixed bytes, per-matrix footprint),
with (c) a worked 8-column example for two tokens."""
import sys; sys.path.insert(0, "/home/claude/day1/tools")
from zstyle import *
d = Z("R5_1_Storyboard_GRINQH_vs_BitSieve", 1500, 1010)
W8C = ["#0d6f8c", "#1b8db6", "#5fb3d3", "#a9d6e8"]          # 4 x 2-bit planes, MSB first
def planes(x, y, cols, rows, keep, cell=11, gap=2, sep=6, names=None):
    """stack of 2-bit planes (rows of squares); keep[c] = number of planes fetched for column c"""
    for p in range(4):
        yy = y + p * (rows * (cell + gap) + sep)
        d.grid(x, yy, rows, cols, cell, gap, color=lambda r, c, p=p: (ORANGE if keep[c] > p else W8C[p]))
        if names: d.zt(x - 64, yy + (rows * (cell + gap)) / 2 - 9, names[p], 11, w=58, align="right")
    return y + 4 * (rows * (cell + gap) + sep)
# ---------------- (a) GRINQH on GPU ----------------
d.zpanel(20, 40, 700, 610, "(a) GRINQH on a GPU (Oberländer et al., 2026)", color=MAROON, tsize=16)
G = d.zb(60, 70, 620, 70, "GPU  (RTX 4090, Triton GEMV kernel in vLLM)\nSRAM / registers", fill=TEAL, size=14)
d.zb(60, 150, 300, 44, "per-layer thresholds τ (static, from\ncalibration percentiles, 128 × 2048 Pile)", fill=MAROON, size=11)
d.zb(380, 150, 300, 44, "|x_i| → bits ∈ {0, 2, 4, 6, 8}\n(skip capped at 30 %)", fill=MAROON, size=11)
d.zpanel(60, 225, 620, 300, "GDDR6X DRAM: every matrix stored at b_max = 8 b/w", color=TEAL, tpos="inside", tsize=12)
keepA = [3, 0, 4, 1, 0, 4, 1, 2, 3, 1, 0, 2, 4, 1, 2, 0, 3, 2, 1, 0, 4, 2, 1, 3, 0, 2, 1, 2, 3, 0, 1, 2]
planes(160, 262, 32, 3, keepA, names=["plane 1 (MSB)", "plane 2", "plane 3", "plane 4"])
d.zt(160, 445, "orange = fetched for this token (MSB-first prefix); blue = left in DRAM", 11, w=440, color="#333333")
d.zt(70, 470, "low tiers rebuilt as ŵ = s·(q·2^(8−b) + φ) + z  (midpoint φ, zero-point z)", 12, w=600, align="left", italic=True)
d.zt(70, 494, "bytes per token: varies with the activations (2.01–2.22 b measured for a 2 b target)", 12, w=600, align="left", color=CRIMSON)
d.barrow((370, 528), (370, 580), "", width=22)
d.zb(60, 585, 620, 50, "Measured (theirs): 1.28× decode vs 4-bit MARLIN at ≈ 2 b\n(byte ratio ≈ 2×; GPU kernel overheads absorb the rest)", fill="#e8e8e8", fc="#000000", size=13)
# ---------------- (b) BitSieve near memory ----------------
d.zpanel(770, 40, 710, 610, "(b) BitSieve near-memory engine (this work)", color=ORANGE, tsize=16)
d.zb(810, 70, 300, 70, "RISC-V SoC (PicoRV32)\nwrites per-matrix descriptors", fill=TEAL, size=13)
d.zb(1130, 70, 310, 70, "Ckt-1 budget scan: exactly N_any\ncolumns, N_hi of them at 8 b", fill=ORANGE, size=13)
d.zb(810, 150, 630, 44, "descriptor per input group: {tier-set mode, N_hi/d, N_any/d}  — written offline by the allocator (Run 4/5)", fill=MAROON, size=11)
d.zpanel(810, 225, 630, 300, "DDR3 ×16 (A7-Lite, 512 MB): N0 for all, N1 only for nested matrices", color=TEAL, tpos="inside", tsize=12)
keepB = [2, 0, 2, 1, 0, 2, 0, 1, 2, 0, 0, 1, 2, 1, 1, 0, 2, 1, 0, 0, 2, 1, 0, 2, 0, 1, 0, 1, 2, 0, 0, 1]
x0 = 910
for p, (nm, col) in enumerate([("N0: S0,S1 (4 b)", "#0d6f8c"), ("N1: residual (4 b)", "#5fb3d3")]):
    yy = 262 + p * 62
    d.grid(x0, yy, 3, 32, 11, 2, color=lambda r, c, p=p: (ORANGE if (keepB[c] >= 1 and p == 0) or (keepB[c] == 2 and p == 1) else col))
    d.zt(x0 - 100, yy + 10, nm, 11, w=96, align="right")
d.zt(x0, 366, "nested matrix (qkv, o, fc at 3 b): skip / 4 b / 8 b per column", 11, w=420, color="#333333")
d.grid(x0, 394, 3, 32, 11, 2, color=lambda r, c: (ORANGE if keepB[c] >= 1 else "#0d6f8c"))
d.zt(x0 - 100, 404, "N0 only", 11, w=96, align="right")
d.zt(x0, 436, "{4,skip} matrix (down at 3 b): no N1 stored", 11, w=420, color="#333333")
d.zt(820, 470, "residual nesting: W8 = W4 + (s/16)·r  (no midpoint bias, Day 1/2)", 12, w=610, align="left", italic=True)
d.zt(820, 494, "bytes per token: fixed by the descriptor (B × d / 8 per row, every token)", 12, w=610, align="left", color=CRIMSON)
d.barrow((1125, 528), (1125, 580), "", width=22)
d.zb(810, 585, 630, 50, "Simulated (ours, Run 3, Ramulator 2.1 DDR3-1600 ×16): 2.00× vs dense INT4\nat B = 2 b; time = bytes to 3 decimals on a ×16 bus", fill="#ffe1d8", fc="#000000", size=13)
# ---------------- (c) worked example ----------------
d.zpanel(20, 700, 1460, 290, "(c) Worked example: one row, d = 8 input columns, two consecutive tokens", color=BLACK, tsize=16)
xs1 = [9, 1, 40, 3, 0, 17, 2, 5]; xs2 = [1, 0, 3, 2, 0, 1, 1, 2]
def grq(v): return 0 if v < 2 else 2 if v < 4 else 4 if v < 8 else 6 if v < 16 else 8
def bsv(xs):          # nested B = 3: N_hi = 2 (8 b), N_any = 4 -> 2*8 + 2*4 = 24 bits
    order = sorted(range(8), key=lambda i: (-xs[i], i)); b = [0] * 8
    for k, i in enumerate(order[:4]): b[i] = 8 if k < 2 else 4
    return b
SH = {0: "#e6e6e6", 2: "#f6d3c8", 4: "#f7a48c", 6: "#f2603d", 8: "#c8174e"}
def row(x, y, vals, title):
    d.zt(x - 150, y, title, 13, w=145, align="right")
    for k, v in enumerate(vals):
        d.zb(x + k * 38, y, 34, 24, str(v), fill=SH.get(v, "#ffffff") if title.startswith(("bits", "GRINQH", "BitSieve")) else "#ffffff",
             fc="#000000", size=12, stroke="#000000" if not title.startswith(("bits", "GRINQH", "BitSieve")) else "none")
for j, (xs, tag) in enumerate([(xs1, "token t"), (xs2, "token t+1")]):
    X = 200 + j * 720; Y = 740
    d.zt(X - 10, Y, tag, 14, w=300, bold=True)
    row(X, Y + 30, xs, "|x| (INT8)")
    g = [grq(v) for v in xs]; b = bsv(xs)
    row(X, Y + 70, g, "GRINQH bits")
    row(X, Y + 110, b, "BitSieve bits")
    d.zb(X + 315, Y + 70, 150, 24, f"Σ = {sum(g)} bits ({sum(g)/8:.2f} b/col)", fill="none", fc=CRIMSON, size=12, stroke=CRIMSON)
    d.zb(X + 315, Y + 110, 150, 24, f"Σ = {sum(b)} bits ({sum(b)/8:.2f} b/col)", fill="none", fc=ORANGE, size=12, stroke=ORANGE)
d.zt(60, 900, "GRINQH thresholds in this toy: |x| < 2 → 0 b, < 4 → 2 b, < 8 → 4 b, < 16 → 6 b, else 8 b.   "
     "BitSieve descriptor: nested, B = 3 b/col → N_hi = 2 at 8 b, N_any = 4 (ties broken by column index).", 12, w=1400, align="left")
d.zt(60, 926, "Reading: the same thresholds give 30 bits for a loud token and 6 bits for a quiet one, so DRAM time per token varies 5×; "
     "the budget scan spends exactly 24 bits on both and re-ranks inside the budget.", 12, w=1400, align="left", color=MAROON)
d.zt(60, 952, "Toy numbers for illustration only; GRINQH's levels, skip cap and rebuild rule are from its paper (arXiv 2606.23419).", 11, w=1400, align="left", color="#555555", italic=True)
for k, (v, c) in enumerate([(0, "skip"), (2, "2 b"), (4, "4 b"), (6, "6 b"), (8, "8 b")]):
    d.chip(1160 + k * 62, 742, SH[v], c, 12, w=40)
d.save("/home/claude/day1/drawio/R5_1_Storyboard_GRINQH_vs_BitSieve.drawio")
print("ok")
