from ckt import Ckt
d = Ckt("Ckt4_Correction_Fold_and_Shared_Scale", 1560, 620)
RED = "#b85450"
d.lbl(20, 8, "Ckt-4 · Row-invariant correction fold + shared-DSP scale stage — removes the zero-point and midpoint terms with shift-adds, one multiply per row per group", 13, w=1500, bold=True, h=20)
# ============ (a) fold unit ============
d.panel(20, 40, 740, 360, "(a) Fold unit  (ONE per engine, updated once per kept chunk — same correction for all T rows)", "green", fill="#f4faf2")
d.lbl(28, 138, "2x", 10, bold=True, w=20)
d.lbl(28, 118, "from operand generator (Ckt-3a)", 8, w=170, color="#555555")
J2a = d.dot(90, 150); J2b = d.dot(223, 150); J2c = d.dot(275, 150)
d.wire((50, 150), None, J2a, "c", bus=True, arrow=False)
d.wire(J2a, "c", J2b, "c", bus=True, arrow=False); d.wire(J2b, "c", J2c, "c", bus=True, arrow=False)
SH = d.blk(120, 180, 40, 22, "≪1", "white", 10)
d.wire(J2a, "c", SH, "l", pts=[(90, 191)], bus=True)
A6 = d.op(210, 178, "+")
d.wire(SH, "r", A6, "l", bus=True, label="4x")
d.wire(J2b, "c", A6, "t", bus=True)
MP = d.mux(290, 150, 1, 40, 66)
d.wire(A6, "r", MP, "i0", pts=[(258, 191), (258, 165.5)], bus=True, label="")
d.lbl(232, 200, "6x", 9, bold=True, w=20)
d.wire(J2c, "c", MP, "i1", pts=[(275, 190.5)], bus=True)
d.wire((310, 245), None, MP, "s0")
d.lbl(296, 247, "p", 9, bold=True, w=12)
AK = d.gate(370, 165, "and", 2, 46, 30, label="×18")
d.wire(MP, "o", AK, "i0", pts=[(350, 178), (350, 172.5)], bus=True)
d.wire((358, 230), None, AK, "i1", pts=[(358, 187.5)])
d.lbl(330, 232, "keep", 9, w=30)
SUB = d.op(460, 167, "−")
d.wire(AK, "o", SUB, "l", bus=True, label="t")
CG = d.reg(520, 157, 60, 46, "C_g<br>18 b", fill="#d5e8d4")
d.wire(SUB, "r", CG, "l", bus=True)
JC = d.dot(610, 180)
d.wire(CG, "r", JC, "c", bus=True, arrow=False)
CL = d.gate(400, 255, "and", 2, 46, 30, label="×18")
d.wire(JC, "c", CL, "i0", pts=[(610, 240), (385, 240), (385, 262.5)], bus=True)
d.lbl(300, 272, "¬clr (group start)", 8, w=90)
d.wire((385, 277.5), None, CL, "i1", arrow=False)
d.wire(CL, "o", SUB, "b", pts=[(473, 270)], bus=True)
d.lbl(440, 140, "C ← C − t", 9, bold=True, w=70)
CS = d.reg(650, 157, 60, 46, "C_snap", fill="#d5e8d4")
d.wire(JC, "c", CS, "l", bus=True)
d.lbl(640, 210, "en = group_end", 8, w=80, color="#555555")
d.box(40, 300, 700, 88,
      "t = keep · (p = S0 ? 6x : 2x).   Kept S0 beat adds (φ − z)·x = (2 − 8)·x = −6x;  a kept S1 beat adds −2x, which cancels the midpoint, "
      "leaving −z·x = −8x for a 4-b column.  Tag-driven, so promoted beats are corrected automatically.<br>"
      "<b>Cost:</b> 1 shift, 2 adders, one 2:1 mux, one 18-b register — for the whole engine.",
      "rounded=0;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#82b366;fontSize=10;fontFamily=Helvetica;align=left;verticalAlign=top;spacing=6;")

# ============ (b) scale stage ============
d.panel(780, 40, 760, 360, "(b) Scale stage — 4 shared DSPs, overlapped with the next group", "green", fill="#f4faf2")
ACCS = d.stack(800, 100, 110, 60, "acc banks<br>64 lanes × 16", "yellow", n=2)
SNAP = d.stack(950, 100, 120, 60, "ACC_SNAP (ping-pong)<br>swap at group_end", "green", n=2)
d.wire(ACCS, "r", SNAP, "l", bus=True, label="1024×20")
MX = d.tmux(1110, 90, 40, 80, "rd", size=9)
d.wire(SNAP, "r", MX, "i0", pts=[(1090, 130), (1090, 114)], bus=True)
IC = d.reg(1100, 225, 60, 40, "r<br>0 → 255", fill="#f5f5f5")
d.wire(IC, "t", MX, "s")
AD = d.op(1200, 117, "+")
d.wire(MX, "r", AD, "l", bus=True)
d.wire(CS, "r", AD, "b", pts=[(740, 180), (740, 205), (1213, 205)], bus=True, color="#2d7a2d", label="C_snap (row-invariant)")
SC = d.blk(1250, 62, 100, 26, "s_{i,g}  (8-b DQ)", "orange", 9)
MU = d.op(1287, 117, "×", fill="#ffe6cc")
d.wire(AD, "r", MU, "l", bus=True)
d.wire(SC, "b", MU, "t", bus=True)
AY = d.op(1370, 117, "+")
d.wire(MU, "r", AY, "l", bus=True)
YR = d.blk(1430, 100, 96, 60, "<b>y_acc [1024]</b><br>32 b", "green", 9)
d.wire(AY, "r", YR, "l", bus=True)
d.wire(YR, "b", AY, "b", pts=[(1478, 185), (1383, 185)], bus=True)
d.box(1185, 95, 215, 75, "", "rounded=0;html=1;fillColor=none;strokeColor=#82b366;dashed=1;")
d.lbl(1188, 170, "× 4 DSP datapaths (rows 4r … 4r+3)", 8, w=220, color="#2d7a2d", bold=True)
d.blk(1430, 230, 96, 50, "tile end:<br>y_i × s_x → Out SRAM", "green", 8)
d.wire(YR, "b", (1478, 230), None, pts=[(1478, 220)], arrow=True)
# overlap gantt
gx, gy = 800, 285
d.lbl(gx, gy, "lanes", 9, bold=True, w=40); d.lbl(gx, gy + 26, "DSPs", 9, bold=True, w=40)
for k in range(5):
    d.box(gx + 50 + k * 120, gy - 2, 116, 20, f"group g{k}: ≥ 256 beats", "rounded=0;html=1;fillColor=#fff2cc;strokeColor=#d6b656;fontSize=8;")
    if k < 4:
        d.box(gx + 170 + k * 120, gy + 24, 60, 20, f"scale g{k}", "rounded=0;html=1;fillColor=#d5e8d4;strokeColor=#82b366;fontSize=8;")
d.lbl(gx, gy + 52, "Ping-pong snapshot at group end, so lanes never wait: 1024 rows ÷ 4 DSPs = 256 cycles per group, hidden while the next group streams "
      "(≥ 256 beats once 16 of the group's 256 column-planes are kept). Nearly-empty groups stall the lanes for the remainder.", 8, w=730, h=36, color="#555555")

# ============ (c) math ============
d.panel(20, 415, 1520, 195, "(c) What the hardware computes  (bit-exact against the reference in the Python model, including promoted beats)", "grey", fill="#fafafa")
d.box(40, 445, 900, 155,
      "<div style='font-size:13px'><b>y_i = s_x · Σ_g s_{i,g} · ( acc_{i,g} + C_g )</b></div><br>"
      "acc_{i,g} = Σ<sub>kept S0 beats</sub> 4·x_j·S0_{ij} + Σ<sub>kept S1 beats</sub> x_j·S1_{ij}  &nbsp;&nbsp;(per lane, mux + shift + add, Ckt-3)<br>"
      "C_g = Σ<sub>kept S0 beats</sub> (−6·x_j) + Σ<sub>kept S1 beats</sub> (−2·x_j) &nbsp;&nbsp;(once per engine, this figure)<br>"
      "For a 4-b column this is x_j·(q − 8); for a 2-b column x_j·(4·S0 + 2 − 8); for a skipped column 0.<br>"
      "<b>Multiplications:</b> standard dequantise-then-MAC needs one multiply per weight. BitSieve needs <b>none per weight</b> and "
      "one per (row, group): 128× fewer, which is why 4 DSPs are enough for 64 lanes × 16 rows.",
      "rounded=0;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#999999;fontSize=10;fontFamily=Helvetica;align=left;verticalAlign=top;spacing=10;")
d.box(960, 445, 560, 155,
      "<b>Scales and their bandwidth</b><br>• s_{i,g}: 8-bit double-quantised (per-row FP16 super-scale), T × 1 B = 1 KB = 4 chunks per (tile, group).<br>"
      "• Placed at the head of each group in DRAM, so they ride in the same coalesced bursts.<br>"
      "• A group whose columns are all skipped also skips its scale beats.<br>"
      "• Overhead at the 1.25 b/col budget ≈ 4 / 84 chunks ≈ 5 % (counted in every bandwidth number we report).<br>"
      "<b>Why not per-lane multipliers?</b> 64 DSPs would fit the XC7A35T (90), but each would work about 1 cycle in 80; "
      "the fold makes the per-weight path multiplier-free, which matters most in the ASIC.",
      "rounded=0;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;fontSize=10;fontFamily=Helvetica;align=left;verticalAlign=top;spacing=10;")
d.save("../drawio/Ckt4_Correction_Fold_and_Shared_Scale.drawio")
