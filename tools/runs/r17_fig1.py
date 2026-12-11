"""R17.1 (Run 17): how cheap can the LM-head screen be? Reference format F2 (hierarchy zoom, Zafri Fig 2.9).
Levels: LM head in DDR4 (N0 P0/P1 planes, N1 R0/R1 planes, scales, row-major INT8 copy; the S2.0 screen reads N0 only)
-> one row tile (1 024 rows) with three stacked screen copies (N3.0 / S2.0 / S1.0: share of columns fetched)
-> the REAL tier map of one token (Qwen3-0.6B spec head input, wiki0 position 100) for S2.0 and N3.0 (32 x 32 columns)
-> top-K rows -> INT8 pass 2. Bottom: embedded measured charts R17_2 (KL vs tok/s) and R17_3 (rank of the INT8 argmax).
usage (repo root): python3 tools/runs/r17_fig1.py -> diagrams/daily/R17_1_Head_Screen_Zoom_F2.drawio"""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-11_run17_head_screen")
sys.path.insert(0, os.path.join(ROOT, "model", "golden")); sys.path.insert(0, os.path.join(ROOT, "sim", "2026-12-06_run7_qwen3_perlayer"))
import bitsieve_a3 as A, vu_a3 as V
from run7lib import bins as rbins, scan as rscan
T = json.load(open(os.path.join(SIM, "head_time.json"))); S = json.load(open(os.path.join(SIM, "screens.json")))
hn = np.load(os.path.join(ROOT, "work", "run17", "wiki0_hn.npy"))[100]; xq, _ = V.q8(hn[None])
def tmap(mode, B, rh):
    Nh, Na = A.budgets(mode, B, rh, 1024); mh, ma = rscan(rbins(np.abs(xq)), (Nh, Na)); return (mh.astype(int) + ma.astype(int))[0]
TS, TN = tmap(A.M0, 2.0, 0.0), tmap(A.M1, 3.0, 0.05)
d = ZR("R17_1_Head_Screen_Zoom_F2", 1700, 1250)
d.zt(20, 8, "Run 17: the LM-head screen only has to rank — S2.0 (half the columns at 4 b) instead of N3.0 keeps the greedy token at every position — format F2", 19, w=1660, align="left", bold=True)
# ---- level 1: DDR
MC = d.ob(30, 80, 120, 60, "BitSieve engine\n4 HP ports", size=12)
d.tl(MC, "b", (200, 200), None, pts=[(90, 200)], sw=3); d.zt(70, 170, "pass 1", 11, w=100)
d.stack3d(200, 120, 420, 170, n=3, dx=8, dy=-8, fill="#e6e6e6", stroke="#666666", label="")
d.zt(205, 300, "LM head in KV260 DDR4 (tied, 151 936 × 1 024)", 13, w=410, align="left")
for k, (t, hl, fill) in enumerate((("N0\nP0 · P1\n79 MB", True, "#ffffff"), ("N1\nR0 · R1\n79 MB", False, "#ffffff"),
                                   ("scales\ns8u + Su", False, "#ffffff"), ("row-major\nINT8 copy\n157 MB", False, P_ORANGE_L))):
    d.ob(215 + k * 100, 140, 90, 130, t, size=12, sw=(2.5 if hl else 1), stroke=(NAVY if hl else "#000000"), fill=fill)
d.zt(205, 325, "S2.0 screen reads N0 only (+ scales); pass 2 reads K rows of the copy", 11, w=420, align="left", italic=True, color=GREY)
d.curved((260, 112), (700, 95), (480, 40))
# ---- level 2: one tile, three stacked screens
d.ob(700, 70, 470, 290, "", rounded=1, stroke=NAVY, sw=1.5)
d.zt(710, 76, "one row tile τ (1 024 rows) · columns fetched by each screen", 13, w=450, align="left")
for k, (name, frac, col) in enumerate((("N3.0", 0.714, "#555555"), ("S2.0", 0.5, ORANGE), ("S1.0", 0.25, "#999999"))):
    y = 120 + k * 72
    d.ob(720, y, 300, 52, "", fill="#ffffff", stroke="#555555")
    d.ob(720, y, 300 * frac, 52, "", fill=(P_ORANGE_L if name == "S2.0" else "#eeeeee"), stroke="none")
    h = T["head"]["nominal"][name]
    d.zt(1025, y + 2, f"{name}: {frac * 100:.0f} % of cols\n{h['MB']:.0f} MB · {h['ms']:.2f} ms [sim]", 11, w=140, h=48, align="left", color=("#000000" if name != "S2.0" else ORANGE), bold=(name == "S2.0"))
d.zt(720, 336, "N3.0 also fetches R planes for 3.6 % of columns (8-bit)", 11, w=440, align="left", italic=True, color=GREY)
d.curved((1100, 72), (1215, 100), (1180, 30))
# ---- level 3: real tier map of one token
d.ob(1210, 70, 470, 330, "", rounded=1, stroke=NAVY, sw=1.5)
d.zt(1220, 76, "real tier map, one token (wiki, position 100)", 13, w=450, align="left")
cs = {0: "#ffffff", 1: ORANGE, 2: NAVY}
d.zt(1225, 100, "S2.0 (512 cols)", 12, w=200, align="left", bold=True)
d.grid(1225, 122, 32, 32, cell=5, gap=1, color=lambda r, c: cs[int(TS[r * 32 + c])], stroke="#cccccc")
d.zt(1455, 100, "N3.0 (731 cols, 37 hi)", 12, w=210, align="left", bold=True)
d.grid(1455, 122, 32, 32, cell=5, gap=1, color=lambda r, c: cs[int(TN[r * 32 + c])], stroke="#cccccc")
d.zt(1225, 320, "white = skipped · orange = 4-bit (P0 P1) · navy = 8-bit (+ R0 R1)\nsame |x| ranking (golden front-end scan); only the budget differs", 11, w=440, h=40, align="left")
d.curved((1440, 400), (1270, 470), (1400, 470))
# ---- level 4: top-K -> pass 2
d.ob(700, 420, 560, 150, "", rounded=1, stroke=NAVY, sw=1.5)
d.zt(710, 426, "top-K tracker on y_int → pass 2 (VU, INT8 rows from the copy)", 13, w=540, align="left")
r = S["ranks"]
for k, sname in enumerate(("N3.0", "S2.0", "S1.0")):
    mx = max(r[sname]["rank_i8"])
    d.ob(720 + k * 180, 460, 165, 90, f"{sname}\nINT8-argmax rank\nmax {mx} of 151 936", size=12, fill=(P_ORANGE_L if sname == "S2.0" else "#ffffff"))
d.tri((1260, 500), (1400, 500), "Measure →", size=13)
d.ob(1410, 440, 270, 140, "S2.0 + K = 512 [new default]\nKL 0.231 / 0.203 (+2.5 % / +1.9 %)\ngreedy = full INT8 head 1 980 / 1 980\n62.2 tok/s vs 57.9 (ctx 512) [sim]", size=12, fill="#ffffff", stroke=ORANGE, sw=2)
d.ob(30, 380, 640, 190, "", fill="#ffffff")
d.zt(40, 386, "Why it works", 14, w=600, align="left", bold=True)
d.zt(42, 420, "The screen's logits are never used for the greedy token: they only choose which K rows pass 2 recomputes at INT8. "
     "Across 1 980 positions (wiki + code, every block at spec) the full-INT8-head argmax is at screen rank ≤ 8 (N3.0), ≤ 20 (S2.0), ≤ 131 (S1.5), ≤ 588 (S1.0). "
     "So S2.0 needs only K ≥ 32 for an identical greedy token, and K = 512 to keep the merged-logit KL within 2.5 % of today's head. "
     "Bytes of pass 1 fall 60 → 40 MB per token; tracker stalls at K = 512 ≤ 10.9 k cycles (44 µs) [sim].", 12, w=620, h=100, align="left")
# ---- charts
d.image(30, 600, 1060, 400, os.path.join(SIM, "R17_2_screen_pareto.png"))
d.image(1110, 600, 570, 370, os.path.join(SIM, "R17_3_rank_cdf.png"))
d.zt(30, 1010, "Measured: KL / rank on real Qwen3-0.6B weights and the complete A3 decode path (N3.0 layers + §7.5 VU + K smoothing + two-pass head), WikiText-2 tokens 3072–4607 and numpy source (1 980 positions). "
     "Simulated: pass-1 time with the Run-9 cycle model (real plans of 8 tokens), full token with the Run-11 model (KV via 4 HP ports, ctx 512). Format F2 (hierarchy zoom).", 12, w=1650, h=50, align="left")
d.save(os.path.join(ROOT, "diagrams", "daily", "R17_1_Head_Screen_Zoom_F2.drawio")); print("ok")
