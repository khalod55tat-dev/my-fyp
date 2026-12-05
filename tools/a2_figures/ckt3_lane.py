from ckt import Ckt
d = Ckt("Ckt3_Operand_Broadcast_and_PlaneSerial_Lane", 1560, 760)
YEL = "#d6b656"; RED = "#b85450"
d.lbl(20, 8, "Ckt-3 · Multiplier-free plane-serial lane — one shared operand generator, 64 lanes of mux + shift + add, clock-gated when idle", 13, w=1400, bold=True, h=20)
# ================= (a) operand generator =================
d.panel(20, 40, 1520, 190, "(a) Shared operand generator  (one per engine)", "yellow", fill="#fffaf0")
ACT = d.blk(40, 95, 100, 60, "<b>Act SRAM [j]</b><br>x_j  (INT8)", "yellow", 9)
d.lbl(44, 160, "j from router (Ckt-2b)", 8, w=110, color="#555555")
JX = d.dot(180, 125)
d.wire(ACT, "r", JX, "c", bus=True, arrow=False)
RX = 1500
rails = {"0": 100, "x": 125, "2x": 150, "3x": 175}
d.lbl(372, 93, "0", 9, w=12, bold=True)
d.wire((385, 100), None, (RX, 100), None, bus=True, arrow=False)
d.wire(JX, "c", (RX, 125), None, bus=True, arrow=False)
SH1 = d.blk(210, 139, 40, 22, "≪1", "white", 10)
d.wire(JX, "c", SH1, "l", pts=[(180, 150)], bus=True)
J2 = d.dot(290, 150)
d.wire(SH1, "r", J2, "c", bus=True, arrow=False)
d.wire(J2, "c", (RX, 150), None, bus=True, arrow=False)
AD3 = d.op(330, 162, "+")
d.wire(J2, "c", AD3, "l", pts=[(290, 175)], bus=True)
d.wire(JX, "c", AD3, "b", pts=[(180, 205), (343, 205)], bus=True)
d.wire(AD3, "r", (RX, 175), None, bus=True, arrow=False)
for k, (name, y) in enumerate(rails.items()):
    d.lbl(RX - 40, y - 15, name, 9, w=30, bold=True, align="right")
d.lbl(1060, 192, "{0, x, 2x, 3x} (10 b each) broadcast to all 64 lanes", 10, w=360, bold=True, color="#8a6d00", align="right")
d.lbl(620, 192, "1 shifter + 1 adder for the whole engine, not per lane", 9, w=330, italic=True, color="#555555")

# ================= (b) one lane =================
d.panel(20, 250, 1080, 490, "(b) Lane i  (× 64; lane i owns rows i, i+64, …, i+960 of a T = 1024 row tile)", "yellow", fill="#fffaf0")
MX = d.mux(500, 300, 2, 50, 120)
for k, (name, y) in enumerate(rails.items()):
    xt = 430 + 15 * k
    t = d.dot(xt, y)
    d.wire(t, "c", MX, f"i{k}", pts=[(xt, MX.at(f"i{k}")[1])], bus=True)
d.lbl(60, 300, "beat[127:0] from router  (16 B = 64 rows × 2 b of one plane of one column; a chunk is 16 beats)", 9, w=360, h=28)
BT = d.blk(60, 335, 120, 40, "beat [127:0]", "yellow", 9)
SL = d.blk(240, 335, 110, 40, "slice [2i+1 : 2i]", "white", 9)
d.wire(BT, "r", SL, "l", bus=True, label="128")
JD = d.dot(525, 455)
d.wire(SL, "b", JD, "c", pts=[(295, 455)], bus=True, arrow=False, label="d_i[1:0] = S0 or S1 digit of W[i][j]")
d.wire(JD, "c", MX, "s0", pts=[(MX.at("s0")[0], 455)])
d.wire(JD, "c", MX, "s1", pts=[(MX.at("s1")[0], 455)])
JP = d.dot(575, 355)
d.wire(MX, "o", JP, "c", bus=True, arrow=False, label="")
d.lbl(552, 330, "x·d", 9, w=24, bold=True)
SH2 = d.blk(595, 334.5, 40, 22, "≪2", "white", 10)
PM = d.mux(680, 330, 1, 40, 66)
d.wire(JP, "c", SH2, "l", pts=[(575, 345.5)], bus=True)
d.wire(SH2, "r", PM, "i0", bus=True)
d.wire(JP, "c", PM, "i1", pts=[(575, 370.5)], bus=True)
d.wire((700, 520), None, PM, "s0")
d.lbl(660, 522, "p  (0: S0 ⇒ ×4,  1: S1 ⇒ ×1)", 9, w=170)
ADD = d.op(760, 345, "+")
d.wire(PM, "o", ADD, "l", bus=True)
ACC = d.stack(830, 335, 70, 46, "acc bank_i<br>16 × 20 b", "yellow", n=2, size=9)
d.lbl(820, 300, "addr = beat b", 8, w=80, color="#555555")
d.wire((865, 312), None, ACC, "t")
d.wire(ADD, "r", ACC, "l", bus=True)
JA = d.dot(935, 358)
d.wire(ACC, "r", JA, "c", bus=True, arrow=False)
d.wire(JA, "c", (1090, 358), None, bus=True, color=RED, label="→ snapshot (Ckt-4)")
CLR = d.gate(600, 455, "and", 2, 46, 30, label="×20")
d.wire(JA, "c", CLR, "i0", pts=[(935, 432), (585, 432), (585, 462.5)], bus=True)
d.lbl(440, 470, "¬clr (1st chunk of group)", 8, w=118)
d.wire((560, 477.5), None, CLR, "i1", arrow=False)
d.wire(CLR, "o", ADD, "b", pts=[(773, 470)], bus=True)
# ICG
d.box(560, 555, 520, 170, "", "rounded=0;html=1;fillColor=#ffffff;strokeColor=#d6b656;dashed=1;")
d.lbl(570, 560, "Integrated clock gate (ICG) — lanes toggle only on beats with valid ∧ keep", 9, w=420, bold=True, color="#8a6d00")
EN = d.gate(620, 600, "and", 2, 46, 30, label="en")
d.lbl(560, 594, "valid", 9, w=40); d.lbl(560, 616, "keep", 9, w=40)
d.wire((596, 607.5), None, EN, "i0", arrow=False); d.wire((596, 622.5), None, EN, "i1", arrow=False)
LT = d.blk(720, 590, 70, 50, "LATCH<br>D → Q<br>(open when clk = 0)", "white", 8)
d.wire(EN, "o", LT, "l")
GA = d.gate(840, 610, "and", 2, 46, 30, label="")
d.wire(LT, "r", GA, "i0", pts=[(815, 615), (815, 617.5)])
d.lbl(780, 650, "clk", 9, w=30)
d.wire((805, 657), None, GA, "i1", pts=[(825, 657), (825, 632.5)])
d.wire(GA, "o", ACC, "b", pts=[(960, 625), (960, 400), (865, 400)], label="gclk / WE")
d.lbl(580, 680, "Glitch-free: en is latched while clk is low, so gclk never chops a pulse. On the FPGA use BUFGCE / CE pin; in the ASIC flow DC maps it to an ICG cell.",
      8, w=490, h=28, color="#555555")

d.box(40, 545, 500, 180,
      "<b>Beat-by-beat</b> (chunks c = 14…20 of the Ckt-2 example, 16 beats each)<br>"
      "<table border='1' cellpadding='2' style='font-size:9px;border-collapse:collapse'>"
      "<tr><th>chunk c</th><td>14</td><td>15</td><td>16</td><td>17</td><td>18</td><td>19</td><td>20</td></tr>"
      "<tr><th>column j</th><td>7</td><td>7</td><td>8</td><td>8</td><td>9</td><td>9</td><td>10</td></tr>"
      "<tr><th>plane p</th><td>S0</td><td>S1</td><td>S0</td><td>S1</td><td>S0</td><td>S1</td><td>S0</td></tr>"
      "<tr><th>planned</th><td>1</td><td>0</td><td>1</td><td>1</td><td>1</td><td>1</td><td>1</td></tr>"
      "<tr><th>keep</th><td>1</td><td>1 (promo)</td><td>1</td><td>1</td><td>1</td><td>1</td><td>1</td></tr>"
      "<tr><th>lane op</th><td>+4·x·d</td><td>+x·d</td><td>+4·x·d</td><td>+x·d</td><td>+4·x·d</td><td>+x·d</td><td>+4·x·d</td></tr>"
      "<tr><th>fold C_g</th><td>−6x</td><td>−2x</td><td>−6x</td><td>−2x</td><td>−6x</td><td>−2x</td><td>−6x</td></tr></table>"
      "gclk pulses only on beats with valid ∧ keep; DRAM bubbles (valid = 0) cost no lane power.",
      "rounded=0;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#999999;fontSize=9;fontFamily=Helvetica;align=left;verticalAlign=top;spacing=5;")

# ================= (c) array + worked example =================
d.panel(1120, 250, 420, 490, "(c) 64 lanes in parallel + worked example", "grey", fill="#fafafa")
for k, lab in enumerate(["Lane 0   ← beat[1:0]", "Lane 1   ← beat[3:2]", "Lane 63 ← beat[127:126]"]):
    yy = 290 + k * 44 + (14 if k == 2 else 0)
    d.blk(1150, yy, 360, 32, lab, "yellow", 10, extra="align=left;spacingLeft=10;")
d.lbl(1300, 365, "⋮", 14, w=30, bold=True, align="center")
d.box(1140, 440, 385, 140,
      "<b>Example</b>: x = 37, weight q = 11 = 4·S0 + S1 with S0 = 2, S1 = 3<br>"
      "<b>4-b tier</b> — S0 beat: bus[2] = 74, ≪2 → +296; S1 beat: bus[3] = +111<br>"
      "&nbsp;&nbsp;acc = 407 = 37·11; fold adds −6x − 2x = −296 → 111 = 37·(11 − 8) ✓<br>"
      "<b>2-b tier</b> — S0 beat only: acc = 296; fold adds −6x = −222<br>"
      "&nbsp;&nbsp;→ 74 = 37·(10 − 8), i.e. q̂ = 4·2 + 2 = 10 (midpoint)<br>"
      "<b>skip</b> — no beat, no clock, no correction.",
      "rounded=0;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#999999;fontSize=10;fontFamily=Helvetica;align=left;verticalAlign=top;spacing=6;")
d.box(1140, 592, 385, 120,
      "<b>Cost per lane</b>: 4:1 mux (10 b), 2:1 mux, 20-b adder, 16 × 20-b LUTRAM bank — <b>no multiplier</b>.<br>"
      "64 lanes consume one 16-B beat per cycle: at 100 MHz that is 1.6 GB/s, matched to the A7-Lite DDR3 ×16 peak. "
      "Scaling: lanes = bus width / 2 b (e.g. 256 lanes for a 64-B DDR4 bus).",
      "rounded=0;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;fontSize=10;fontFamily=Helvetica;align=left;verticalAlign=top;spacing=6;")
d.save("../drawio/Ckt3_Operand_Broadcast_and_PlaneSerial_Lane.drawio")
