"""Figure R13.1 (format F5, decision + system composite, Zafri Fig 3.3): sampling after the two-pass LM head (Run 13).
Left dotted panel: bracketed x × W_head = y_int (pass 1) with the optional Gumbel noise added before the top-K tracker.
White diamond with maroon outline: "sampler needs mass beyond the top-K?" (top-k ≤ K / min-p / greedy -> no; T-only or
top-p ≥ 0.9 -> yes). Teal chassis with orange engine squares; DRAM box with both pass-2 sources (KV260 row copy,
A7-Lite block refine from the column planes). Orange dotted side panel: VU adder tree, argmax(z/T + g) or top-k/top-p over K.
Embedded measured chart R13_3 (tail mass + Gumbel coupling).
usage (repo root): python3 tools/runs/r13_fig1.py -> diagrams/daily/R13_1_Head_Sampling_F5.drawio"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio"))
from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-09_run13_head_sampling")
R = json.load(open(os.path.join(SIM, "results.json")))["FP"]
tv = lambda s, v: R["tv"][f"{s}|{v}"]["mean"]; tail = R["tail"]["K128|T1.0"]["mean"]
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
d = ZR("R13_1_Head_Sampling_F5", 1700, 1130)
d.zt(20, 6, "Sampling after the two-pass LM head (Run 13): what the VU can sample from, and the Gumbel-tracker option", 20, w=1600, align="left", bold=True)
X, Y = 20, 60
d.ob(X, Y, 320, 560, "", fill="none", dashed="2 3", sw=1.5)
d.zt(X + 10, Y + 8, "pass 1 (engine, column planes, uniform S)", 12, w=300, bold=True)
d.zt(X + 10, Y + 36, "x (INT8)", 11, w=110); d.bmatrix(X + 50, Y + 60, 6, 1, cell=9, gap=2, color="#c8174e")
d.zt(X + 88, Y + 100, "×", 18, w=40)
d.zt(X + 130, Y + 36, "W_head 151 936 × 1024", 11, w=170)
hi = {(1, c) for c in range(8)} | {(5, c) for c in range(8)}
d.bmatrix(X + 150, Y + 60, 10, 8, cell=9, gap=2, color="#1b8db6", hi=hi)
d.zt(X + 125, Y + 185, "=", 18, w=40)
d.zt(X + 20, Y + 210, "y_int (36 b) per row", 11, w=150, align="left")
d.bmatrix(X + 150, Y + 210, 10, 1, cell=9, gap=2, color="#9fc9df", hi={(1, 0), (5, 0)})
d.zt(X + 185, Y + 250, "⊕", 26, w=40, color=ORANGE)
d.ob(X + 225, Y + 240, 85, 56, "Gumbel n_i\n= g_i·T / c\n(16-b PRNG + LUT)", size=9, fill=P_ORANGE_L, dashed=True)
d.zt(X + 10, Y + 330, "top-K tracker on y_int (+ n_i)\nK = 128 (32 in Gumbel mode)\nonly K rows survive pass 1", 11, w=170, h=60, align="left")
d.tl((X + 230, Y + 330), None, (X + 230, Y + 400), None, sw=1.2)
d.ob(X + 60, Y + 405, 200, 60, "K row ids\n(no tail logits kept)", fill="#ffffff", size=12)
d.zt(X + 10, Y + 480, f"FP mass outside the top-128 at T = 1:\nmean {tail:.1%} (median {R['tail']['K128|T1.0']['median']:.1%}) [meas]", 11, w=300, h=40, color=MAROON)
DI = d.odiamond(X + 380, Y + 170, 210, 190, "sampler needs\nmass beyond\nthe top-K?", size=15)
d.tl((X + 260, Y + 435), None, DI, "l", pts=[(X + 350, Y + 435), (X + 350, Y + 265)], sw=1.2)
NO = d.ob(X + 375, Y + 420, 220, 90, f"no: greedy · Qwen3 T0.6 k20 p0.95 ·\nmin-p 0.1 → sample the K refined\nlogits (TV {tv('qwen3-think', 'T128'):.3f} = INT8 head\n{tv('qwen3-think', 'I8'):.3f}) [meas]", fill="#ffffff", size=11)
d.tl(DI, "b", NO, "t", sw=1.2, label="no", size=11)
m = d.zchassis(X + 650, Y + 40, 290, 400, cpu="PicoRV32 + VU", engine="BitSieve", engine_n=6)
d.tl(DI, "t", m["ME"], "l", pts=[(X + 485, Y + 120), (X + 630, Y + 120), (X + 630, Y + 360)], sw=1.5, color="#c8174e")
d.zt(X + 340, Y + 95, f"yes: T1 / top-p 0.95\n(truncated TV {tv('T1-full', 'T128'):.3f})\n→ Gumbel mode", 11, w=140, h=52, color="#c8174e", align="left")
d.ob(X + 620, Y + 470, 350, 130, "", fill="#ffffff")
d.zt(X + 630, Y + 474, "pass-2 rows from DRAM", 12, w=330, align="left", bold=True)
d.ob(X + 632, Y + 500, 160, 60, "KV260: row-major\nINT8 copy, 1 KB / row\n(+157 MB)", size=10, fill=ORANGE, fc="#ffffff")
d.ob(X + 800, Y + 500, 160, 60, "A7-Lite: block refine\n64-row beats of the\ncolumn planes (+0 MB)", size=10, fill=P_ORANGE_L)
d.zt(X + 630, Y + 566, "both give the same ranking set; values per-row S vs uniform S", 10, w=330, italic=True, color=GREY)
SX = X + 1010
d.ob(SX, Y, 300, 600, "", fill="none", stroke=ORANGE, dashed="2 3", sw=1.5)
d.zt(SX + 10, Y + 8, "pass 2 + sampler (VU, 128 INT8 MAC/cycle)", 12, w=280, bold=True, color=ORANGE)
d.adder_tree(SX + 34, Y + 50, levels=3, d=18, dx=28)
d.zt(SX + 10, Y + 215, "K rows × 1024 MAC → z_i\n(refined logits, exact INT8)", 12, w=280, h=40)
d.barrow((SX + 150, Y + 265), (SX + 150, Y + 325), width=26)
d.grid(SX + 70, Y + 335, 2, 12, cell=10, gap=3, color=lambda r, c: ORANGE)
d.ob(SX + 20, Y + 380, 260, 70, "Gumbel mode: token = argmax_i (z_i / T + g_i)\n(g_i regenerated from the row id)", size=11)
d.ob(SX + 20, Y + 465, 260, 60, "normal mode: top-k / top-p / min-p\nover the K refined logits", size=11)
d.tl((X + 972, Y + 540), None, (SX, Y + 540), None, color=ORANGE, sw=2)
d.tl(NO, "b", (SX + 150, Y + 640), None, pts=[(X + 485, Y + 640), (SX + 150, Y + 640)], sw=1.2)
d.tl((SX + 150, Y + 640), None, (SX + 150, Y + 527), None, sw=1.2)
d.image(X, Y + 660, 1150, 391, os.path.join(SIM, "R13_3_tail_gumbel.png"))
G = json.load(open(os.path.join(SIM, "gumbel_check.json")))["same_as_I8"]
d.zt(X + 1180, Y + 680, "Measured on the real Qwen3-0.6B head and real h (FP layers, 768 positions).\n\n"
     f"Gumbel tracker (hardware integers, golden tracker): the sampled token equals the full-INT8-head sample in "
     f"{G['T1.0 K32']['frac']:.1%} (K = 32) / {G['T1.0 K128']['frac']:.1%} (K = 128) of draws at T = 1.", 12, w=330, align="left", h=230)
d.zt(X, Y + 1060, "Figure R13.1 (format F5). Sampling after the two-pass LM head: the tracker keeps only K rows, so samplers that need mass beyond the top-K use the Gumbel mode (noise added to y_int before the tracker).", 12, w=1600, align="left")
d.save(os.path.join(OUT, "R13_1_Head_Sampling_F5.drawio")); print("ok")
