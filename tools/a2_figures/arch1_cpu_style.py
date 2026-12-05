from ckt import Ckt
d = Ckt("Arch1_BitSieve_SoC_CPU_Style", 1500, 1000)
F = ("#fbe5e5", "#b85450", "#f8cecc")   # front-end: region fill, stroke, box fill
E = ("#fff8e1", "#d6b656", "#fff2cc")
M = ("#eef4fc", "#6c8ebf", "#dae8fc")
P = ("#f3ecf6", "#9673a6", "#e1d5e7")
def region(x, y, w, h, c):
    d.box(x, y, w, h, "", f"rounded=0;html=1;fillColor={c[0]};strokeColor={c[1]};strokeWidth=1.5;")
def B(x, y, w, h, label, c, size=12, dashed=False, stack=0, bold=False):
    st = (f"rounded=0;whiteSpace=wrap;html=1;fillColor={c[2]};strokeColor={c[1] if c is not None else '#000'};"
          f"fontFamily=Helvetica;fontSize={size};fontColor=#000000;strokeWidth=1.3;" + ("dashed=1;dashPattern=3 3;" if dashed else "") +
          ("fontStyle=1;" if bold else ""))
    for k in range(stack, 0, -1):
        d.box(x + 7 * k, y - 7 * k, w, h, "", st)
    cid = d.box(x, y, w, h, label, st)
    from ckt import P as PP, STD4
    return PP(cid, x, y, w, h, dict(STD4, l0=(0, .3, 0, 0), l1=(0, .7, 0, 0), r0=(1, .3, 0, 0), r1=(1, .7, 0, 0),
                                   t0=(.3, 0, 0, 0), t1=(.7, 0, 0, 0), b0=(.3, 1, 0, 0), b1=(.7, 1, 0, 0)))
def ell(x, y, w, h, label, color="#333333", size=11):
    cid = d.box(x, y, w, h, label, f"shape=ellipse;perimeter=ellipsePerimeter;html=1;whiteSpace=wrap;fillColor=none;strokeColor={color};"
                f"dashed=1;dashPattern=6 4;strokeWidth=1.5;fontFamily=Helvetica;fontSize={size};fontColor=#000000;")
    from ckt import P as PP, STD4
    return PP(cid, x, y, w, h, dict(STD4))
STAR = "<font color='#b85450'><b>★</b></font>"
ORANGE = ("#ffcc99", "#d79b00"); BLUEA = ("#dae8fc", "#6c8ebf"); REDA = ("#f8cecc", "#b85450"); YELA = ("#fff2cc", "#d6b656")

region(20, 20, 1180, 300, F); region(20, 335, 1180, 330, E); region(20, 680, 1180, 300, M)
# ---------------- front-end ----------------
RV = B(45, 45, 150, 100, "<b>PicoRV32</b><br>RV32IM<br><font style='font-size:10px'>PCPI: bs.cfg · bs.run<br>bs.wait · bs.stat</font> " + STAR + "<sub>C5</sub>", P, 12)
SFU = B(45, 170, 150, 70, "<b>SFU-lite</b><br><font style='font-size:10px'>RMSNorm · RoPE · softmax · SiLU (LUT)</font>", P, 12)
CSR = B(45, 258, 150, 44, "<font style='font-size:10px'>CSRs: base, d_in, d_out,<br>N4, N24, Θ, PROMO_EN</font>", P, 10)
ACT = B(230, 45, 140, 60, "<b>Activation SRAM</b><br><font style='font-size:10px'>x (INT8), s_x</font>", F, 12)
HIST = B(230, 140, 140, 90, "|x| → log-bin<br><b>Histogram +<br>Budget Scan</b> " + STAR + "<sub>C2</sub>", F, 12)
TIER = B(410, 45, 140, 70, "<b>Tier Encoder</b><br><font style='font-size:10px'>bin → {skip, 2 b, 4 b}<br>admit counters</font> " + STAR + "<sub>C1</sub>", F, 12, stack=2)
TRAM = B(410, 160, 140, 50, "Tier RAM<br><font style='font-size:10px'>2 b × d_in</font>", F, 12, dashed=True)
PLAN = B(590, 45, 150, 80, "<b>Fetch Planner<br>+ Q-aware Coalescer</b> " + STAR + "<sub>C3</sub><br><font style='font-size:10px'>merge gap ≤ Θ</font>", F, 12)
PRAM = B(590, 160, 150, 60, "<b>Plan RAM</b><br><font style='font-size:10px'>burst list {start, len}</font>", F, 12, dashed=True)
BQ = d.box(790, 55, 170, 70, "Burst Queue", "shape=trapezoid;perimeter=trapezoidPerimeter;flipV=1;size=0.15;html=1;whiteSpace=wrap;"
           "fillColor=#ffcc99;strokeColor=#d79b00;strokeWidth=1.3;fontFamily=Helvetica;fontSize=13;fontStyle=1;fontColor=#000000;")
from ckt import P as PP, STD4
BQ = PP(BQ, 790, 55, 170, 70, dict(STD4, b=(.5, 0, 0, 0), t=(.5, 1, 0, 0)))  # flipV swaps top/bottom
LOOP = ell(990, 40, 190, 110, "<b>Tile-Replay Loop</b><br><font style='font-size:10px'>× d_out / T row tiles<br>× 3 (Q, K, V) · × 2 (gate, up)</font>")
ADDR = B(790, 190, 170, 64, "<b>Address Gen</b><br><font style='font-size:10px'>W_base + tile·stride + (T/4)·start</font>", F, 12)
# FE wiring
d.wire(ACT, "b", HIST, "t", bus=True, label="hist pass")
d.wire(ACT, "r", TIER, "l0", pts=[(385, 75), (385, 66)], bus=True, label="")
d.wire(HIST, "r", TIER, "l1", pts=[(395, 185), (395, 94)], label="b, r")
d.wire(TIER, "b1", TRAM, "t1", bus=True)
d.wire(TRAM, "r", PLAN, "l", pts=[(570, 185), (570, 85)], bus=True)
d.wire(PLAN, "b", PRAM, "t", bus=True)
d.fat(PRAM, "r", BQ, "l", color=ORANGE, width=12, pts=[(770, 190), (770, 90)])
d.fat(BQ, "b", ADDR, "t", color=ORANGE, width=12)
d.wire(LOOP, "b", ADDR, "r", pts=[(1085, 222)], extra="dashed=1;strokeColor=#333333;", label="replay")
d.wire(SFU, "t", RV, "b", arrow=True, extra="dashed=1;strokeColor=#9673a6;startArrow=classicThin;startFill=1;")
d.wire(SFU, "r", ACT, "l", pts=[(212, 205), (212, 75)], bus=True, label="x")
d.wire(RV, "l", CSR, "l", pts=[(32, 95), (32, 280)], extra="dashed=1;strokeColor=#9673a6;")
# separator
d.line((765, 25), (765, 318))
d.lbl(560, 290, "<i>value-aware · once per activation vector</i>", 11, w=200, color="#1f4e8c", align="right")
d.lbl(775, 290, "<i>value-blind · replayed per row tile</i>", 11, w=220, color="#1f4e8c")
# ---------------- execution engine ----------------
RT = B(45, 360, 100, 285, "<b>Stream<br>Router</b><br><br><font style='font-size:10px'>beat → j, p<br>keep / promo</font><br>" + STAR + "<sub>C3</sub>", E, 13)
PORTS = ell(178, 420, 115, 175, "Lane<br>ports<br><font style='font-size:10px'>128 b →<br>64 × 2 b</font>", size=12)
OPG = B(330, 365, 210, 52, "<b>Operand Generator</b><br><font style='font-size:10px'>{0, x, 2x, 3x}, 1 shift + 1 add</font>", E, 12)
LANES = B(330, 462, 210, 70, "<b>Plane-Serial Lanes × 64</b><br><font style='font-size:10px'>4:1 mux · ≪2 · add · ICG<br>16-row acc bank per lane</font> " + STAR + "<sub>C4</sub>", E, 12, stack=2)
FOLD = B(330, 565, 210, 58, "<b>Fold Unit</b><br><font style='font-size:10px'>C_g = Σ −6x / −2x (row-invariant)</font> " + STAR + "<sub>C4</sub>", E, 12)
SCALE = B(600, 462, 160, 70, "<b>Scale Stage</b><br><font style='font-size:10px'>snapshot + 4 shared DSPs<br>×s_{i,g}, ×s_x</font>", E, 12)
OUT = B(820, 462, 140, 70, "<b>Output SRAM</b><br><font style='font-size:10px'>y (32 b) → SFU</font>", E, 12)
MON = B(820, 568, 140, 52, "<b>BW / UBR Monitor</b><br><font style='font-size:10px'>6 counters</font> " + STAR + "<sub>C5</sub>", E, 11)
d.fat(RT, "r", PORTS, "l", color=ORANGE, width=12, pts=[(160, 507)])
d.fat(PORTS, "r", LANES, "l", color=ORANGE, width=12, pts=[(312, 507), (312, 497)])
d.wire(OPG, "b", LANES, "t", bus=True, label="broadcast")
d.wire(RT, "r0", OPG, "l", pts=[(165, 445.5), (165, 391)], label="j → x_j")
d.wire(RT, "b", FOLD, "l", pts=[(95, 655), (315, 655), (315, 594)], label="keep, p")
d.fat(LANES, "r", SCALE, "l", color=YELA, width=10)
d.wire(FOLD, "r", SCALE, "b", pts=[(680, 594)], bus=True, label="C_g")
d.fat(SCALE, "r", OUT, "l", color=YELA, width=10)
d.wire(RT, "b", MON, "b", pts=[(95, 655), (890, 655)], label="")
d.wire(OUT, "t", SFU, "b", pts=[(890, 345), (210, 345), (210, 255), (120, 255)], extra="strokeColor=#2d7a2d;", label="y → next layer")
d.line((570, 345), (570, 660))
d.lbl(345, 637, "<i>per beat · no multipliers</i>", 11, w=215, color="#1f4e8c", align="right")
d.lbl(580, 637, "<i>per row-group · 4 DSPs</i>", 11, w=200, color="#1f4e8c")
# ---------------- memory subsystem ----------------
FIFO = B(45, 715, 160, 60, "<b>Read-Data FIFO</b><br><font style='font-size:10px'>16-B beats; chunk = 16 beats</font>", M, 12)
MIG = B(320, 712, 270, 68, "<b>MIG 7-series DDR3 Controller</b><br><font style='font-size:10px'>UI 128 b @ 100 MHz</font>", M, 12)
AXIM = B(800, 715, 220, 60, "<b>AXI4 Read Master</b><br><font style='font-size:10px'>INCR bursts ≤ Lmax</font>", M, 12)
DDR = d.box(320, 845, 270, 100, "<b>DDR3 512 MB (×16)</b><br><font style='font-size:10px'>≈ 1.6 GB/s peak<br>the memory wall</font>",
            "shape=ellipse;perimeter=ellipsePerimeter;html=1;whiteSpace=wrap;fillColor=#dae8fc;strokeColor=#6c8ebf;strokeWidth=1.5;fontFamily=Helvetica;fontSize=12;fontColor=#000000;")
DDR = PP(DDR, 320, 845, 270, 100, dict(STD4))
MEMRV = B(45, 850, 160, 60, "Boot ROM +<br>I/D BRAM (RISC-V)", ("", "#666666", "#f5f5f5"), 11)
d.fat(ADDR, "r", AXIM, "r", color=ORANGE, width=12, pts=[(1100, 222), (1100, 745)], label="")
d.lbl(1108, 470, "bursts<br>{addr, len}", 10, w=80, h=28, bold=True)
d.fat(AXIM, "l", MIG, "r", color=BLUEA, width=10, label="AR")
d.edge(MIG.id, DDR.id, "", kind="raw")
c = list(d.cells[-1]); c[5] = ("shape=flexArrow;html=1;startArrow=block;endArrow=block;width=16;endWidth=14;startWidth=14;endSize=5;startSize=5;"
                              "fillColor=#f8cecc;strokeColor=#b85450;exitX=0.5;exitY=1;entryX=0.5;entryY=0;")
d.cells[-1] = tuple(c)
d.lbl(470, 800, "DDR3 ×16 pins", 10, w=100, bold=True, color="#b85450")
d.fat(MIG, "l", FIFO, "r", color=ORANGE, width=12, label="")
d.fat(FIFO, "t", RT, "b", color=ORANGE, width=14, pts=[(125, 690), (95, 690)])
d.lbl(150, 683, "only the planned + gap-fill planes", 10, w=200, bold=True, color="#8a5a00")
d.box(650, 820, 530, 140,
      "<b>Weight layout in DRAM (bit-plane, prefix-contiguous)</b><br><font style='font-size:10px'>row tile (T = 1024 rows) → group (128 cols, scales first) → column → S0 | S1, T/4 = 256 B each</font>",
      "rounded=0;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#6c8ebf;fontFamily=Helvetica;fontSize=11;fontColor=#000000;align=left;verticalAlign=top;spacing=6;")
cells = [("s", "#e1d5e7")] + [("S0", "#ffcc99"), ("S1", "#ffe6cc")] * 7
for k, (t, f) in enumerate(cells):
    d.box(665 + k * 33, 880, 33, 26, t + ("" if t == "s" else f"<sub>{(k-1)//2}</sub>"), f"rounded=0;html=1;fillColor={f};strokeColor=#999999;fontSize=9;fontFamily=Helvetica;")
d.lbl(665, 912, "a 2-b column needs only its S0 chunk; a 4-b column reads S0 + S1 back-to-back; skipped columns are holes the coalescer may bridge", 9, w=505, h=30, color="#555555")
# ---------------- legend ----------------
lx = 1225
d.lbl(lx, 25, "Legend", 13, bold=True, w=100)
items = [(F, "Token Front-end (decides)"), (E, "Plane Execution Engine (computes)"), (M, "Memory Subsystem (moves)"), (P, "RISC-V control plane")]
for k, (c, t) in enumerate(items):
    d.box(lx, 55 + k * 40, 50, 28, "", f"rounded=0;html=1;fillColor={c[2]};strokeColor={c[1]};")
    d.lbl(lx + 58, 62 + k * 40, t, 10, w=200)
d.box(lx, 215, 50, 28, "", "rounded=0;html=1;fillColor=#ffffff;strokeColor=#000000;dashed=1;dashPattern=3 3;")
d.lbl(lx + 58, 222, "on-chip RAM written once per vector", 10, w=200)
d.box(lx, 255, 50, 28, "", "shape=trapezoid;perimeter=trapezoidPerimeter;flipV=1;size=0.15;html=1;fillColor=#ffcc99;strokeColor=#d79b00;")
d.lbl(lx + 58, 262, "queue", 10, w=200)
d.box(lx, 295, 50, 28, "", "shape=ellipse;html=1;fillColor=none;strokeColor=#333333;dashed=1;dashPattern=6 4;")
d.lbl(lx + 58, 302, "loop / port group", 10, w=200)
d.fat((lx, 350), None, (lx + 50, 350), None, color=ORANGE, width=10)
d.lbl(lx + 58, 343, "bit-plane data stream", 10, w=200)
d.lbl(lx, 375, STAR + " Cn = contribution n", 10, w=200)
d.box(lx, 405, 260, 150,
      "<b>Contributions</b><br>"
      "<b>C1</b> Activation-steered bit-plane fetch<br>"
      "<b>C2</b> Budget-exact tiering (same bytes every token)<br>"
      "<b>C3</b> Plan once, replay per tile; Q-aware coalescing with gap-fill promotion (UBR = 100 %)<br>"
      "<b>C4</b> Multiplier-free lanes + row-invariant fold<br>"
      "<b>C5</b> PCPI custom instructions + in-hardware bandwidth metrics",
      "rounded=0;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#999999;fontFamily=Helvetica;fontSize=10;fontColor=#000000;align=left;verticalAlign=top;spacing=8;")
d.box(lx, 570, 260, 200,
      "<b>Read it like a CPU</b><br>"
      "activation vector ⇄ instruction stream<br>"
      "budget scan ⇄ branch predictor (what matters)<br>"
      "tier encoder ⇄ decoders<br>"
      "Plan RAM ⇄ µop cache<br>"
      "tile-replay loop ⇄ loop cache<br>"
      "stream router ⇄ scheduler<br>"
      "64 lanes ⇄ execution ports<br>"
      "<i>Decode the activations once; replay the fetch micro-ops for every row tile.</i>",
      "rounded=0;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;fontFamily=Helvetica;fontSize=10;fontColor=#000000;align=left;verticalAlign=top;spacing=8;")
d.save("../drawio/Arch1_BitSieve_SoC_CPU_Style.drawio")
