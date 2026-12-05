from dio import Diagram, box_style as B, container_style as C

d = Diagram("Fig7_PlaneSerial_Lane_and_Fold", 1300, 680)
ELL = ("shape=ellipse;perimeter=ellipsePerimeter;whiteSpace=wrap;html=1;fillColor=#d5e8d4;strokeColor=#82b366;fontFamily=Helvetica;"
       "fontSize=18;fontStyle=1;fontColor=#000000;")

# ---------------- broadcast operand generator ----------------
d.box(10, 15, 760, 130, "Broadcast Operand Generator (shared by all L lanes, one per engine)", C("green", fill="#f6fbf5"))
xj = d.box(30, 65, 85, 45, "<b>x<sub>j</sub></b><br>INT8", B("yellow", size=10))
x3 = d.box(160, 55, 120, 65, "<b>3x = (x≪1) + x</b><br>one adder", B("green", size=10))
ops = d.box(325, 50, 140, 75, "<b>Operand set</b><br>O = {0, x, 2x, 3x}", B("green", size=10))
sh = d.box(510, 55, 160, 65, "<b>Shift</b><br>≪ 2 for S0 · ≪ 0 for S1", B("green", size=10))
seg = d.box(690, 65, 70, 45, "<b>s</b><br>(router)", B("white", size=10))
d.edge(xj, x3, "")
d.edge(x3, ops, "")
d.edge(ops, sh, "")
d.edge(seg, sh, "", kind="ctrl")
bus = d.box(40, 170, 1240, 16, "", "rounded=0;html=1;fillColor=#82b366;strokeColor=#5a8a48;")
d.text(1000, 148, 280, 20, "<b>operand bus O[0..3]</b> → all lanes", size=10, align="right")
d.edge(sh, bus, "", exit=(0.5, 1), entry=(0.49, 0))

# ---------------- one lane in detail (+ shadows for replication) ----------------
for k in (2, 1):
    d.box(30 + k * 8, 210 + k * 8, 580, 250, "", "rounded=1;html=1;fillColor=#ffffff;strokeColor=#b85450;dashed=1;")
d.box(30, 210, 580, 250, "④ Lane i <font style='font-weight:normal'>(×64)</font>", C("red", dashed=False, fill="#fff7f6"))
dig = d.box(50, 260, 120, 55, "<b>digit d<sub>i</sub></b> (2 b)<br>from router", B("white", size=10))
mux = d.box(215, 245, 90, 90, "<b>4:1<br>MUX</b><br>O[d<sub>i</sub>]", B("green", size=11))
add = d.box(355, 262, 56, 56, "+", ELL)
acc = d.box(455, 240, 135, 100, "<b>Acc bank</b><br>acc<sub>i</sub>[row/L]<br>T/L × 24 b<br>(LUTRAM / regs)", B("yellow", size=10))
cgate = d.box(50, 375, 255, 60, "<b>Clock-gate enable</b><br>chunk valid ∧ keep ∧ lane active", B("blue", size=10, dashed=True))
d.edge(dig, mux, "select")
d.edge(bus, mux, "", exit=(0.1774, 1), entry=(0.5, 0))
d.edge(mux, add, "")
d.edge(acc, add, "read", exit=(0, 0.3), entry=(1, 0.3))
d.edge(add, acc, "write", exit=(1, 0.75), entry=(0, 0.75))
d.edge(cgate, mux, "", kind="ctrl", exit=(0.82, 0), entry=(0.5, 1))
d.text(330, 360, 270, 80, "<i>Per cycle: select a broadcast operand with the 2-bit digit, then add. No multiplier in the lane.</i>", size=9)

# ---------------- fold ----------------
d.box(650, 210, 630, 250, "⑤ Row-Invariant Correction + Group-Scale Fold (once per group of G inputs)", C("red", fill="#fff7f6"))
cg = d.box(798, 238, 120, 45, "<b>C<sub>g</sub></b><br>from planner", B("yellow", size=10))
add2 = d.box(830, 300, 56, 56, "+", ELL)
mul = d.box(925, 285, 110, 85, "<b>× s<sub>i,g</sub> · s<sub>x</sub></b><br>1 multiplier / lane,<br>used once per group", B("green", size=10))
scb = d.box(925, 390, 110, 50, "<b>Scale Buffer</b><br>s<sub>i,g</sub> (FP16)", B("yellow", size=10))
yacc = d.box(1080, 285, 180, 85, "<b>y<sub>acc</sub>[i]</b><br>FP16 / fixed-point<br>(accumulates over groups)", B("yellow", size=10))
d.edge(acc, add2, "acc<sub>i</sub> (int)", exit=(1, 0.5), entry=(0, 0.5), pts=[(620, 290), (620, 328)])
d.edge(cg, add2, "", exit=(0.5, 1), entry=(0.5, 0))
d.edge(add2, mul, "")
d.edge(scb, mul, "")
d.edge(mul, yacc, "")
d.text(670, 385, 240, 60, "<i>After folding, acc<sub>i</sub> is cleared for the next group. Lanes keep T/64 rows each, so L lanes cover a whole row tile.</i>", size=9)

# ---------------- output + equations ----------------
outw = d.box(1080, 490, 180, 60, "<b>Output Writer</b><br>y → Activation Buffer", B("green", size=10))
topk = d.box(1080, 575, 180, 70, "<b>⑥ Logit Top-k reducer</b><br>(LM head only, optional)<br>keeps k best (value, idx)", B("green", size=10, dashed=True))
d.edge(yacc, outw, "", exit=(0.5, 1), entry=(0.5, 0))
d.edge(outw, topk, "", kind="ctrl", exit=(0.5, 1), entry=(0.5, 0))

eq = ("<b>What the hardware computes (exact for the fetched precision)</b><br><br>"
      "acc<sub>i</sub> = Σ<sub>j∈g, k<sub>j</sub>&gt;0</sub> Σ<sub>s &lt; k<sub>j</sub>/2</sub> &nbsp;x<sub>j</sub> · 4<sup>(1−s)</sup> · d<sub>ij</sub><sup>(s)</sup>"
      " &nbsp;&nbsp;&nbsp;← mux + add only (lanes)<br>"
      "C<sub>g</sub> = Σ<sub>j∈g, k<sub>j</sub>&gt;0</sub> &nbsp;x<sub>j</sub> · (φ<sub>k<sub>j</sub></sub> − z)"
      " &nbsp;&nbsp;&nbsp;← shift-add, once per column (planner)<br>"
      "y<sub>i</sub> += s<sub>i,g</sub> · s<sub>x</sub> · (acc<sub>i</sub> + C<sub>g</sub>)"
      " &nbsp;&nbsp;&nbsp;← one multiply per row per group (fold)<br><br>"
      "<i>Because φ and z do not depend on row i, the per-weight correction collapses to one scalar per group. "
      "That saves ≈ G·T multiply-adds per group compared with correcting every weight.</i>")
d.box(30, 490, 1020, 140, eq, B("white", size=11, align="left", valign="top", extra="spacingLeft=10;spacingTop=8;"))

d.save("../drawio/Fig7_PlaneSerial_Lane_and_Fold.drawio")
print("ok")
