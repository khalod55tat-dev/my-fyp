"""Figure R49.1 (format F1, storyboard): the word-cluster LM head with hints from the text, one real pass (4 tokens of a code text). Replaces R48.1.
usage (repo root): python3 tools/runs/r49_fig1.py   (needs work/run49/vec from gen_real49.py)"""
import os, sys, json, numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")); S = f"{ROOT}/sim/2026-12-31_run49_head_misses"; V = f"{ROOT}/work/run49/vec/code_k4"
sys.path.insert(0, f"{ROOT}/tools/drawio"); from zref import *
z = np.load(f"{V}/bins.npz"); sel, sel0 = set(z["sel"].tolist()), set(z["sel0"].tolist()); add = sel - sel0; n = len(sel); cfg = [int(x, 16) for x in open(f"{V}/cfg.hex").read().split()]; cut = cfg[20] + 1; bon = cfg[21]; cyc = json.load(open(f"{S}/speed49.json"))
d = ZR("R49_1_Text_Hints_Head_F1", 1500, 1150); L, R_ = P_ORANGE, "#1b8db6"
d.zt(20, 8, "LM head by word clusters: the text so far tells which tiles must not be missed", 21, w=1460, align="left", bold=True)
for x, w, t in ((20, 450, "1  Hints from the text (no weight read)"), (515, 450, "2  Score the tiles, hints move closer"), (1010, 470, "3  Read only the chosen tiles")):
    d.zt(x, 58, t, 17, w=w, align="left", bold=True); d.ob(x, 88, w, 470, "", sw=1.5)
d.ob(40, 108, 410, 44, "text so far:  ...  I  don", fill="#fff4a3", size=15)
d.tri((130, 156), (130, 196)); d.tri((350, 156), (350, 196))
d.zt(36, 204, "every word\nof the text", 15, w=190, h=40); d.zt(256, 204, "each word\nof this pass", 15, w=190, h=40)
d.stack3d(60, 268, 140, 62, n=3, dx=6, dy=-6, label="table: word\nto its tile", size=14); d.stack3d(280, 268, 140, 62, n=3, dx=6, dy=-6, label="table: 8 tiles\nthat often follow", size=14)
d.zt(36, 342, "2 bytes", 13, w=190); d.zt(256, 342, "16 bytes, one DRAM beat", 13, w=190)
d.tl((130, 366), None, (130, 396), None, sw=1.5); d.tl((350, 366), None, (350, 396), None, sw=1.5)
d.ob(40, 398, 180, 40, "marked for this text", size=14); d.ob(260, 398, 180, 40, "marked for this pass", size=14)
d.zt(36, 456, "\"don\" marks the tile of \"'t\". The end-of-answer\nword is always marked: the chat prompt has it.\nWithout marks it was missed 34 times in 35.", 15, w=420, align="left", h=60)
d.tri((474, 320), (511, 320)); d.tri((969, 320), (1006, 320))
d.ob(540, 112, 170, 44, "x of 4 tokens", fill="#fff4a3", size=15); PR = d.ob(540, 188, 170, 60, "594 probe rows\n0.6 MB, 8 bits", size=15); E = d.ob(770, 176, 170, 84, "the same engine\n4 x 256 lanes", fill="#dae8f5", size=15)
d.tl((710, 134), None, (855, 176), None, pts=[(855, 134)], sw=1.5); d.tl(PR, "r", E, "l", sw=1.5)
d.zt(540, 284, "tiles by distance to the best tile of any token", 15, w=410, align="left")
b0, b1 = np.minimum(z["b0"], 32), np.minimum(z["b1"], 32); mk = np.zeros(len(b0), bool); mk[z["ft"]] = mk[z["fn"]] = True; a, b = np.bincount(b1[~mk], minlength=33)[:32], np.bincount(b1[mk], minlength=33)[:32]; m = max(a + b)
for i in range(32):
    h1, h2 = 112 * a[i] / m, 112 * b[i] / m
    if a[i]: d.ob(548 + i * 12, 430 - h1, 10, max(h1, 1), "", fill=L if i < cut else "#ffffff", stroke="#7a7a7a")
    if b[i]: d.ob(548 + i * 12, 430 - h1 - h2, 10, max(h2, 1), "", fill=R_, stroke="#7a7a7a")
d.line((548 + cut * 12 - 1, 312), (548 + cut * 12 - 1, 436), color="#a0526e", dash="8 4", sw=2)
d.zt(540, 434, "near", 13, w=80, align="left"); d.zt(860, 434, "far", 13, w=74, align="right")
d.ob(540, 462, 14, 14, "", fill=R_, stroke="#7a7a7a"); d.zt(562, 459, "marked tiles, moved 4 logit units closer", 15, w=390, align="left")
d.zt(540, 490, f"One cut at 10 units: {n} of 594 tiles here,\nat most 256.", 15, w=410, align="left", h=40)
d.grid(1030, 112, 22, 27, 13, 3, lambda r, c: (R_ if r * 27 + c in add else L) if r * 27 + c in sel else "#ffffff", stroke="#9a9a9a")
d.zt(1026, 474, f"{len(sel0)} tiles by score, {len(add)} more by the marks (blue).\n3 bits per weight, then 512 words per token at 8", 15, w=440, align="left", h=40)
p, q = cyc["1|shared screen"]["passes"]["4"], cyc["1|Run 49, q"]["passes"]["4"]
d.zt(1026, 522, f"Average pass: {q['head_MB']:.0f} MB instead of {p['head_MB']:.0f} MB", 16, w=440, align="left", bold=True)
d.ob(20, 580, 1460, 500, "", stroke="#888888"); d.image(30, 610, 1440, 437, f"{S}/R49_2_head_misses.png")
d.zt(20, 1096, "Figure R49.1 (format F1). The word-cluster LM head with hints from the text, one real pass of Qwen3-0.6B, and what it gives. Quality measured, speed simulated.", 14, w=1460, align="left")
d.save(f"{ROOT}/diagrams/daily/R49_1_Text_Hints_Head_F1.drawio")
