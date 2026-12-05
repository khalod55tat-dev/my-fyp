import sys; sys.path.insert(0, "../model")
from ckt import Ckt
from bitsieve_model import plan, planner_hw, router_hw
d = Ckt("Ckt2_Planner_Coalescer_Router", 1560, 900)
BLUE = "#6c8ebf"; RED = "#b85450"
d.lbl(20, 8, "Ckt-2 · Fetch planner + Q-aware burst coalescer + tag-free keep/promote router  (gap-fill bytes are turned into accuracy)", 13, w=1300, bold=True, h=20)

# ===================== (a) planner + coalescer =====================
d.panel(20, 40, 1520, 460, "(a) Need logic and Q-aware coalescer  (once per activation vector; RTL evaluates S0 and S1 of a column in the same cycle)", "blue", fill="#f3f7fd")
CC = d.reg(50, 150, 64, 50, "c<br>0 → 2·d_in−1", fill="#dae8fc")
d.lbl(40, 205, "chunk index<br>j = c≫1,  p = c[0]", 8, w=100, h=26, color="#555555")
JC = d.dot(140, 175)
d.wire(CC, "r", JC, "c", bus=True, arrow=False)
TR = d.blk(180, 110, 92, 64, "<b>Tier RAM [j]</b><br>(from Ckt-1)", "red", 9)
d.wire(JC, "c", TR, "l", pts=[(140, 142)], bus=True, label="j")
ORa = d.gate(320, 125, "or", 2, 50, 34)
JK1 = d.dot(295, 126)
d.wire(TR, "r0", JK1, "c", arrow=False, label="k₁")
d.wire(JK1, "c", ORa, "i0", pts=[(295, 133.5)])
d.wire(TR, "r1", ORa, "i1", pts=[(305, 158), (305, 150.5)], label="k₀")
JP = d.dot(140, 300)
d.wire(JC, "c", JP, "c", arrow=False, label="p = c[0]")
INVp = d.inv(320, 290, 36, 20)
d.wire(JP, "c", INVp, "i0")
ANDa = d.gate(420, 135, "and", 2, 50, 34, label="¬p·(k₁+k₀)")
ANDb = d.gate(420, 215, "and", 2, 50, 34, label="p·k₁")
d.wire(ORa, "o", ANDa, "i0", pts=[(395, 142), (395, 143.5)])
d.wire(INVp, "o", ANDa, "i1", pts=[(385, 300), (385, 160.5)], label="¬p")
d.wire(JK1, "c", ANDb, "i0", pts=[(295, 223.5)])
JP2 = d.dot(140, 340)
d.wire(JP, "c", JP2, "c", arrow=False)
d.wire(JP2, "c", ANDb, "i1", pts=[(405, 340), (405, 240.5)])
ORn = d.gate(500, 170, "or", 2, 50, 34, label="")
d.wire(ANDa, "o", ORn, "i0", pts=[(482, 152), (482, 178.5)])
d.wire(ANDb, "o", ORn, "i1", pts=[(482, 232), (482, 195.5)])
JN = d.dot(575, 187)
d.wire(ORn, "o", JN, "c", arrow=False, label="need")
d.lbl(470, 255, "need = ¬p·(k₁+k₀) + p·k₁", 9, w=150, bold=True, color="#1f4e8c")
# c bus to coalescer
d.wire(JP2, "c", (740, 420), None, pts=[(140, 420)], bus=True, arrow=False, label="c")
# ---- coalescer ----
d.box(600, 62, 920, 425, "", "rounded=0;html=1;fillColor=#ffffff;strokeColor=#6c8ebf;dashed=1;")
d.lbl(1300, 66, "Q-aware coalescer", 10, w=210, bold=True, color="#1f4e8c", align="right")
RUN = d.reg(620, 90, 50, 40, "run")
END = d.reg(620, 180, 50, 44, "END")
STA = d.reg(620, 300, 50, 44, "START")
d.wire(JN, "c", RUN, "t", pts=[(575, 75), (645, 75)], label="set")
d.lbl(612, 350, "all regs: en = need", 8, w=90, color="#555555")
# c trunk
d.wire((740, 420), None, (740, 165), None, bus=True, arrow=False)
GAP = d.op(790, 189, "−")
d.wire(END, "r", GAP, "l", bus=True)
JT1 = d.dot(740, 165); d.wire(JT1, "c", GAP, "t", pts=[(803, 165)], bus=True)
d.lbl(760, 218, "gap = c − END", 8, w=80, color="#555555")
CM1 = d.blk(860, 184, 70, 36, "gap ≤ Θ", "white", 10, bold=True)
d.wire(GAP, "r", CM1, "l", bus=True)
d.lbl(842, 128, "Θ (CSR)", 9, w=50, bold=True)
d.wire((895, 142), None, CM1, "t")
PL1 = d.blk(780, 250, 46, 22, "+1", "white", 10)
JT2 = d.dot(740, 261); d.wire(JT2, "c", PL1, "l", bus=True)
LEN = d.op(790, 309, "−")
d.wire(PL1, "b", LEN, "t", bus=True)
JS = d.dot(700, 322)
d.wire(STA, "r", JS, "c", bus=True, arrow=False)
d.wire(JS, "c", LEN, "l", bus=True)
d.lbl(756, 336, "len = c+1 − START", 8, w=100, color="#555555")
CM2 = d.blk(860, 304, 70, 36, "len ≤ Lmax", "white", 10, bold=True)
d.wire(LEN, "r", CM2, "l", bus=True)
d.lbl(890, 284, "Lmax", 8, w=30, color="#555555")
A3 = d.gate(990, 200, "and", 3, 50, 48, label="merge")
d.wire(RUN, "r", A3, "i0", pts=[(965, 110), (965, 208)], label="run")
d.wire(CM1, "r", A3, "i1", pts=[(950, 202), (950, 224)])
d.wire(CM2, "r", A3, "i2", pts=[(972, 322), (972, 240)])
JM = d.dot(1065, 224)
d.wire(A3, "o", JM, "c", arrow=False)
MX = d.mux(1110, 330.5, 1, 40, 70)
JT3 = d.dot(740, 347)
d.wire(JT3, "c", MX, "i0", bus=True)
d.wire(JS, "c", MX, "i1", pts=[(700, 373.5)], bus=True)
d.wire(JM, "c", MX, "s0", pts=[(1065, 420), (1130, 420)], label="merge")
d.lbl(1152, 334, "0: new burst<br>1: extend", 8, w=70, h=24, color="#555555")
# next-state feedback along the bottom
d.wire(MX, "o", STA, "l", pts=[(1200, 360.5), (1200, 470), (605, 470), (605, 322)], bus=True)
d.lbl(880, 472, "START ← merge ? START : c        END ← c + 1", 9, w=300, color="#1f4e8c", bold=True)
JT4 = d.dot(830, 261)
d.wire(PL1, "r", JT4, "c", arrow=False, bus=True)
d.wire(JT4, "c", END, "l", pts=[(830, 455), (595, 455), (595, 202)], bus=True)
# emit
INVm = d.inv(1090, 150, 36, 20)
d.wire(JM, "c", INVm, "i0", pts=[(1065, 160)])
AE = d.gate(1160, 120, "and", 3, 50, 48, label="emit")
d.wire(RUN, "r", AE, "i0", pts=[(965, 110), (1140, 110), (1140, 128)])
d.wire(INVm, "o", AE, "i1", pts=[(1135, 160), (1135, 144)])
d.wire(JN, "c", AE, "i2", pts=[(575, 52)], arrow=False, extra="") if False else None
d.lbl(1150, 175, "need", 8, w=30, color="#555555")
d.wire((1145, 182), None, AE, "i2", pts=[(1145, 160)])
PR = d.blk(1300, 150, 200, 110, "<b>Plan RAM — burst list</b><br>push {START, END − START}<br>≤ 2·d_in entries<br><i>replayed for every row tile and for Q/K/V, gate/up</i>", "red", 9)
d.wire(AE, "o", PR, "l", label="push", pts=[(1260, 144), (1260, 205)])
d.box(1260, 300, 250, 130,
      "<b>Θ from your Q-cost model</b><br>Merging a gap of g chunks costs g·t_Q; a new burst costs t_ovh.<br>"
      "Merge iff g ≤ Θ = ⌊t_ovh / t_Q⌋.<br>RISC-V measures t_ovh and t_Q with a short/long-burst microbenchmark at boot and writes Θ.<br>"
      "<i>Fig-3 example: 8 → 5 bursts at Θ = 1.</i>",
      "rounded=0;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;fontSize=9;fontFamily=Helvetica;align=left;verticalAlign=top;spacing=6;")

# ===================== (b) router keep / promote =====================
d.panel(20, 515, 760, 365, "(b) Stream router: tag-free keep / promote  (per chunk = T/4 B = 16 beats, at DRAM rate)", "yellow", fill="#fffaf0")
CB = d.reg(45, 600, 70, 50, "chunk c<br>start → +len", fill="#fff2cc")
d.lbl(40, 655, "beat b: 0 → 15 per chunk", 8, w=120, color="#555555")
d.lbl(40, 560, "burst {start, len} from Plan RAM (+ tile base)", 9, w=260)
d.wire((80, 575), None, CB, "t", bus=True)
JB = d.dot(140, 625)
d.wire(CB, "r", JB, "c", bus=True, arrow=False)
TR2 = d.blk(175, 590, 86, 50, "<b>Tier RAM [j]</b>", "red", 9)
d.wire(JB, "c", TR2, "l", pts=[(140, 615)], bus=True, label="j")
ORk = d.gate(300, 585, "or", 2, 46, 30)
JK = d.dot(282, 602.5)
d.wire(TR2, "r0", JK, "c", arrow=False, label="")
d.lbl(262, 588, "k₁", 8, w=14)
d.wire(JK, "c", ORk, "i0", pts=[(282, 592.5)])
d.wire(TR2, "r1", ORk, "i1", pts=[(290, 627.5), (290, 607.5)], label="k₀")
MP = d.mux(370, 575, 1, 40, 66)
d.wire(ORk, "o", MP, "i0", pts=[(355, 600), (355, 594.5)])
d.wire(JK, "c", MP, "i1", pts=[(282, 650), (360, 650), (360, 627.5)])
JP3 = d.dot(140, 700)
d.wire(JB, "c", JP3, "c", arrow=False, label="p")
d.wire(JP3, "c", MP, "s0", pts=[(390, 700)])
JPL = d.dot(440, 603)
d.wire(MP, "o", JPL, "c", arrow=False, label="")
d.lbl(418, 578, "planned", 9, w=50, bold=True)
d.lbl(40, 770, "PROMO_EN (CSR)", 9, w=100, bold=True)
JE = d.dot(480, 780)
d.wire((140, 780), None, JE, "c", arrow=False)
ORk2 = d.gate(560, 590, "or", 2, 46, 30, label="keep")
d.wire(JPL, "c", ORk2, "i0", pts=[(440, 597.5)])
d.wire(JE, "c", ORk2, "i1", pts=[(540, 780), (540, 612.5)])
INV1 = d.inv(470, 660, 32, 18)
d.wire(JPL, "c", INV1, "i0", pts=[(440, 669)])
APr = d.gate(560, 670, "and", 2, 46, 30, label="promo")
d.wire(INV1, "o", APr, "i0", pts=[(520, 669), (520, 677.5)])
d.wire(JE, "c", APr, "i1", pts=[(480, 692.5)])
d.wire(ORk2, "o", (770, 605), None, color=RED, bus=True)
d.lbl(612, 560, "keep → lane ICG + fold<br>(Ckt-3 / Ckt-4)", 9, w=150, h=28, color=RED, bold=True)
d.wire(APr, "o", (770, 685), None, color=RED)
d.lbl(640, 664, "promo → stat counter", 8, w=110, color=RED)
d.box(40, 800, 720, 70,
      "<b>Lemma (why no tag RAM and no keep_prev flop):</b> every burst starts at a needed chunk, so a gap S0 is always usable alone and a gap S1 "
      "always follows its own S0 one beat earlier in the same burst. With PROMO_EN = 1 every fetched beat is used ⇒ <b>UBR = 100 % by construction</b> "
      "(model: 0 of 178 662 gap chunks unusable). PROMO_EN = 0 gives the ablation baseline.",
      "rounded=0;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#d6b656;fontSize=9;fontFamily=Helvetica;align=left;verticalAlign=top;spacing=5;")

# ===================== (c) worked example =====================
d.panel(800, 515, 740, 365, "(c) Worked example — 16 columns, Fig-3 tiers, Θ = 1 chunk", "grey", fill="#fafafa")
T = [4,0,2,4,2,0,0,2,4,4,2,0,2,2,0,4]; enc = {0:0, 2:1, 4:2}; tiers = [enc[t] for t in T]
b0 = planner_hw(tiers, 0, 16); b1 = planner_hw(tiers, 1, 16); tags = router_hw(b1, tiers)
fetched = {t[0]: t for t in tags}
x0, cw, y0 = 820, 22, 600
d.lbl(x0, y0 - 30, "tier (bits)", 9, w=80, bold=True)
for j, t in enumerate(T):
    d.box(x0 + 2 * j * cw, y0 - 14, 2 * cw, 14, str(t), "rounded=0;html=1;fillColor=#f5f5f5;strokeColor=#999999;fontSize=9;fontFamily=Helvetica;")
need = set(c for j, k in enumerate(tiers) for c in ([2*j] if k else []) + ([2*j+1] if k == 2 else []))
for c in range(32):
    if c in need: f, s, lab = "#ffcc99", "#d79b00", ""
    elif c in fetched and fetched[c][4]: f, s, lab = "#b9e0a5", "#82b366", "+"
    else: f, s, lab = "#ffffff", "#bbbbbb", ""
    d.box(x0 + c * cw, y0, cw, 26, ("S0" if c % 2 == 0 else "S1") if not lab else "S" + str(c % 2) + "+",
          f"rounded=0;html=1;fillColor={f};strokeColor={s};fontSize=8;fontFamily=Helvetica;fontColor=#333333;")
def brackets(bl, y, color, name):
    d.lbl(x0 - 2, y - 2, name, 9, w=120, bold=True, color=color)
    for (s, n) in bl:
        d.box(x0 + s * cw + 1, y + 14, n * cw - 2, 8, "", f"rounded=0;html=1;fillColor={color};strokeColor=none;opacity=70;")
brackets(b0, y0 + 36, "#999999", f"Θ = 0: {len(b0)} bursts, 16 chunks")
brackets(b1, y0 + 72, "#d79b00", f"Θ = 1: {len(b1)} bursts, {sum(n for _, n in b1)} chunks")
for i, (f, s, txt) in enumerate((("#ffcc99", "#d79b00", "planned chunk"), ("#b9e0a5", "#82b366", "gap-fill chunk, promoted (S+)"), ("#ffffff", "#bbbbbb", "not fetched"))):
    d.box(x0 + i * 230, y0 + 118, 16, 12, "", f"rounded=0;html=1;fillColor={f};strokeColor={s};")
    d.lbl(x0 + i * 230 + 22, y0 + 117, txt, 9, w=200)
promo = sum(t[4] for t in tags)
d.box(x0, y0 + 145, 700, 80,
      f"<b>Result:</b> 16 needed chunks of 32 (b_eff = 2.0). Θ = 1 merges {len(b0)} → {len(b1)} bursts by fetching {sum(n for _, n in b1) - 16} gap chunks.<br>"
      f"All {promo} gap chunks are usable, so the router <b>promotes</b> them: columns "
      + ", ".join(str(t[1]) for t in tags if t[4]) + " go 2 b → 4 b at zero extra bytes.<br>"
      "Without promotion UBR = 16/19 = 84 %; with promotion every fetched byte reaches a lane (always, see lemma).",
      "rounded=0;whiteSpace=wrap;html=1;fillColor=#ffffff;strokeColor=#999999;fontSize=10;fontFamily=Helvetica;align=left;verticalAlign=top;spacing=6;")
d.save("../drawio/Ckt2_Planner_Coalescer_Router.drawio")
print("bursts", b0, b1, "promo", [(t[1], t[2]) for t in tags if t[4]])
