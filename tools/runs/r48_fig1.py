"""Figure R48.1 (format F1, storyboard): the LM head by word clusters, one real pass (4 tokens of the wiki text).
usage (repo root): python3 tools/runs/r48_fig1.py   (needs work/run48 from sim/2026-12-30_run48_cluster_head)"""
import os, sys, json
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")); S = f"{ROOT}/sim/2026-12-30_run48_cluster_head"; V = f"{ROOT}/work/run48/vec/wiki_k4"
sys.path.insert(0, f"{ROOT}/tools/drawio"); from zref import *
sel = {int(x, 16) for x in open(f"{V}/sel.hex").read().split()}; cyc = json.load(open(f"{S}/speed48.json")); n = len(sel)
d = ZR("R48_1_Word_Cluster_Head_F1", 1500, 1150); L = P_ORANGE
d.zt(20, 8, "LM head by word clusters: ask 594 short questions, then read only the tiles that can win", 21, w=1460, align="left", bold=True)
for x, w, t in ((20, 450, "1  Before running: group the words"), (515, 450, "2  Each pass: score the tiles"), (1010, 470, "3  Read only the chosen tiles")):
    d.zt(x, 58, t, 17, w=w, align="left", bold=True); d.ob(x, 88, w, 470, "", sw=1.5)
d.zt(36, 98, "Words that score alike share a tile of 256 rows.\nReal examples:", 15, w=420, align="left", h=40)
for i, (t, w) in enumerate((("tile 141", "the , . 1 2 of and to in"), ("tile 110", "Pr Ph Ad Sc Bl Fr Mon Reg"), ("tile 476", "their time work said right she"), ("tile 257", "b c d er on re at st def"))):
    d.stack3d(48, 160 + i * 78, 96, 40, n=3, dx=6, dy=-6, label=t, size=14, fill="#ffffff"); d.zt(172, 160 + i * 78, w, 15, w=286, align="left", h=40, italic=True)
d.zt(36, 472, "One probe row per tile, fitted on calibration text\nto predict the tile's best word.", 15, w=420, align="left", h=40)
d.tri((474, 320), (511, 320)); d.tri((969, 320), (1006, 320))
X = d.ob(540, 112, 170, 44, "x of 4 tokens", fill="#fff4a3", size=15); PR = d.ob(540, 200, 170, 60, "594 probe rows\n0.6 MB, 8 bits", size=15); E = d.ob(770, 188, 170, 84, "the same engine\n4 x 256 lanes", fill="#dae8f5", size=15)
d.tl((710, 134), None, (855, 188), None, pts=[(855, 134)], sw=1.5); d.tl(PR, "r", E, "l", sw=1.5)
d.zt(540, 300, "tiles by distance to the best tile of any token", 15, w=410, align="left")
import numpy as np
z = np.load(f"{V}/bins.npy"); H = np.bincount(np.minimum(z, 32), minlength=33)[:32]; cut = int(open(f"{V}/cfg.hex").read().split()[20], 16) + 1; used = max(z[list(sel)]) + 1; m = max(H)
for i, h in enumerate(H): hh = int(112 * h / m); d.ob(548 + i * 12, 440 - hh, 10, max(hh, 1), "", fill=L if i < used else "#ffffff", stroke="#7a7a7a")
d.line((548 + used * 12 - 1, 322), (548 + used * 12 - 1, 446), color="#a0526e", dash="8 4", sw=2)
d.zt(540, 446, f"near", 13, w=80, align="left"); d.zt(860, 446, "far", 13, w=74, align="right"); d.zt(540, 476, f"One cut: here {n} of 594 tiles, at most 256.\nThe list is ready before the engine needs it.", 15, w=410, align="left", h=40)
d.grid(1030, 112, 22, 27, 13, 3, lambda r, c: L if r * 27 + c in sel else "#ffffff", stroke="#9a9a9a")
d.zt(1026, 474, f"{n} tiles at 3 bits per weight, then the best\n512 words per token again at 8 bits", 15, w=440, align="left", h=40)
a, b = cyc["1|shared screen"]["passes"]["4"], cyc["1|clusters"]["passes"]["4"]
d.zt(1026, 522, f"Average pass: {b['head_MB']:.0f} MB instead of {a['head_MB']:.0f} MB", 16, w=440, align="left", bold=True)
d.ob(20, 580, 1460, 500, "", stroke="#888888"); d.image(30, 610, 1440, 440, f"{S}/R48_2_cluster_head.png")
d.zt(20, 1096, "Figure R48.1 (format F1). The word-cluster LM head with one real pass of Qwen3-0.6B, and what it gives. Quality measured, speed simulated.", 14, w=1460, align="left")
d.save(f"{ROOT}/diagrams/daily/R48_1_Word_Cluster_Head_F1.drawio")
