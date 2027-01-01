"""Figure R50.1 (format F1, storyboard): a pass with guesses, the weighted score, what it gives. One real pass (qa_text answer, one-word match).
usage (repo root): python3 tools/runs/r50_fig1.py   (data: figdata50.json, charts50.py)"""
import os, sys, json
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")); S = f"{ROOT}/sim/2027-01-01_run50_guess_weights"
sys.path.insert(0, f"{ROOT}/tools/drawio"); from zref import *
z = json.load(open(f"{S}/figdata50.json")); d = ZR("R50_1_Guess_Weights_F1", 1500, 1120); n = 16; L = P_ORANGE
d.zt(20, 8, "Guessed words count less in the shared read, so the read can be smaller", 21, w=1460, align="left", bold=True)
for x, w, t in ((20, 430, "1  A pass: one sure word, three guesses"), (495, 480, "2  One score per column"), (1020, 460, "3  Planes read, same 3.0 bits")):
    d.zt(x, 58, t, 17, w=w, align="left", bold=True); d.ob(x, 88, w, 440, "", sw=1.5)
d.zt(36, 100, "text so far: ... the ships' armament", 15, w=400, align="left")
for k, (t, u, f) in enumerate(zip([z["certain"]] + z["guesses"], ("always used", "used 29 times in 100", "19 in 100", "14 in 100"), ("#b5d99c", "#fff4a3", "#fff4a3", "#fff4a3"))):
    y = 138 + k * 66; d.ob(40, y, 150, 46, t.strip(), fill=f, size=16); d.zt(206, y + 4, u, 15, w=220, align="left"); d.ob(206, y + 28, 200, 9, "", stroke="#9a9a9a"); d.ob(206, y + 28, 200 * (1, .29, .19, .14)[k], 9, "", fill=L, stroke="none")
d.zt(36, 410, "The guess came after the last \"and\" in the text.\nOnly one word matched, so it is often wrong.\nHere the next words were \"radar systems.\"\nand all three guesses are thrown away.", 15, w=406, align="left", h=90)
d.tri((454, 300), (491, 300)); d.tri((979, 300), (1016, 300))
d.zt(511, 100, "size |x| of 16 real columns (layer 13)", 15, w=440, align="left"); mx = max(max(r) for r in z["x"]); gx = 611
for k in range(4):
    y = 128 + k * 42; d.zt(505, y + 8, ["sure word", "guess 1", "guess 2", "guess 3"][k], 14, w=100, align="left")
    for j in range(n):
        v = z["x"][k][j] >> (1 if k else 0); h = 34 * v / mx
        if v: d.ob(gx + j * 21, y + 34 - h, 15, h, "", fill="#8fc267" if k == 0 else "#f5d742", stroke="#7a7a7a")
    d.line((gx - 4, y + 34), (gx + n * 21, y + 34), color="#7a7a7a", dash="1 0", sw=1)
d.zt(511, 304, "guesses after a 1- or 2-word match: half size", 15, w=440, align="left")
d.ob(520, 336, 200, 60, "sum of the four", fill=P_ORANGE_L, size=15); d.ob(760, 336, 190, 60, "one cut for all\ncolumns, as before", size=15); d.tl((720, 366), None, (760, 366), None, sw=1.5)
d.zt(511, 412, "In hardware: one shift per word and column,\n226 LUT more, no extra cycles.\nThe shift changes only the choice of columns.\nAll four words are still computed with their full x.", 15, w=450, align="left", h=96)
for r, (key, t) in enumerate((("old", "plain sum"), ("new", "guesses count half"))):
    y = 112 + r * 170; d.zt(1036, y, t, 15, w=420, align="left", bold=True); q = z[key]
    for p in range(4):
        d.zt(1036, y + 26 + p * 24, ("2 b", "4 b", "6 b", "8 b")[p], 13, w=40, align="left")
        for j in range(n): d.ob(1080 + j * 23, y + 28 + p * 24, 18, 18, "", fill=L if q[j] > 2 * p else "#ffffff", stroke="#9a9a9a")
d.zt(1036, 448, "More bits where the sure word is large, none\nwhere only the guesses were.", 15, w=430, align="left", h=40); d.zt(1036, 494, f"{z['changed']} of 1 024 columns get another precision.", 15, w=430, align="left")
d.ob(20, 550, 1460, 500, "", stroke="#888888"); d.image(30, 580, 1440, 437, f"{S}/R50_2_guess_weights.png")
d.zt(20, 1066, "Figure R50.1 (format F1). Column choice for a pass with guessed words, one real pass of Qwen3-0.6B, and what it gives. Quality measured, speed simulated.", 14, w=1460, align="left")
d.save(f"{ROOT}/diagrams/daily/R50_1_Guess_Weights_F1.drawio")
