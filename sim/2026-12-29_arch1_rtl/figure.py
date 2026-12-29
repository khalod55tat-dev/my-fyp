"""Figure A5.1 (format F6): the shared-fetch engine. The plane pattern and scores are real: Qwen3-0.6B layer 13 qkv, 4 consecutive code tokens."""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../.."); sys.path.insert(0, f"{ROOT}/tools/drawio"); sys.path.insert(0, f"{ROOT}/model/golden")
from zref import *; import bitsieve_sf as S
A = np.load(f"{ROOT}/work/arch1/acts.npz")["13.qkv"][8:12].astype(float); x = np.round(A * 255 / 511).astype(int); fe = S.front_end(x, int(3.5 * 1024) // 2); pl = fe["planes"]
j0 = max(range(0, 1000), key=lambda j: len(set(pl[j:j + 20])) * 10 + np.sum(np.abs(np.diff(pl[j:j + 20])) == 1) - 3 * abs(pl[j:j + 20].mean() - 1.9)); n = 20; p = pl[j0:j0 + n]; sc = S.score(x)[j0:j0 + n]
d = ZR("A5_1_Shared_Fetch_Engine_F6", 1560, 810); T = 14
d.zt(20, 8, "Shared-fetch BitSieve: every weight plane is read once and used by K tokens (K = 4 shown)", 20, w=1500, align="left", bold=True)
# ---------------- 1 memory
d.region(20, 60, 440, 640, P_MEM); d.zt(34, 68, "1  DRAM: one tile, stored plane by plane", 15, w=410, align="left", bold=True)
cell, gap, gx = 14, 3, 92
d.zt(34, 104, f"columns {j0} … {j0 + n - 1} of 1 024 (real layer-13 qkv, 4 tokens)", 12, w=410, align="left")
for r, nm in enumerate(("P0", "P1", "R0", "R1")):
    d.zt(40, 126 + r * 30, nm, 14, w=40, align="left", bold=True)
    d.grid(gx, 128 + r * 30, 1, n, cell, gap, lambda _r, c, r=r: P_ORANGE if p[c] > r else "#ffffff", stroke="#7a7a7a")
d.zt(34, 250, "orange = read, white = skipped. A run of neighbours is one burst.", 12, w=410, align="left")
d.ob(40, 282, 400, 62, "Weight = 8 digits of ±1. Any leading planes\nalready give the middle of their interval.", sans=True, size=13)
d.ob(40, 360, 400, 104, "Precision ladder: one threshold (cut c) for all tiers\nbelow bin c: skipped; c … c+2: 2 b; c+3 … c+5: 4 b\nc+6 … c+9: 6 b; from c+10: 8 b", fill=P_ORANGE_L, sans=True, size=13)
d.ob(40, 480, 400, 86, "Bits read per weight, at the quality of today's engine\n2.7 (K = 1), 3.2 (K = 2), 3.5 (K = 4), 3.7 (K = 8)\ntoday: 3.0 for one token", fill=P_ORANGE_L, sans=True, size=13)
d.ob(40, 582, 400, 100, "KL to full precision (3 texts: wiki / code / notes)\ntoday, K = 1, 3.0 b: 0.206 / 0.201 / 0.176\nshared, K = 4, 3.5 b: 0.178 / 0.185 / 0.159\ndense INT4, 4.0 b: 0.498 / 0.356 / 0.361", sans=True, size=13)
# ---------------- 2 engine
d.region(490, 60, 660, 640, P_EXEC); d.zt(504, 68, "2  Engine at the memory (rtl/sf)", 15, w=600, align="left", bold=True)
X = d.stack3d(520, 122, 130, 60, n=4, dx=6, dy=-6, fill="#ffffff", label="x of 4 tokens\n9 b each", back_dashed=False, sans=True, size=13) or None
B = [d.ob(700, 112, 120, 66, "score per column\nΣ over tokens |x|", fill=P_ORANGE_L, sans=True, size=13), d.ob(850, 112, 120, 66, "histogram +\nscan → cut c", fill=P_ORANGE_L, sans=True, size=13), d.ob(1000, 112, 130, 66, "planes per\ncolumn (0 … 4)", fill=P_ORANGE_L, sans=True, size=13)]
d.tl((672, 145), None, B[0], "l", sw=2); d.tl(B[0], "r", B[1], "l", sw=2); d.tl(B[1], "r", B[2], "l", sw=2)
PL = d.ob(1000, 216, 130, 56, "planner: runs\nper plane", sans=True, size=13); d.tl(B[2], "b", PL, "t", sw=2)
RP = d.ob(700, 216, 270, 56, "4 read ports, 256-B bursts\n(existing dispatcher, address units, routers)", sans=True, size=13); d.tl(PL, "l", RP, "r", sw=2)
d.hollow((462, 244), (698, 244), width=18); d.zt(500, 206, "planes, once", 13, w=130, bold=True)
d.ob(700, 304, 270, 38, "weight beat: 64 rows × 2 b", fill="#b5d99c", sans=True, size=13); d.tl((835, 272), None, (835, 304), None, sw=2)
for k in range(4):
    xx = 520 + k * 155; d.region(xx, 384, 140, 200, "#ffffff", sw=1.5); d.zt(xx, 388, f"token {k}", 14, w=140, bold=True)
    d.ob(xx + 10, 414, 120, 46, "64 lanes per port\n±x, ±3x, one add", fill="#f4b6a6", sans=True, size=12); d.ob(xx + 10, 470, 120, 44, "64 sums of 24 b,\n16 rows, 2 banks", fill=P_MEM, sans=True, size=12); d.ob(xx + 10, 524, 120, 46, "scale, add slices\n4 rows / cycle", fill="#b5d99c", sans=True, size=12)
    d.tl((835, 342), None, (xx + 70, 384), None, pts=[(835, 363), (xx + 70, 363)], sw=2)
    d.tl((xx + 70, 584), None, (xx + 70, 612), None, sw=2)
d.ob(520, 612, 605, 34, "y of 4 tokens", fill=P_FRONT, sans=True, size=14)
d.zt(504, 656, "The two-token lanes are smaller than today's one-token lanes (5 514 against 6 882 LUT per port); four tokens need 10 695 [est, Yosys].", 12, w=632, align="left", h=34)
# ---------------- 3 use
d.region(1180, 60, 360, 640, P_FRONT); d.zt(1194, 68, "3  Where the K tokens come from", 15, w=340, align="left", bold=True)
for k, (t, a, b) in enumerate((("Reading the prompt", "4 prompt tokens per pass", "75 → 255 tok/s"), ("Four users or answers at once", "one token of each per pass (3.6 b)", "62 → 163 tok/s in total"), ("One user", "next tokens guessed from text already\nseen, checked in the same pass", "62 → 109 tok/s on average\n(70 free writing … 153 rewriting)"))):
    y = 108 + k * 160; d.ob(1196, y, 328, 146, "", fill="#ffffff"); d.zt(1206, y + 8, t, 15, w=308, bold=True, align="left"); d.zt(1206, y + 32, a, 13, w=308, align="left", h=36); d.zt(1206, y + 78, b, 17, w=308, bold=True, align="left", color="#b0401e", h=52)
d.zt(1194, 594, "Simulated: one DDR4 channel, Qwen3-0.6B, context 512. No Vivado and no board run yet. Average over 16 outputs of 8 prompts.", 12, w=334, align="left", h=60)
for sx in (475, 1165): d.separator(sx, 60, 700)
[d.chip(500 + 190 * i, 712, c, t, 13, w=170) for i, (c, t) in enumerate(((P_ORANGE_L, "new decision logic"), ("#f4b6a6", "arithmetic per token"), (P_MEM, "memory")))]
d.zt(20, 744, f"Figure A5.1 (format F6). Shared-fetch engine. The {n} columns are real: score {', '.join(map(str, sc[:6]))}, …; cut c = {fe['cut']}, {fe['left']} planes left over go to the first columns just below a step. "
     "All tokens of a pass share the column choice, the reads, the routers and the control; only operands, sums, multipliers and output buffers are repeated.", 14, w=1500, align="left", h=50)
o = f"{ROOT}/diagrams/daily/A5_1_Shared_Fetch_Engine_F6.drawio"; d.save(o); print(o, list(p))
