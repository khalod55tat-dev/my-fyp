"""Figure R51.1 (format F3, layer stack + plot): bits per layer while the prompt is read, and what a late layer still does.
usage (repo root): python3 tools/runs/r51_fig1.py   (data: speed51.json, charts51.py)"""
import os, sys, json
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../..")); S = f"{ROOT}/sim/2027-01-01_run51_prompt_budget"; sys.path.insert(0, f"{ROOT}/tools/drawio"); from zref import *
d = ZR("R51_1_Prompt_Pass_F3", 1500, 1170); B = [4.6 - 2.4 * l / 27 for l in range(28)]; mb = json.load(open(f"{S}/speed51.json")); old, new = mb["1|b34"]["MB_by_layer"], mb["1|k21q"]["MB_by_layer"]
d.zt(20, 8, "Reading the prompt: more bits in the early layers, and late layers only store K and V", 21, w=1460, align="left", bold=True)
d.zt(20, 54, "1  Weights read per layer, for 4 prompt words", 17, w=620, align="left", bold=True); d.ob(20, 84, 640, 486, "", sw=1.5)
d.zt(36, 92, "layer", 13, w=50, align="left"); d.zt(100, 92, "MB read (grey line: 3.4 bits in every layer)", 13, w=400, align="left"); d.zt(560, 92, "bits", 13, w=60, align="left"); m = max(new + old)
for l in range(28):
    y = 114 + 16 * l; t = l / 27; c = "#%02x%02x%02x" % tuple(int(a + (b - a) * t) for a, b in zip((0xc8, 0x17, 0x4e), (0xfb, 0xd5, 0xdf))); d.ob(100, y, 440 * new[l] / m, 12, "", fill=c, stroke="#7a7a7a", sw=.8); x = 100 + 440 * old[l] / m; d.line((x, y - 2), (x, y + 14), color="#555555", dash="1 0", sw=2)
    if l % 3 == 0 or l == 27: d.zt(40, y - 5, str(l), 12, w=40, align="left"); d.zt(560, y - 5, f"{B[l]:.1f}", 12, w=60, align="left")
d.zt(440, 484, "layers 21 to 27:\nK and V only", 14, w=116, align="left")
d.tri((664, 320), (706, 320))
d.zt(712, 54, "2  What a prompt word does in a late layer", 17, w=760, align="left", bold=True); d.ob(712, 84, 768, 486, "", sw=1.5)
def row(y, items, title, note):
    d.zt(730, y, title, 15, w=720, align="left", bold=True); x = 730
    for i, (t, w, f) in enumerate(items):
        d.ob(x, y + 34, w, 58, t, fill=f, size=14)
        if i < len(items) - 1: d.tl((x + w, y + 63), None, (x + w + 22, y + 63), None, sw=1.4)
        x += w + 22
    d.zt(730, y + 104, note, 14, w=730, align="left", h=46)
row(100, (("q, k, v\n4 096 rows", 130, P_ORANGE_L), ("attention", 100, "#ffffff"), ("o\n1 024 rows", 110, P_ORANGE_L), ("gate, up\n6 144 rows", 130, P_ORANGE_L), ("down\n1 024 rows", 120, P_ORANGE_L)), "Before: everything", "Only K and V are used later, by the words of the answer.\nThe rest feeds the next layer.")
row(262, (("state of layer 21", 150, "#ffffff"), ("small map\n1 024 rows", 130, "#b5d99c"), ("k, v only\n2 048 rows", 130, P_ORANGE_L), ("KV cache", 110, "#ffffff")), "New, layers 22 to 27", "The map guesses the layer's input from the state that enters layer 21.\nIt is fitted once, offline, and stored like a weight matrix.")
d.zt(730, 430, "No new hardware: the budget is a register, K and V rows are the\nsame image with another start address, the map is one more matrix.\nThe first 4 words of the prompt run every layer at 3.4 bits or more.\nThe answer itself always runs every layer. Its first word gets 4.6 bits.", 14, w=730, align="left", h=110)
d.ob(20, 590, 1460, 500, "", stroke="#888888"); d.image(30, 610, 1440, 455, f"{S}/R51_2_prompt_budget.png")
d.zt(20, 1104, "Figure R51.1 (format F3). Prompt reading on the shared-fetch engine, Qwen3-0.6B, 4 words per pass. Quality measured, bytes and speed simulated.", 14, w=1460, align="left")
d.save(f"{ROOT}/diagrams/daily/R51_1_Prompt_Pass_F3.drawio")
