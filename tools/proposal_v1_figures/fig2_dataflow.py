from dio import Diagram, box_style as B, container_style as C

d = Diagram("Fig2_Data_Movement_Comparison", 1300, 520)
CYL = ("shape=cylinder;whiteSpace=wrap;html=1;boundedLbl=1;size=10;fillColor=#ffe6cc;strokeColor=#d79b00;"
       "fontFamily=Helvetica;fontSize=10;fontColor=#000000;spacingTop=8;")
NOTE = ("text;html=1;align=center;verticalAlign=top;whiteSpace=wrap;fontFamily=Helvetica;fontSize=10;"
        "fontColor=#b85450;fontStyle=2;fillColor=none;strokeColor=none;")

# ---------------- (a) conventional ----------------
d.box(10, 15, 840, 200, "(a) Conventional weight-streaming accelerator &nbsp;<font style='font-weight:normal'>(INT4 weights, dequantize-then-MAC)</font>", C("grey", fill="#fafafa"))
dr1 = d.box(25, 75, 115, 80, "<b>DRAM</b><br>every bit of<br>every weight", CYL)
dma = d.box(190, 85, 95, 60, "<b>DMA</b>", B("purple"))
wsr = d.box(325, 85, 120, 60, "<b>Weight SRAM</b><br>buffer", B("yellow"))
deq = d.box(485, 85, 120, 60, "<b>Dequantize</b><br>q·s → INT8", B("green"))
mac = d.box(645, 85, 120, 60, "<b>MAC Array</b><br>multiply + add", B("green"))
ya = d.box(800, 95, 40, 40, "<b>y</b>", B("white", rounded=1))
d.edge(dr1, dma, "", kind="bus")
d.edge(dma, wsr, "write")
d.edge(wsr, deq, "read")
d.edge(deq, mac)
d.edge(mac, ya)
d.box(140, 152, 100, 40, "E<sub>DRAM</sub> × 4 bits<br>(100 % of bits)", NOTE)
d.box(325, 152, 120, 40, "2 × E<sub>SRAM</sub><br>per weight", NOTE)
d.box(485, 152, 280, 40, "scale multiply + multiplier per weight", NOTE)

# ---------------- (b) BitSieve ----------------
d.box(10, 240, 840, 265, "(b) BitSieve near-memory path &nbsp;<font style='font-weight:normal'>(activation-guided bit-plane streaming)</font>", C("red", fill="#fff7f6"))
xin = d.box(360, 285, 160, 50, "<b>Activation x</b> (INT8)<br>known before W is read", B("yellow"))
ase = d.box(190, 285, 130, 50, "<b>① Significance Encoder<br>+ Fetch Planner</b>", B("red", sw=2, size=10))
dr2 = d.box(25, 380, 115, 80, "<b>DRAM</b><br>only planned<br>bit-planes", CYL)
rtr = d.box(190, 390, 130, 60, "<b>②③ Coalescer<br>+ Stream Router</b>", B("red", sw=2, size=10))
psal = d.box(360, 390, 160, 60, "<b>④ Plane-Serial Lanes</b><br>4:1 mux + add", B("red", sw=2, size=10))
fold = d.box(560, 390, 150, 60, "<b>⑤ Correction +<br>Group-Scale Fold</b>", B("red", sw=2, size=10))
yb = d.box(800, 400, 40, 40, "<b>y</b>", B("white", rounded=1))
d.edge(xin, ase, "|x| test")
d.edge(ase, dr2, "fetch plan", kind="ctrl", exit=(0, 0.5), entry=(0.5, 0), pts=[(82, 310)])
d.edge(dr2, rtr, "", kind="bus", extra="strokeWidth=2.5;")
d.edge(rtr, psal, "", kind="stream")
d.edge(xin, psal, "x<sub>j</sub> broadcast", exit=(0.5, 1), entry=(0.5, 0))
d.edge(psal, fold)
d.edge(fold, yb, "results only", kind="result")
d.box(140, 455, 110, 45, "E<sub>DRAM</sub> × b<sub>eff</sub>(x) bits<br>b<sub>eff</sub> ≤ 4", NOTE)
d.box(330, 455, 210, 45, "0 SRAM accesses for weights<br>(buffer bypass)", NOTE)
d.box(560, 455, 170, 45, "1 scale multiply per group,<br>not per weight", NOTE)

# ---------------- comparison table ----------------
x0, y0 = 870, 15
cw = [150, 130, 140]
rows = [
    ("<b>Per weight, per token</b>", "<b>Conventional (a)</b>", "<b>BitSieve (b)</b>"),
    ("Bits crossing the DDR bus", "4 (+ scales)", "b<sub>eff</sub>(x) ∈ [0, 4]<br><i>target ≈ 2–3</i>"),
    ("DRAM burst efficiency", "high (sequential)", "kept high by<br>gap-fill coalescing"),
    ("On-chip SRAM accesses", "2 (write + read)", "0 (bypass)"),
    ("Arithmetic", "dequant mult + MAC", "4:1 mux + add"),
    ("Returned to compute side", "—", "d<sub>out</sub> results only"),
    ("Predictor or retraining?", "—", "No: exact |x| test,<br>offline thresholds τ"),
]
rh = 62
for r, row in enumerate(rows):
    xx = x0
    for c, txt in enumerate(row):
        if r == 0:
            col = "grey"
        elif c == 2:
            col = "red"
        else:
            col = "white"
        st = B(col, rounded=0, size=10, align="center" if c else "left",
               extra="spacingLeft=6;" + ("fillColor=#ffffff;" if c == 1 and r else ""))
        if c == 2 and r:
            st += "fillColor=#fdeeed;"
        d.box(xx, y0 + r * rh, cw[c], rh, txt, st)
        xx += cw[c]
d.text(x0, y0 + len(rows) * rh + 6, sum(cw), 50,
       "b<sub>eff</sub>(x) = average bits fetched per weight for this token, set by the Activation Significance "
       "Encoder. Targets are hypotheses to validate with the golden model (Part B).", size=9)

d.save("../drawio/Fig2_Data_Movement_Comparison.drawio")
print("ok")
