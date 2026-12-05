"""S7 - multiplier-free lane: (a) operand table + per-plane decode, (b) one lane (block level), (c) worked example, (d) ping-pong banks + scale drain."""
from s_common import *
d = Z("S7_Lane_and_Scale", 1600, 1000)
# ---------------- (a) operand table ----------------
d.zpanel(20, 60, 560, 430, "(a) Operand bus for column j (shared by 64 lanes)", tsize=15)
XJ = d.zb(40, 95, 110, 50, "x_j = 5\n(INT8)", fill=TEAL_D, size=13)
AD = d.circ(185, 100, 40, "+", fill=CRIMSON, size=18)
d.zline(XJ, "r", AD, "l", sw=2)
for k, (lab, val) in enumerate((("0", "0"), ("x", "5"), ("2x", "10"), ("3x", "15"))):
    d.zb(260 + k * 74, 95, 68, 50, f"{lab}\n= {val}", fill=CRIMSON, size=13)
d.zline(AD, "r", (260 + 3 * 74, 120), None, pts=[(240, 120), (240, 85), (482, 85), (482, 95)], sw=1.5)
d.zt(150, 150, "2x = x ≪ 1 (wire), 3x = x + 2x (one adder)", 12, w=400)
hdr = ["plane", "code 00", "01", "10", "11", "acc"]
tab = [("P0 {s, m2}", "+0", "+4x", "−0", "−4x", "acc0", "latch s"), ("P1 {m1, m0}", "0", "±x", "±2x", "±3x", "acc0", "s from P0"),
       ("R0 {r3, r2}", "0", "+x≪2", "−2x≪2", "−x≪2", "acc1", ""), ("R1 {r1, r0}", "0", "+x", "+2x", "+3x", "acc1", "")]
ws = [105, 66, 66, 78, 66, 56]
for k, h in enumerate(hdr):
    d.zb(40 + sum(ws[:k]), 190, ws[k] - 3, 30, h, fill=BLACK, size=12, bold=True)
for i, row in enumerate(tab):
    for k in range(6):
        f = (MAROON if i < 2 else "#a0526e") if k == 0 else "#f2f2f2"
        d.zb(40 + sum(ws[:k]), 224 + i * 40, ws[k] - 3, 36, row[k], fill=f, fc=("#ffffff" if k == 0 else "#000000"), size=12)
    if row[6]:
        d.zt(40 + sum(ws), 230 + i * 40, row[6], 11, w=70, align="left", color=MAROON, bold=True)
d.zt(40, 392, "Decode LUT per lane: (plane, code) → sel ∈ {0, x, 2x, 3x}, neg, ≪2, acc_id.\nM2 only: P0 alone → {0, ±5.5x} (one fractional bit).", 12, w=530, align="left", h=40)
d.zt(40, 440, "No multiplier: every product is a select, a shift and an add.", 12, w=530, align="left", bold=True, color=CRIMSON)
# ---------------- (b) one lane ----------------
d.zpanel(620, 60, 960, 430, "(b) One lane (rows l + 64b, b = 0…15), block level", tsize=15)
CD = d.zb(640, 100, 150, 56, "2-bit code\n(bits 2l+1 : 2l of beat)", fill=MAROON, size=11)
PK = d.zb(640, 175, 150, 50, "plane kind + b\n(from tag, beat cnt)", fill=BLACK, size=11)
LUT = d.zb(830, 120, 140, 90, "decode LUT\n→ sel, neg,\nshl2, acc_id", fill=ORANGE, size=12)
d.zline(CD, "r", LUT, "l0", sw=2); d.zline(PK, "r", LUT, "l1", sw=2)
MX = d.zb(1010, 100, 110, 130, "4:1\nselect", fill=CRIMSON, size=14)
d.zline((1065, 70), None, MX, "t", sw=2, label="operand bus {0, x, 2x, 3x}")
d.zline(LUT, "r", MX, "l", sw=2, label="sel")
SH = d.zb(1155, 140, 80, 50, "≪ 2 ?", fill=CRIMSON, size=13)
NG = d.zb(1270, 140, 80, 50, "± ", fill=CRIMSON, size=16)
d.zline(MX, "r", SH, "l", sw=2); d.zline(SH, "r", NG, "l", sw=2)
ADD = d.circ(1390, 140, 50, "+", fill=CRIMSON, size=20)
d.zline(NG, "r", ADD, "l", sw=2)
SL = d.zb(830, 260, 140, 60, "sign latch\n16 × 1 b\n(write P0, read P1)", fill=TEAL_D, size=11)
d.zline(LUT, "b", SL, "t", sw=1.5, label="s")
d.zline(SL, "r", NG, "b", pts=[(1310, 290)], sw=1.5, label="neg ⊕ s")
BA = d.zb(1010, 345, 260, 58, "bank A: acc0[16] · acc1[16]  (20 b)", fill=TEAL_D, size=12)
BB = d.zb(1010, 415, 260, 58, "bank B: acc0[16] · acc1[16]  (20 b)", fill=TEAL, size=12)
d.zline(ADD, "b", BA, "r", pts=[(1415, 374)], sw=2, label="acc[acc_id][b]")
d.zline(BA, "t", ADD, "r", pts=[(1140, 330), (1470, 330), (1470, 165)], sw=1.5, label="read-modify-write")
d.zb(1300, 415, 260, 58, "group parity selects the bank;\nthe other drains to the scale stage", fill="#f2f2f2", fc="#000000", size=11)
d.zt(640, 345, "Per lane: 1 LUT6-sized decode,\n1 mux, 1 shifter, 1 adder,\n2 × 2 × 16 × 20 b LUTRAM.\n64 lanes ⇒ 64 weights / cycle.", 12, w=350, align="left", h=80)
# ---------------- (c) worked example ----------------
d.zpanel(20, 540, 980, 440, "(c) Worked example: row 133 (lane 5, b = 2), column j, x_j = 5, w/s = −5.6875 (t = −6, r = +5)", tsize=15)
cols = ["step", "chunk", "code", "decode", "contribution", "acc0", "acc1"]
cw = [70, 90, 70, 230, 150, 90, 90]
for k, h in enumerate(cols):
    d.zb(40 + sum(cw[:k]), 580, cw[k] - 3, 30, h, fill=BLACK, size=12, bold=True)
ex = [("1", "P0", "11", "sign ← 1, m2 = 1 → 4x, negate", "−20", "−20", "0"),
      ("2", "P1", "10", "2x, negate (latched sign)", "−10", "−30", "0"),
      ("3", "R0", "01", "x ≪ 2", "+20", "−30", "20"),
      ("4", "R1", "01", "x", "+5", "−30", "25")]
for i, r in enumerate(ex):
    for k, c in enumerate(r):
        f = ((MAROON if i < 2 else "#a0526e") if k == 1 else "#f2f2f2")
        d.zb(40 + sum(cw[:k]), 614 + i * 40, cw[k] - 3, 36, c, fill=f, fc=("#ffffff" if k == 1 else "#000000"), size=12)
d.zb(40, 790, 790, 52, "group end:  a = (acc0 ≪ 4) + acc1 = −480 + 25 = −455    →    y += s8 · a    →    ÷16 · s_x · S: −455 / 16 = −28.4375", fill=CRIMSON, size=13)
d.zb(40, 852, 790, 40, "check: x · w/s = 5 × (−5.6875) = −28.4375  ✓   (lo tier stops after step 2: 5 × (−6) = −30)", fill="#f2f2f2", fc="#000000", size=12)
d.zt(40, 900, "Each step is beat b = 2 of one chunk. Steps 1–2 come from the N0 chunk pair (P0_j, P1_j) and steps 3–4 from the N1 pair, which may arrive later in the group (separate region); "
     "accumulation order does not matter. acc0 and acc1 stay separate so r keeps its 4 fraction bits.", 12, w=950, align="left", h=46)
# ---------------- (d) ping-pong timeline ----------------
d.zpanel(1040, 540, 540, 440, "(d) Ping-pong banks and the 4-DSP scale stage", tsize=15)
x0, y0 = 1120, 600
d.zt(1050, y0 + 8, "lanes", 12, w=60, align="right"); d.zt(1050, y0 + 58, "DSPs", 12, w=60, align="right")
for g in range(4):
    w = [140, 100, 120, 80][g]; xs = x0 + sum([140, 100, 120, 80][:g])
    d.zb(xs, y0, w - 3, 36, f"g{g} → bank {'AB'[g % 2]}", fill=(TEAL_D if g % 2 == 0 else TEAL), size=11)
    if g:
        d.zb(xs, y0 + 50, 64, 36, f"drain\ng{g-1}", fill=CRIMSON, size=10)
d.zt(x0, y0 + 96, "group time = beats in the group (≥ 256 cycles in practice)", 11, w=440, align="left")
eq = ("y_i += s8_{i,g} · ((acc0_i ≪ 4) + acc1_i)\n1024 rows / 4 DSP48 = 256 cycles per group\n"
      "final: y_i ← s_x · S_i · y_i / 16 (VU / firmware)")
d.zb(1060, 740, 500, 100, eq, fill=BLACK, size=13)
d.zb(1060, 855, 500, 105, "Stall rule: if a group has < 256 beats (< 8 columns at 4-bit), the lanes wait for the drain (STALL_SCALE). "
     "At B = 1–4 b/w with G = 128 a group carries ≈ 1 000–4 000 beats [est], so the drain is hidden.", fill="#f2f2f2", fc="#000000", size=12,
     extra="align=left;spacingLeft=10;spacingRight=10;")
d.save(OUT + "S7_Lane_and_Scale.drawio"); print("ok")
