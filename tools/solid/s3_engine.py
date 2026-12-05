"""S3 - BitSieve engine microarchitecture (block level, A3 §6): (a) datapath + storage, (b) one input group on a timeline."""
from s_common import *
d = Z("S3_Engine_Microarchitecture", 1700, 1030)
STO = TEAL_D
def blk(x, y, w, h, t, fill=ORANGE, size=12): return d.zb(x, y, w, h, t, fill=fill, size=size)
d.zpanel(20, 50, 1660, 700, "(a) Engine block diagram: storage (dark teal), BitSieve logic (orange / crimson), control (black)", tsize=16)
# control strip
CT = d.zb(40, 70, 1620, 44, "Control FSM:  IDLE → DESC (fetch 32 B) → HIST → SCAN → TIER + PLAN → REPLAY τ = 0 … n_tiles−1 (STREAM ↔ DRAIN) → FLUSH → DONE"
         "      ·      descriptor regs: mode · N_hi/d · N_any/d · Θ · PROMO_EN · d_in · n_tiles · bases", fill=BLACK, size=13)
# stage labels
for x, t in ((40, "Pass 1: histogram"), (40, "")):
    pass
# --- row A: pass 1
d.zt(40, 128, "F1–F3 · pass 1 + scan (once per token per input group)", 14, w=600, align="left", bold=True, color=ORANGE)
XS = d.zb(40, 160, 120, 70, "Scratchpad\nx (INT8)", fill=TEAL, size=12)
XB = d.zb(195, 160, 120, 70, "x buffer\n4 KB BRAM\n(local copy)", fill=STO, size=12)
AB = blk(350, 160, 130, 70, "|x| = (x ⊕ s) + s\n8 b → 0…127")
LB = blk(515, 160, 130, 70, "LOD log-bin\nbin = 2e + m\n15 bins")
HI = blk(680, 160, 140, 70, "Histogram\n15 × 13-bit\ncounters")
SN = blk(855, 160, 190, 70, "Top-down scan (15 cyc)\n→ b_hi, b_any\n→ r_hi, r_any")
BU = d.zb(1080, 160, 170, 70, "Budgets\nN = ⌊frac·d_in / 256⌉\n(from descriptor)", fill=BLACK, size=12)
for a, b in ((XS, XB), (XB, AB), (AB, LB), (LB, HI), (HI, SN)):
    d.zline(a, "r", b, "l", sw=2)
d.zline(BU, "l", SN, "r", sw=2)
# --- row B: pass 2 + plan
d.zt(350, 233, "F4 + P · pass 2: tier map and fetch plan (streams in column order)", 14, w=700, align="left", bold=True, color=ORANGE)
TE = blk(350, 282, 200, 74, "Tier encoder + admit\ncounters (boundary bin\nadmitted in column order)")
TR = d.zb(585, 282, 120, 74, "Tier RAM\nd × 2 b\nskip / lo / hi", fill=STO, size=12)
PL = blk(740, 282, 220, 74, "Planner + coalescer\nper group g: SC, N0 runs,\nN1 runs · merge gap ≤ Θ")
PR = d.zb(995, 282, 150, 74, "Plan RAM\n4096 × 32 b\n(4 BRAM36)", fill=STO, size=12)
d.zline(XB, "b", TE, "l", pts=[(255, 319)], sw=2, label="x_j (2nd read)")
d.zline(SN, "b", TE, "t", pts=[(950, 270), (450, 270)], sw=2, label="b_hi, b_any, r_hi, r_any")
for a, b in ((TE, TR), (TR, PL), (PL, PR)):
    d.zline(a, "r", b, "l", sw=2)
d.zt(1160, 282, "entry = {region, start_col,\nncols, planes, group_end, last}", 12, w=230, align="left", h=40)
# --- row C: replay
d.zt(350, 380, "R · replay the same plan for every row tile τ", 14, w=600, align="left", bold=True, color=ORANGE)
AG = blk(995, 412, 150, 74, "Replay AGU\nbase + τ·stride\n+ start · 256 B")
SP4 = blk(1180, 412, 140, 74, "4 KB / 256-beat\nsplitter\n≤ 4 outstanding")
MIG = d.zb(1460, 160, 190, 330, "AXI4 → MIG\n→ DDR3\n\n128-bit beats\n1.6 GB/s peak\n\nAR: addr, len\nR: data in order\n(single ID)", fill=TEAL, size=13)
d.zline(PR, "b", AG, "t", sw=2)
d.zline(AG, "r", SP4, "l", sw=2)
d.zline(SP4, "r", (1460, 449), None, sw=2, label="AR")
TF = d.zb(1180, 515, 140, 52, "Tag FIFO\n{region, plane, col}", fill=STO, size=11)
d.zline(SP4, "b", TF, "t", sw=1.5)
# --- row D: execute
d.zt(350, 520, "X + S · execute and scale", 14, w=600, align="left", bold=True, color=CRIMSON)
RT = blk(1180, 600, 140, 74, "Stream router\nSC → scale buf\nN0/N1 → lanes")
d.barrow((1555, 492), (1555, 637), width=16, pts=[(1555, 637)])
d.zline(MIG, "b", RT, "r", pts=[(1555, 637)], sw=3, label="R data 128 b")
d.zline(TF, "b", RT, "t", sw=1.5)
OG = d.zb(350, 555, 160, 66, "Operand gen.\n{0, x, 2x, 3x}\n3x = x + 2x", fill=CRIMSON, size=12)
d.zline(XB, "b", OG, "l", pts=[(230, 588)], sw=2, label="x[col]")
LN = d.zb(545, 545, 400, 135, "", fill=CRIMSON)
d.zt(550, 548, "64 lanes (lane l owns rows l + 64b, b = 0…15)", 13, w=390, color="#ffffff", bold=True)
for k in range(8):
    d.zb(560 + k * 47, 578, 40, 48, "lane", fill="#e04a73", size=10)
d.zt(550, 630, "decode LUT → 4:1 sel → ≪2 → ± → acc0/acc1[b]\nsign latch 16 b · banks ping-pong by group", 12, w=390, color="#ffffff", h=40)
d.zline(OG, "r", LN, "l", sw=2, label="operand bus")
d.zline(RT, "l", LN, "r", pts=[(960, 637)], sw=2, label="2-bit codes × 64")
SB = d.zb(995, 690, 150, 46, "Scale buffer\n2 × 1 KB (s8)", fill=STO, size=11)
d.zline(RT, "b0", SB, "r", pts=[(1222, 713)], sw=1.5, label="SC")
SC = d.zb(350, 690, 210, 46, "Scale stage · 4 DSP48\ny_i += s8_ig·((acc0 ≪ 4) + acc1)", fill=CRIMSON, size=11)
OB = d.zb(40, 690, 150, 46, "Output buffer\n1024 × 32 b → y", fill=STO, size=11)
d.zline(LN, "b", SC, "r0", pts=[(745, 704)], sw=2, label="drain bank (256 cyc)")
d.zline(SB, "l", SC, "r1", pts=[(800, 713), (800, 722)], sw=1.5)
d.zline(SC, "l", OB, "r", sw=2)
d.zline(OB, "t", XS, "b", pts=[(115, 400)], sw=2, label="y per tile", color=TEAL_D)
MO = d.zb(1180, 690, 270, 46, "Monitor: BEATS_* · AXI_TXN · STALL_*", fill=PURPLE, size=11)
d.zline(RT, "b1", (1278, 690), None, sw=1.2, dashed=True)
# ---------------- (b) timeline ----------------
d.zpanel(20, 800, 1660, 200, "(b) One input group on the timeline: qkv of Qwen3-0.6B (d_in = 1024, 4 tiles), {4,skip} at B = 2 b/w  [est, 1 beat/cycle]", tsize=15)
x0, y0, sc = 160, 840, 1450 / 72000.0
def bar(t0, t1, row, lab, fill, fc="#ffffff"):
    d.zb(x0 + t0 * sc, y0 + row * 46, max(4, (t1 - t0) * sc), 36, lab, fill=fill, fc=fc, size=11)
for r, t in enumerate(["Front-end", "DRAM stream", "Scale drains"]):
    d.zt(30, y0 + r * 46 + 6, t, 13, w=125, align="right")
bar(0, 1024, 0, "", ORANGE); bar(1024, 1039, 0, "", BLACK); bar(1039, 2063, 0, "", ORANGE)
d.zt(x0 + 2100 * sc, y0 + 6, "pass 1 (1024) · scan (15) · pass 2 + plan (1024) ≈ 2.1 k cycles = 3 % of the group", 12, w=600, align="left")
t = 2063
for tau in range(4):
    bar(t, t + 16896, 1, f"tile τ = {tau}: 512 cols × 32 beats + 8 × 64 scale beats = 16 896 beats", TEAL if tau % 2 == 0 else TEAL_D)
    for g in range(8):
        gs = t + (g + 1) * 16896 / 8
        bar(gs, gs + 256, 2, "", CRIMSON)
    t += 16896
d.zt(x0, y0 + 2 * 46 + 40, "Plan built once, replayed 4×. Each group drain (256 cycles on 4 DSPs) hides under the next group's ≈ 2 100 beats. Total ≈ 69.6 k cycles = 0.70 ms at 100 MHz.", 12, w=1450, align="left")
d.save(OUT + "S3_Engine_Microarchitecture.drawio"); print("ok")
