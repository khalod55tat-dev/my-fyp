"""S7 v2 (Run 8): one lane of a replay slice + the scale stage (A3.1 §6.5-§6.6), redrawn in reference format F6
(pastel regions, rotated labels, dashed ellipse group, stacked dashed copies for the 64 lanes / 4 DSPs, orange trapezoid,
hollow block arrows, dash-dot blue separators, legend, Calibri) with a WORKED EXAMPLE whose numbers come from the golden
model (model/golden/bitsieve_a3.lane_decode). Widths are the Run-8 measured / worst-case values."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); sys.path.insert(0, os.path.join(ROOT, "model", "golden"))
from zref import *
import bitsieve_a3 as A
AN = json.load(open(os.path.join(ROOT, "sim", "2026-12-06_run8_golden_vectors", "analysis.json")))
# ---- worked example (golden model): x = 37, w -> t = -5, r = +6, s8 = 200
x, t, r, s8 = 37, -5, 6, 200
p0, p1, r0, r1 = [int(v[0]) if hasattr(v, "__len__") else int(v) for v in A.plane_codes(__import__("numpy").array([t], "int8"), __import__("numpy").array([r], "int8"))]
steps, acc, sg = [], [0, 0], 0
for pt, code, nm in ((A.PT_P0, p0, "P0 {sign,m2}"), (A.PT_P1, p1, "P1 {m1,m0}"), (A.PT_R0, r0, "R0 {r3,r2}"), (A.PT_R1, r1, "R1 {r1,r0}")):
    c, aid, sg = A.lane_decode(pt, code, x, sg); acc[aid] += c; steps.append((nm, code, c, aid, acc[0], acc[1]))
a = (acc[0] << 4) + acc[1]; term = s8 * a
assert acc[0] == t * x and acc[1] == r * x and a == x * (16 * t + r)
W = AN["widths_real"]; WW = AN["widths_worst"]
d = ZR("S7v2_Lane_Scale_F6", 1560, 960)
S_ = dict(sans=True)
d.zt(20, 8, "BitSieve lane and scale stage, one replay slice (A3.1 §6.5–6.6), with a worked example", 20, w=1300, align="left", bold=True)
# ---------------- per-column operand side (front, pink) ----------------
d.region(20, 60, 300, 520, P_FRONT)
d.zt(30, 66, "Per column j (broadcast)", 15, w=280, bold=True)
d.ob(40, 100, 120, 44, "x_j (INT8)\nfrom scratchpad", fill=P_FRONT, **S_, size=12)
d.ob(180, 100, 120, 44, "tag FIFO\n{region, plane, b}", fill=P_FRONT, **S_, size=12)
d.vbox(40, 170, 50, 240, "≪1  →  2x", fill="#ffffff", size=13)
d.vbox(100, 170, 50, 240, "x + 2x  →  3x", fill="#ffffff", size=13)
d.dellipse(160, 170, 140, 240, "Operand bus\n{0, x, 2x, 3x}\n(4 × 10 b)", dashed="2 2", size=13)
d.ob(40, 430, 260, 130, "Plane type per beat (from the router):\nN0 chunk → P0 then P1 (16 beats each)\nN1 chunk → R0 then R1\nSC beats → scale buffer (not lanes)",
     fill="#ffffff", **S_, size=12, align="left", extra="spacingLeft=8;")
d.hollow((322, 290), (368, 290), width=22)
# ---------------- lane (execution, yellow) ----------------
EX, EY = 370, 60
d.region(EX, EY, 560, 520, P_EXEC)
d.zt(EX + 10, EY + 6, "Lane l (×64 per slice; row 64b + l of beat b)", 15, w=520, align="left", bold=True)
for k in range(3, 0, -1): d.ob(EX + 20 + k * 9, EY + 44 + k * 9, 400, 330, "", fill=P_EXEC, dashed=True, sans=True)
d.ob(EX + 20, EY + 44, 400, 330, "", fill=P_EXEC, sans=True)
d.vbox(EX + 34, EY + 58, 44, 300, "2-bit code = beat[2l+1 : 2l]", fill="#ffffff", size=12)
d.vbox(EX + 88, EY + 58, 50, 300, "Decode LUT (per plane) → sel, neg, shl2, acc_id", fill=P_ORANGE_L, size=12)
d.vbox(EX + 148, EY + 58, 44, 300, "4 : 1 select", fill="#ffffff", size=13)
d.vbox(EX + 202, EY + 58, 40, 300, "≪ 2 (opt.)", fill="#ffffff", size=13)
d.vbox(EX + 252, EY + 58, 40, 300, "± (neg)", fill="#ffffff", size=13)
d.stack3d(EX + 306, EY + 70, 100, 110, n=3, dx=5, dy=5, fill="#f4b6a6", label=f"acc0 / acc1\n16 rows × 2\nping-pong\n20 b (real ≤ {max(W['max_acc0'], W['max_acc1'])} b)", back_dashed=True, sans=True, size=11)
d.stack3d(EX + 306, EY + 220, 100, 90, n=2, dx=5, dy=5, fill="#ffffff", label="sign latch\n16 b (one per b)", back_dashed=True, sans=True, size=11)
d.ob(EX + 440, EY + 60, 105, 300, "Decode table\n\nP0: latch sign;\n±(m2 ? 4x : 0) → acc0\n\nP1: ±{0,x,2x,3x}\n(latched sign) → acc0\n\nR0: {0,x,−2x,−x}≪2\n→ acc1\n\nR1: {0,x,2x,3x}\n→ acc1",
     fill="#ffffff", **S_, size=11, align="left", extra="spacingLeft=4;")
d.zt(EX + 20, EY + 395, "1 beat / cycle · no multiplier: select, shift, add · exhaustive check: 8 192 rows of the lane table (Run 8)", 12, w=530, align="left", h=34)
d.hollow((EX + 300, EY + 456), (EX + 300, EY + 500), width=18)
d.zt(EX + 330, EY + 452, "group end: swap banks", 12, w=200, align="left", italic=True)
# ---------------- scale stage (memory/blue) ----------------
SX, SY = 960, 60
d.region(SX, SY, 300, 520, P_MEM)
d.zt(SX + 10, SY + 6, "Scale stage (per slice)", 15, w=280, align="left", bold=True)
d.stack3d(SX + 20, SY + 50, 120, 60, n=3, dx=5, dy=5, fill=P_MEM, label="Scale buffer\ns8 (1 KB / group)", back_dashed=True, sans=True, size=11)
d.ob(SX + 160, SY + 50, 120, 60, f"a = (acc0 ≪ 4)\n+ acc1\n({WW['a']} b worst)", fill="#ffffff", **S_, size=11)
d.stack3d(SX + 20, SY + 160, 120, 90, n=4, dx=5, dy=5, fill="#b5d99c", label=f"× s8\n4 × DSP48E2\n256 cycles / group\n({WW['term']} b)", back_dashed=True, sans=True, size=11)
d.ob(SX + 160, SY + 160, 120, 90, f"partial y\n+= s8 · a\n{AN['widths_worst']['y_dIn4096'] + 1} b (Run 8)", fill="#ffffff", **S_, size=12)
PT = d.trap(SX + 40, SY + 290, 220, 60, "4-way reduce at tile end", fill=P_ORANGE, size=13)
d.ob(SX + 20, SY + 380, 260, 120, "y_i = s_x · S_i · y_int / 16 (VU, FP)\nS_i = FP16 super-scale per row\nstall if a group has < 256 beats\n(STALL_SCALE)",
     fill="#ffffff", **S_, size=12, align="left", extra="spacingLeft=8;")
d.hollow((EX + 562, 290), (SX - 2, 290), width=22)
d.separator(945, 60, 590)
d.itlabel(EX + 80, 588, 400, "per beat (16 B, 64 lanes in parallel)")
d.itlabel(SX + 10, 588, 280, "per scale group end")
d.legend6(1290, 80, [(P_FRONT, "Operand\ngeneration"), (P_EXEC, "Lane ×64"), (P_MEM, "Scale stage"), (P_ORANGE_L, "Decode LUT")], w=180, h=56, gap=12, size=15)
# ---------------- worked example ----------------
WY = 640
d.ob(20, WY, 1520, 270, "", fill="#ffffff")
d.zt(30, WY + 6, f"Worked example (golden model, one lane, one column): x = {x}, weight → t = {t} (sign 1, m = 101), r = +{r} (0110), s8 = {s8}", 14, w=1300, align="left", bold=True)
cols = ["Beat", "Plane", "Code", "Contribution", "acc0", "acc1"]
cw = [90, 170, 90, 260, 150, 150]
X0 = 40
for k, c in enumerate(cols):
    d.ob(X0 + sum(cw[:k]), WY + 40, cw[k], 30, c, fill=P_EXEC, **S_, size=13, bold=True)
expl = {0: "sign 1 latched; m2 = 1 → −4x", 1: "m1m0 = 01 → −x (latched sign)", 2: "r3r2 = 01 → +x ≪ 2", 3: "r1r0 = 10 → +2x"}
for i, (nm, code, c, aid, a0, a1) in enumerate(steps):
    vals = [f"b, {'N0' if i < 2 else 'N1'}", nm, format(code, "02b"), f"{c:+d}  ({expl[i]})", str(a0), str(a1)]
    for k, v in enumerate(vals):
        d.ob(X0 + sum(cw[:k]), WY + 70 + i * 30, cw[k], 30, v, fill="#ffffff", **S_, size=12)
d.ob(960, WY + 40, 560, 150, f"Group end:\na = (acc0 ≪ 4) + acc1 = ({acc[0]})·16 + {acc[1]} = {a}\n    = x · (16t + r) = {x} · {16 * t + r}  ✓\ns8 · a = {s8} · {a} = {term}\ny_i = s_x · S_i · ({term}) / 16 after the reduce",
     fill="#ffffff", **S_, size=13, align="left", extra="spacingLeft=10;")
d.zt(40, WY + 200, "A base (lo) column fetches only P0, P1 → acc1 gets nothing and the column is 4-bit; a skipped column sends no beats. "
     f"Real Qwen3 maxima (896 runs, Run 8): acc {max(W['max_acc0'], W['max_acc1'])} b, a {W['max_a']} b, y {W['max_y']} b; "
     f"worst case acc {WW['acc1']} b (fits 20 b), y {WW['y_dIn4096']} b (does not fit the A3.1 32-b reduce → 36 b).", 12, w=1480, align="left", h=50)
d.zt(20, 920, "Figure S7 v2 (format F6). One lane decodes a 2-bit plane code into select / shift / negate and adds into acc0 (INT4 part) or acc1 (residual); "
     "at group end 4 DSPs scale (acc0 ≪ 4) + acc1 by the 8-bit group scale. Numbers in the example come from the golden model.", 12, w=1520, align="left", h=34)
d.save(os.path.join(ROOT, "diagrams", "solid_v2", "S7v2_Lane_Scale_F6.drawio")); print("ok", steps, a, term)
