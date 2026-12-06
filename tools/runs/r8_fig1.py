"""R8.1 (Run 8): golden-vector verification loop, reference format F4 (loop / agent flow, Zafri Fig 3.2).
Long-dashed environment box (vector cases + real Qwen3 data), drawn icons (no logos), State / Reward / Actions loop with thin
lines, triangle-head steps, and before -> after grids of small squares: a REAL scale group of layer-0 q;k;v (128 columns,
token 58 of the Run-8 prompt): |x| log-bin before, tier map (skip / base / refine) after."""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
V = os.path.join(ROOT, "sim", "2026-12-06_run8_golden_vectors", "vectors", "real_L0_qkv_N30")
rd = lambda f, b: [int(l, 16) for l in open(os.path.join(V, f)).read().split("\n")[1:] if l]
x = np.array(rd("x.hex", 8)); x = np.where(x > 127, x - 256, x); tiers = np.array(rd("tiers.hex", 4))
g0 = 1                                                   # group 1 = columns 128-255 (has hi and lo and skip columns)
xs, ts = np.abs(x[g0 * 128:(g0 + 1) * 128]), tiers[g0 * 128:(g0 + 1) * 128]
SV = json.load(open(os.path.join(ROOT, "sim", "2026-12-06_run8_golden_vectors", "vectors_summary.json")))
d = ZR("R8_1_Golden_Vector_Loop_F4", 1500, 760)
d.zt(20, 8, "Golden-vector verification loop for the A3.1 engine (Run 8)", 20, w=1000, align="left", bold=True)
# ---------------- environment (long-dashed) ----------------
d.ob(30, 70, 360, 560, "", fill="none", dashed="10 6", sw=1.5)
d.zt(30, 44, "Vector environment (sim/…/vectors)", 14, w=360, align="left")
for k in range(5): d.ob(60 + k * 12, 110 - k * 8, 46, 120 - k * 14, "", fill="#fbf3b0", stroke="#9a9a9a")
d.zt(165, 82, "Qwen3-0.6B\nreal weights +\nreal activations\n(2 decode tokens)", 12, w=150, h=70, align="left")
d.zt(50, 240, "Cases (9)", 13, w=120, align="left", bold=True)
cases = [("lane_exh", "8 192 rows"), ("fe_suite", "44 cases"), ("syn_m1_d256", "M1"), ("syn_m0_th2_promo", "M0, Θ 2"),
         ("syn_m3_d256", "M3"), ("syn_worst_d512", "width"), ("real_L0_qkv_N30", "2 tiles"), ("real_L13_o_N35", "M1"),
         ("real_L27_down_S25", "M0")]
for k, (c, t) in enumerate(cases):
    d.ob(50, 268 + k * 36, 210, 28, c, size=12, align="left", extra="spacingLeft=6;", fill="#ffffff")
    d.zt(268, 268 + k * 36, t, 11, w=110, h=28, align="left")
d.grid(300, 120, 9, 9, cell=8, gap=1, color=lambda r, c: "#23407a")
d.zt(290, 210, "DRAM image\n(ddr.hex)", 11, w=90, h=30)
d.tri((392, 610), (500, 610), "")
# ---------------- agent / environment loop ----------------
AG = d.ob(600, 130, 64, 64, ""); d.icon_agent(604, 134, 56)
d.zt(540, 198, "Scoreboard\n(golden model bitsieve_a3.py)", 12, w=184, h=34)
EN = d.ob(600, 430, 64, 64, ""); d.icon_maze(604, 434, 56)
d.zt(530, 498, "DUT: front-end → planner → AGU →\nrouter → 64 lanes → scale → reduce", 12, w=210, h=34)
d.zt(530, 534, "(now: SystemVerilog reference model;\nfrom 12 Dec: the RTL)", 11, w=210, h=34, italic=True)
d.tl(EN, "l", AG, "l0", pts=[(510, 462), (510, 149)], sw=1.5)
d.zt(398, 230, "State\nblock outputs\n(hist, scan, tiers,\nplan, AXI, acc, y)", 11, w=105, h=70, align="left")
d.zt(398, 320, "Reward\nmismatch count", 11, w=110, h=34, align="left", bold=True)
d.tl(AG, "r", EN, "r", pts=[(760, 162), (760, 462)], sw=1.5)
d.zt(768, 280, "Actions\ndescriptor, x,\nDDR beats,\nnext case", 11, w=110, h=70, align="left")
d.tri((770, 380), (848, 380), "")
# ---------------- before -> after grids (real group) ----------------
shade = ["#ffffff", "#dce6f2", "#9cb6d8", "#5a7fb5", "#23407a"]
bn = np.array([0 if v == 0 else int(np.floor(np.log2(v))) for v in xs]); lv = np.clip((bn + 1) // 2, 0, 4)
d.zt(860, 90, "Before: |x| of one real scale group\n(layer 0 q;k;v, columns 128–255)", 12, w=280, h=34, align="left")
d.grid(870, 140, 8, 16, cell=14, gap=2, color=lambda r, c: shade[lv[r * 16 + c]], stroke="#bbbbbb")
for k, t in enumerate(("0", "1–3", "4–15", "16–63", "≥ 64")):
    d.ob(870 + k * 52, 280, 14, 14, "", fill=shade[k], stroke="#bbbbbb"); d.zt(886 + k * 52, 276, t, 10, w=36, align="left")
d.tri((1010, 310), (1010, 370), "")
tcol = {0: "#ffffff", 1: "#9cc3e6", 2: ORANGE}
d.zt(860, 380, "After: tier map from the front-end\n(N3.0: N_hi 37, N_any 731 of 1024)", 12, w=280, h=34, align="left")
d.grid(870, 430, 8, 16, cell=14, gap=2, color=lambda r, c: tcol[int(ts[r * 16 + c])], stroke="#bbbbbb")
for k, (c, t) in enumerate(((tcol[0], "skip"), (tcol[1], "base 4 b (N0)"), (tcol[2], "refine 8 b (N0+N1)"))):
    d.ob(870, 570 + k * 22, 14, 14, "", fill=c, stroke="#bbbbbb"); d.zt(890, 566 + k * 22, t, 11, w=150, align="left")
nh, nl = int((ts == 2).sum()), int((ts == 1).sum())
d.zt(1050, 566, f"this group: {nh} refine, {nl} base,\n{128 - nh - nl} skip", 11, w=200, h=34, align="left")
# ---------------- result panel ----------------
d.ob(1150, 90, 320, 330, "", fill="#ffffff", stroke="#000000")
d.zt(1160, 96, "Reward after Run 8", 14, w=300, align="left", bold=True)
rows = [("Lane table", "8 192 / 0 mismatches"), ("Front-end suite", "44 cases / 0"), ("Engine, synthetic ×4", "0 mismatches"),
        ("Engine, real ×3", "0 mismatches"), ("Negative control", "1 flipped bit → FAIL"),
        ("Full-model replay", "896 runs, 91 M beats"), ("", "bit-exact vs int GEMV")]
for k, (a, b) in enumerate(rows):
    d.zt(1160, 130 + k * 38, a, 12, w=140, align="left"); d.zt(1300, 130 + k * 38, b, 12, w=165, align="left", bold=(k < 5))
d.zt(20, 690, "Figure R8.1 (format F4). The SystemVerilog testbench (agent) drives each vector case into the DUT (maze) and scores every block output "
     "against the golden model; the reward is the mismatch count. Right: the front-end turns a real activation group into a budget-exact tier map. "
     "Icarus Verilog 12 now; the RTL replaces the reference model from 12 Dec.", 12, w=1460, align="left", h=50)
out = os.path.join(ROOT, "diagrams", "daily"); d.save(os.path.join(out, "R8_1_Golden_Vector_Loop_F4.drawio")); print("ok", nh, nl)
