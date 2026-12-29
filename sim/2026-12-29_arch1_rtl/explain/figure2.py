"""Figure A5.2 (format F1): why four tokens cannot share a read with skip-or-read, and how the precision ladder solves it.
Real data: Qwen3-0.6B layer 13 qkv input, 4 consecutive code tokens, 40 of 1 024 columns. Today's rule from model/golden/bitsieve_a3.py."""
import os, sys, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../../.."); sys.path.insert(0, f"{ROOT}/tools/drawio"); sys.path.insert(0, f"{ROOT}/model/golden")
from zref import *; import bitsieve_sf as S, bitsieve_a3 as A3
A = np.load(f"{ROOT}/work/arch1/acts.npz")["13.qkv"][8:12].astype(float); x = np.round(A * 255 / 511).astype(int); x8 = np.round(A * 127 / 511).astype(int)
Nh, Na = A3.budgets(A3.M1, 3.0, .05, 1024); old = np.stack([A3.front_end(v, Nh, Na, A3.M1)["tiers"] for v in x8]); uni = (old > 0).any(0); pl = S.front_end(x, int(3.5 * 1024) // 2)["planes"]
n = 40; j0 = 200; o = old[:, j0:j0 + n]; u = uni[j0:j0 + n]; p = pl[j0:j0 + n]; print("columns per token", (old > 0).sum(1), "union", int(uni.sum()), "planes", [int((pl == k).sum()) for k in range(5)])
SH = ["#ffffff", "#fde3cf", "#f9b98a", "#f0883e", "#b0401e"]; TL = ["#ffffff", "#1b8db6", "#0d4f68"]
d = ZR("A5_2_Why_The_Ladder_F1", 1240, 660); X, cell, gap = 210, 16, 3; W = n * (cell + gap)
d.zt(20, 8, "Four tokens, one weight read: why the precision ladder is needed", 20, w=1200, align="left", bold=True)
def row(y, name, colors, right, bold=False, sub=""):
    d.zt(24, y - 2, name, 15, w=180, align="left", bold=bold); d.grid(X, y, 1, n, cell, gap, lambda _r, c: colors[c], stroke="#7a7a7a"); d.zt(X + W + 14, y - 3, right, 14, w=240, align="left", bold=bold)
def panel(y, h, fill, t): d.region(12, y, 1216, h, fill, sw=1.5); d.zt(24, y + 8, t, 16, w=1190, align="left", bold=True)
panel(48, 200, P_MEM, "1  Today: every token chooses its own columns and reads for itself")
for k in range(4): row(88 + k * 30, f"token {k}", [TL[int(v)] for v in o[k]], f"{int((old[k] > 0).sum())} of 1 024 columns, 3.0 b")
d.zt(24, 218, "Four tokens = four reads = 12.0 bits per weight in total.   Light blue: 4 bits, dark blue: 8 bits, white: skipped.", 14, w=1190, align="left")
panel(262, 124, P_FRONT, "2  Reading the union of all four: almost nothing is left to skip")
row(302, "union", [TL[1] if v else TL[0] for v in u], f"{int(uni.sum()):,} of 1 024 columns".replace(",", " "), True)
d.zt(24, 344, "Skip-or-read loses its advantage as soon as tokens share a read.", 14, w=1190, align="left")
panel(400, 196, P_EXEC, "3  Shared ladder: one choice for all four, with graded precision")
row(440, "bits per column", [SH[int(v)] for v in p], "3.5 b for all four tokens", True)
for k, (c, t) in enumerate(zip(SH, ("skip", "2 bits", "4 bits", "6 bits", "8 bits"))):
    d.box(X + k * 150, 484, 22, 22, "", f"rounded=0;html=1;fillColor={c};strokeColor=#7a7a7a;"); d.zt(X + k * 150 + 30, 485, f"{t} ({int((pl == k).sum())})", 14, w=115, align="left")
d.zt(24, 526, "A column that matters to one token only still gets 2 or 4 bits. Columns with a large total over the four tokens get 6 or 8.\nOne read, 3.5 bits per weight: 3.4 times fewer bits per token than today, at slightly better quality.", 14, w=1190, align="left", h=46)
d.zt(20, 612, f"Figure A5.2 (format F1). Columns {j0} to {j0 + n - 1} of the real input of layer 13 qkv, Qwen3-0.6B, four consecutive tokens of a code text. The counts are for all 1 024 columns.", 14, w=1200, align="left", h=40)
f = f"{ROOT}/diagrams/daily/A5_2_Why_The_Ladder_F1.drawio"; d.save(f)
