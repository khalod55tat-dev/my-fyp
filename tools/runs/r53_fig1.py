"""Figure R53.1 (format F6): one engine, two kinds of read list (column choice or dense 4 bits), and where each one is faster at equal quality.
usage (repo root): python3 tools/runs/r53_fig1.py   (data: gain53.json, charts53.py)"""
import os, sys, json
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")); S = f"{ROOT}/sim/2027-01-02_run53_shared_int4"; sys.path.insert(0, f"{ROOT}/tools/drawio"); from zref import *
G = json.load(open(f"{S}/gain53.json")); d = ZR("R53_1_Steered_Or_Dense_F6", 1500, 1080); GR = "#b5d99c"
d.zt(20, 8, "One engine, two ways to read: choose the columns, or read all of them at 4 bits", 21, w=1460, align="left", bold=True)
d.region(20, 56, 330, 420, P_MEM); d.zt(34, 64, "1  Memory", 17, w=300, align="left", bold=True)
bits = [3, 1, 2, 0, 1, 4, 1, 2, 0, 1, 2, 1]
d.zt(34, 98, "column choice: planes per column differ", 14, w=300, align="left")
for p in range(4):
    for j in range(12): d.ob(50 + j * 23, 124 + p * 23, 19, 19, "", fill=P_ORANGE if bits[j] > p else "#ffffff", stroke="#9a9a9a")
d.zt(34, 232, "dense: two planes of every column", 14, w=300, align="left")
for p in range(4):
    for j in range(12): d.ob(50 + j * 23, 258 + p * 23, 19, 19, "", fill="#8fc267" if p < 2 else "#ffffff", stroke="#9a9a9a")
d.zt(34, 366, "Same layout and scales.\nThe weight codes are tuned for each way.\nDense reads are long bursts, 32 kB each.", 14, w=306, align="left", h=70)
d.region(376, 56, 620, 420, P_EXEC); d.zt(390, 64, "2  Engine (rtl/sf), setting per matrix", 17, w=590, align="left", bold=True)
x = d.ob(396, 108, 110, 150, "x of up to\n4 words", size=15, sans=True)
a = d.ob(546, 108, 250, 66, "score, histogram, cut,\nplanner", fill=P_ORANGE_L, size=15, sans=True); b = d.ob(546, 192, 250, 66, "counter: same list for\nevery group (new)", fill=GR, size=15, sans=True)
p = d.ob(846, 108, 130, 150, "4 read\nports", size=15, sans=True)
for y in (141, 225): d.tl((506, y), None, (546, y), None, sw=1.6); d.tl((796, y), None, (846, y), None, sw=1.6)
l = d.ob(546, 306, 430, 50, "lanes for 4 words, sums, scales", size=15, sans=True); d.tl((911, 258), None, (911, 306), None, sw=1.6)
d.ob(396, 306, 110, 50, "y of each\nword", size=14, sans=True); d.tl((546, 331), None, (506, 331), None, sw=1.6)
d.zt(390, 378, "First read: after all of x and the scan (choice),\nor after the first 128 columns of x (dense).\nAll shared blocks stay as they are.", 15, w=590, align="left", h=70)
d.region(1022, 56, 458, 420, P_FRONT); d.zt(1036, 64, "3  Which one for what (one channel)", 17, w=430, align="left", bold=True)
for k, (u, t) in enumerate((("one word per pass", "one word per pass"), ("one user, guesses", "one user, guessed words"), ("two words", "two words"), ("four words, prompt", "reading a prompt"), ("four users", "four users"))):
    g = G[f"1|{u}"]; c = g["gain"] > .05; d.ob(1038, 104 + k * 52, 190, 44, t, size=15, sans=True); d.ob(1236, 104 + k * 52, 228, 44, f"{'choose columns' if c else 'about equal'}  {100 * g['gain']:+.0f} %", fill=P_ORANGE_L if c else "#ffffff", size=15, sans=True)
d.zt(1036, 372, "With 8 units the memory is faster, so the\nshort reads of the column choice cost more:\ndense is 2 to 6 % faster in every use.", 15, w=430, align="left", h=70)
d.ob(20, 498, 1460, 524, "", stroke="#888888"); d.image(40, 506, 1420, 505, f"{S}/R53_2_steered_or_dense.png")
d.zt(20, 1036, "Figure R53.1 (format F6). Column choice against a dense 4-bit read on the same engine, Qwen3-0.6B, both with tuned codes. Quality measured, speed simulated.", 14, w=1460, align="left")
d.save(f"{ROOT}/diagrams/daily/R53_1_Steered_Or_Dense_F6.drawio")
