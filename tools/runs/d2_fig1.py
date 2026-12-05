"""Figure D2.1 - composite (a)(b): three weight formats with a worked example, and the three tier sets at equal bytes."""
import sys; sys.path.insert(0, "/home/claude/day1/tools")
from zstyle import *
Z8, Z4, Z2, ZS = CRIMSON, ORANGE, "#f7a48c", "#e6e6e6"
d = Z("D2_1_TierSets_Composite", 1500, 900)
# ---------------- (a) formats + worked example ----------------
d.zpanel(20, 50, 760, 780, "Weight formats: one group, worked example (values in units of s4)", dash="2 3", tsize=15)
cols = [(40, "w / s4"), (120, "(i) 4-bit sign-magnitude\nS0 = {s, m2}   S1 = {m1, m0}"), (370, "(ii) Nested residual INT8 (ours)\nN0 = q4 (=INT4)   N1 = residual r"),
        (590, "(iii) Naive INT8\nMSB nibble = 4-bit tier")]
for x, t in cols:
    d.zt(x, 66, t, 12, w=(70 if x == 40 else 185), bold=True, h=44)
W = [("0.0", "0000", "0000", "00000000", "0", "0", "0", "+0.44"), ("2.6", "0011", "1010", "00101111", "0", "3", "2.625", "2.20"),
     ("-4.3", "1100", "1011", "10110010", "-5.5", "-4", "-4.3125", "-3.97"), ("6.8", "0111", "1101", "01111011", "+5.5", "7", "6.8125", "6.61")]
y0 = 130
for i, (w, sm, res, t8, r2, r4, r8, rn) in enumerate(W):
    y = y0 + i * 92
    d.zt(40, y + 10, w, 16, w=60, bold=True)
    # (i) sign-magnitude planes
    d.bits(120, y, list(sm), cell=22, fills=[ORANGE, ORANGE, Z2, Z2])
    d.zt(120, y + 26, f"4-b: {int(float(r4)):+d}" if r4 != "0" else "4-b: 0", 11, w=95, align="left")
    d.zt(205, y + 26, f"2-b (S0): {r2}", 11, w=110, align="left", color=(CRIMSON if r2 not in ('0',) and abs(float(r2) - float(w)) > 1.5 else "#000000"))
    # (ii) nested residual
    nb = format(int(r4) & 15, "04b")
    x2 = d.bits(370, y, list(nb), cell=22, fills=[TEAL_D] * 4)
    d.bits(x2 + 6, y, list(res), cell=22, fills=[ORANGE] * 4)
    d.zt(370, y + 26, f"4-b: q4 = {r4}", 11, w=95, align="left")
    d.zt(470, y + 26, f"8-b: {r8}", 11, w=100, align="left")
    # (iii) naive
    d.bits(590, y, list(t8), cell=18, fills=[TEAL] * 4 + ["#7fbcd4"] * 4, size=10)
    d.zt(590, y + 26, f"MSB tier: {rn}", 11, w=170, align="left", color=(CRIMSON if i == 0 else "#000000"), bold=(i == 0))
d.zb(120, 510, 220, 74, "2-bit tier = {0, ±5.5}\nzero stays zero, but |t| < 4 is lost", fill="#fbe3dc", fc="#000000", size=12)
d.zb(370, 510, 200, 74, "4-bit tier is exactly INT4;\n8-bit adds a signed residual\nnibble (step s4/16)", fill="#fbe3dc", fc="#000000", size=12)
d.zb(590, 510, 175, 74, "w = 0 is rebuilt as +0.44:\nthe same bias as the Day-1\nmidpoint bug", fill="#fbe3dc", fc=CRIMSON, size=12, stroke=CRIMSON)
d.zt(40, 600, "Lane view: a nibble is two 2-bit plane beats. The 8-b tier is the 4-b tier\nplus two more plane beats for the residual nibble r.", 13, w=720, align="left", h=40)
# lane icon: two beats into an adder
d.zb(60, 660, 120, 36, "N0 = q4: 2 beats", fill=TEAL_D, size=13); d.zb(60, 710, 120, 36, "N1 = r: 2 beats", fill=ORANGE, size=13)
P0 = d.circ(240, 685, 40, "+")
d.barrow((182, 678), (238, 700), width=10); d.barrow((182, 728), (238, 710), width=10)
d.zb(320, 680, 170, 50, "acc += x·q4 + (x·r)/16", fill=TEAL, size=13)
d.barrow((282, 705), (318, 705), width=10)
d.zt(505, 650, "Residual planes add with weight 1/16:\nthe accumulator gets 4 fraction bits.\nr is two's complement, so its MSB\nplane needs −x / −2x entries.", 12, w=270, align="left", h=80)
d.zt(20, 838, "(a)", 16, w=760, bold=True)
# ---------------- (b) tier sets at equal bytes ----------------
d.zpanel(810, 50, 670, 780, "Tier sets at the same budget B = 3.0 bits/column (16 columns = 48 bits)", dash="2 3", tsize=15)
X = [3, 41, 7, 90, 12, 2, 66, 25, 5, 18, 110, 9, 33, 1, 54, 15]
order = sorted(range(16), key=lambda j: -X[j])
cx0, cell = 900, 30
d.zt(830, 92, "|x_j|", 14, w=60, bold=True)
for j, v in enumerate(X):
    h = 8 + v * 0.55
    d.zb(cx0 + j * (cell + 4), 165 - h, cell, h, "", fill=(CRIMSON if j in order[:2] else MAROON))
    d.zt(cx0 + j * (cell + 4) - 3, 168, str(v), 10, w=cell + 6)
def tiers(n8, n4, n2):
    t = {}
    for k, j in enumerate(order):
        t[j] = Z8 if k < n8 else Z4 if k < n8 + n4 else Z2 if k < n8 + n4 + n2 else ZS
    return t
rows = [("{4-b, skip}", tiers(0, 12, 0), "12 × 4 b"), ("{4-b, 2-b, skip}", tiers(0, 8, 8), "8 × 4 b + 8 × 2 b"),
        ("{8-b, 4-b, skip}", tiers(2, 8, 0), "2 × 8 b + 8 × 4 b")]
for i, (nm, t, bud) in enumerate(rows):
    y = 205 + i * 175
    d.zt(830, y + 2, nm, 14, w=200, align="left", bold=True)
    d.zt(1260, y + 2, bud + " = 48 b", 13, w=200, align="right")
    gx, gy, gw, gh = d.grid(cx0, y + 32, 4, 16, cell=cell, gap=4, color=lambda r, c, t=t: t[c])
    d.brackets(gx, gy, gw, gh, pad=6)
    d.zt(830, y + 60, "W", 18, w=40, italic=True, bold=True)
d.zt(830, 735, "", 10)
d.chip(840, 735, Z8, "8-bit (2 nibbles)", w=130); d.chip(1000, 735, Z4, "4-bit", w=60)
d.chip(1090, 735, Z2, "2-bit (S0 only)", w=120); d.chip(1240, 735, ZS, "skipped (not fetched)", w=170)
d.zt(830, 770, "Columns are chosen by the same budget-exact log-bin scan of |x|; only the tier set differs.", 13, w=640, align="left")
d.zt(810, 838, "(b)", 16, w=670, bold=True)
d.save("/home/claude/day1/drawio/D2_1_TierSets_Composite.drawio"); print("saved")
