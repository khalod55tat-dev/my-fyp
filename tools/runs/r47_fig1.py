"""Figure R47.1 (format F4, loop): how the read-aware codes are made, with real numbers of one weight column (Qwen3-0.6B layer 13 qkv).
usage (repo root): python3 tools/runs/r47_fig1.py   (needs work/run47 from sim/2026-12-29_run47_column_order)"""
import os, sys, json, numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")); S = f"{ROOT}/sim/2026-12-29_run47_column_order"
sys.path.insert(0, f"{ROOT}/tools/drawio"); from zref import *
m = np.load(f"{ROOT}/work/run47/readmix.npz")["13.qkv|4"]; pl = np.load(f"{ROOT}/work/run47/heat.npz")["pl.13.qkv"]
j0 = 40; n = 12; sh = m[:, j0:j0 + n] / m[:, j0:j0 + n].sum(0); P = json.load(open(f"{S}/readcode.json")); V = np.array([P[k] for k in P]); G = np.exp(np.log(V).mean((0, 2))); A = json.load(open(f"{S}/summary.json"))
d = ZR("R47_1_Read_Aware_Codes_F4", 1500, 1130); W = "#ffffff"
d.zt(20, 8, "Read-aware weight codes: round each weight for the way it will really be read", 21, w=1460, align="left", bold=True)
d.ob(20, 90, 470, 430, "", fill="none", dashed="10 6", sw=1.5); d.zt(34, 60, "1  Watch the reads (offline, calibration text)", 16, w=450, align="left", bold=True)
d.ob(40, 110, 430, 44, "26 000 tokens of wiki text and code through the model", size=14); d.ob(40, 176, 430, 44, "the engine's own choice rule, 4 tokens per read", size=14); d.tl((255, 154), None, (255, 176), None, sw=1.5); d.tl((255, 220), None, (255, 246), None, sw=1.5)
d.zt(40, 250, f"share of a column's input energy that arrives at each precision\n(layer 13 qkv, columns {j0} … {j0 + n - 1}; darker = more)", 13, w=430, align="left", h=36)
def shade(v): t = min(1, max(0, v)); c = [int(255 + (b - 255) * t) for b in (242, 96, 61)]; return "#%02x%02x%02x" % tuple(c)
for p in range(4): d.zt(40, 302 + p * 34, f"{2 * p + 2} b", 14, w=36, align="left"); d.grid(82, 300 + p * 34, 1, n, 28, 4, lambda r, c, p=p: shade(sh[p, c]), stroke="#7a7a7a")
d.zt(40, 446, "Every column gets its own mix. Step 2 uses it.", 14, w=430, align="left", h=40)
d.tri((494, 330), (536, 330), "")
d.zt(560, 60, "2  Round one column after the other", 16, w=400, align="left", bold=True)
AG = d.ob(700, 120, 84, 84, ""); d.icon_agent(706, 126, 72); MZ = d.ob(700, 370, 84, 84, ""); d.icon_maze(706, 376, 72)
d.zt(640, 208, "round column j", 14, w=204); d.zt(620, 460, "the columns not rounded yet", 14, w=244)
d.tl(MZ, "l", AG, "l", pts=[(640, 412), (640, 162)], sw=1.5); d.tl(AG, "r", MZ, "r", pts=[(844, 162), (844, 412)], sw=1.5)
d.zt(546, 262, "next\ncolumn", 14, w=88, h=40); d.zt(852, 236, "mean error of\ncolumn j over\nits read mix;\nthe others\nshift to\ncancel it", 14, w=120, h=110, align="left")
d.zt(560, 492, "The method is GPTQ; what we add is the read mix.", 14, w=420, align="left")
d.tri((976, 330), (1018, 330), "")
d.ob(1030, 90, 450, 430, "", sw=1.5); d.zt(1030, 60, "3  Same engine, better numbers in DRAM", 16, w=450, align="left", bold=True)
d.zt(1046, 104, "error of a matrix output, text not used in step 1\n(mean of all 112 matrices, bar length to scale)", 13, w=420, align="left", h=36)
for i, (t, v, c) in enumerate((("A5 codes", G[0], "#cfe3f1"), ("+ read-aware scales", G[1], P_ORANGE_L), ("+ read-aware codes", G[2], P_ORANGE))): y = 152 + i * 50; d.zt(1046, y + 6, t, 14, w=140, align="left"); d.ob(1190, y, int(200 * v / G[0]), 32, "", fill=c); d.zt(1196 + int(200 * v / G[0]), y + 6, "100 %" if i == 0 else f"{100 * v / G[0]:.0f} %", 14, w=60, align="left")
d.ob(1046, 318, 418, 84, f"KL to full precision at 3.5 b, 13 windows\nA5 codes: {A['raw']:.3f}\nread-aware codes: {A['code']:.3f} (at 3.4 b: {A['code34']:.3f})", fill=P_ORANGE_L, size=15)
d.ob(1046, 420, 418, 84, "Hardware: no change. Same planes, same scale\nformat, same column choice.\n6 real matrices bit-exact in the RTL.", size=15)
d.ob(20, 550, 1460, 510, "", stroke="#888888"); d.image(30, 580, 1440, 440, f"{S}/R47_2_order_and_codes.png")
d.zt(20, 1078, "Figure R47.1 (format F4). Making the read-aware codes, and what they and the dropped column order give. Measured on Qwen3-0.6B; speeds simulated.", 14, w=1460, align="left")
d.save(f"{ROOT}/diagrams/daily/R47_1_Read_Aware_Codes_F4.drawio")
