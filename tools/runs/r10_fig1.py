"""Figure R10.1 (format F5, decision + system composite, Zafri Fig 3.3): the two-pass LM head.
Left dotted panel: bracketed h x W_head = logits (pass-1 top-K rows highlighted). White diamond with maroon outline:
"row in the pass-1 top-K?" -> no: keep the INT4 screen logit; yes: fetch the row's INT8 copy (q = 16t + r) from the
row-major region in DRAM. Teal chassis with orange engine squares (PicoRV32 + BitSieve). Orange dotted side panel:
the VU adder tree (128 INT8 MAC/cycle) computes the K refined logits; big black arrow -> top-K logit unit -> argmax.
Embedded real chart: R10_3 (recall / KL vs K, measured).
usage (repo root): python3 tools/runs/r10_fig1.py <screen> <K> <chart.png> -> diagrams/daily/R10_1_Two_Pass_LM_Head_F5.drawio"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio"))
from zref import *
SCR, K, CHART = sys.argv[1], int(sys.argv[2]), sys.argv[3]
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
d = ZR("R10_1_Two_Pass_LM_Head_F5", 1700, 1000)
d.zt(20, 6, f"Two-pass LM head on BitSieve (Run 10): {SCR} screen of all 151 936 rows, then the top-{K} rows at INT8", 20, w=1600, align="left", bold=True)
X, Y = 20, 60
# ---- dotted panel with bracketed matrices
d.ob(X, Y, 300, 560, "", fill="none", dashed="2 3", sw=1.5)
d.zt(X + 10, Y + 8, "pass 1 (BitSieve engine, column layout)", 12, w=280, bold=True)
d.zt(X + 10, Y + 36, "h (1024, INT8)", 11, w=110); d.bmatrix(X + 50, Y + 60, 6, 1, cell=9, gap=2, color="#c8174e")
d.zt(X + 88, Y + 100, "×", 18, w=40)
d.zt(X + 120, Y + 36, f"W_head 151 936 × 1024", 11, w=170)
hi = {(1, c) for c in range(8)} | {(4, c) for c in range(8)} | {(7, c) for c in range(8)}
d.bmatrix(X + 140, Y + 60, 10, 8, cell=9, gap=2, color="#1b8db6", hi=hi)
d.zt(X + 120, Y + 180, f"{SCR}: every row\n(P0 + P1 planes only)" if SCR == "I4" else f"{SCR}: planned planes", 11, w=170, h=34)
d.zt(X + 125, Y + 225, "=", 18, w=40)
d.zt(X + 30, Y + 255, "screen logits z̃ (151 936)", 11, w=240)
d.bmatrix(X + 140, Y + 280, 10, 1, cell=9, gap=2, color="#9fc9df", hi={(1, 0), (4, 0), (7, 0)})
d.zt(X + 30, Y + 410, f"top-K tracker on the reduce output\n(K = {K}; no logits written to DRAM)", 11, w=260, h=40)
d.tl((X + 160, Y + 400), None, (X + 160, Y + 455), None, sw=1.2)
d.ob(X + 60, Y + 460, 200, 70, f"top-{K} row ids\n+ screen logits", fill="#ffffff", size=12)
# ---- diamond
DI = d.odiamond(X + 360, Y + 190, 190, 170, f"row i in the\npass-1 top-{K}?", size=15)
d.tl((X + 260, Y + 495), None, DI, "l", pts=[(X + 330, Y + 495), (X + 330, Y + 275)], sw=1.2)
NO = d.ob(X + 375, Y + 440, 160, 60, f"keep z̃_i\n({SCR} screen logit)", fill="#ffffff", size=12)
d.tl(DI, "b", NO, "t", sw=1.2, label="no", size=11)
# ---- chassis
m = d.zchassis(X + 620, Y + 40, 300, 420, cpu="PicoRV32 + VU", engine="BitSieve", engine_n=6)
d.tl(DI, "t", m["ME"], "l", pts=[(X + 455, Y + 120), (X + 600, Y + 120), (X + 600, Y + 380)], sw=1.5, label="yes: fetch row i", size=11, color="#c8174e")
d.ob(X + 600, Y + 480, 340, 100, "", fill="#ffffff", stroke="#000000")
d.zt(X + 610, Y + 484, "DRAM (KV260 DDR4)", 12, w=320, align="left", bold=True)
d.ob(X + 612, Y + 510, 150, 60, "column-plane region\nP0 P1 (R0 R1) · pass 1", size=10)
d.ob(X + 775, Y + 510, 155, 60, "row-major INT8 copy\nq = 16t + r · 1 KB / row", size=10, fill=ORANGE, fc="#ffffff")
d.zt(X + 600, Y + 585, "+ 155.6 MB stored (KV260: fits; A7-Lite: does not)", 10, w=340, italic=True, color=GREY)
# ---- orange dotted side panel
SX = X + 990
d.ob(SX, Y, 280, 560, "", fill="none", stroke=ORANGE, dashed="2 3", sw=1.5)
d.zt(SX + 10, Y + 8, "pass 2 (VU, 128 INT8 MAC/cycle)", 12, w=260, bold=True, color=ORANGE)
d.adder_tree(SX + 26, Y + 50, levels=3, d=18, dx=28)
d.zt(SX + 10, Y + 215, f"K = {K} rows × 1024 MAC\n= {K * 1024 // 128} cycles + {K} KB read", 12, w=260, h=40)
d.barrow((SX + 140, Y + 270), (SX + 140, Y + 340), width=26)
d.grid(SX + 60, Y + 350, 2, 12, cell=10, gap=3, color=lambda r, c: ORANGE)
d.zt(SX + 10, Y + 385, "refined logits z_i = s_x · S_i · Σ s8 · q · x / 16", 11, w=260)
d.ob(SX + 40, Y + 430, 200, 60, "merge: z_i for top-K,\nz̃_i elsewhere → argmax / sample", size=11)
d.tl((X + 940, Y + 540), None, (SX, Y + 540), None, color=ORANGE, sw=2, arrow=True)
d.tl(NO, "b", (SX + 140, Y + 600), None, pts=[(X + 455, Y + 600), (SX + 140, Y + 600)], sw=1.2)
d.tl((SX + 140, Y + 600), None, (SX + 140, Y + 490), None, sw=1.2)
# ---- embedded measured chart
d.image(X, Y + 630, 1260, 300, CHART)
d.zt(X + 1290, Y + 640, "Measured on real Qwen3-0.6B weights and real final hidden states (wiki, FP layers).\n\nThe screen only has to RANK: the INT8 rows fix the logits that the argmax and the sampler actually use, the tail keeps the screen logits.", 12, w=360, align="left", h=200)
d.save(os.path.join(OUT, "R10_1_Two_Pass_LM_Head_F5.drawio")); print("ok")
