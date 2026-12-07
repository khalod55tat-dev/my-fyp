"""S2 v2 (Run 10): the one-token data-movement storyboard redrawn in reference format F1 (Zafri Fig 2.3), KV260 version.
(a) dense INT4 baseline: every weight plane of every matrix crosses the memory wall (4 HP ports, 16 GB/s).
(b) BitSieve N3.0: the front-end reads x once, the hardware scan picks skip / 4-b / 8-b per column, only planned planes cross;
    the Run-10 two-pass LM head: an N3.0 screen of all 151 936 rows, then the top-K rows refined at INT8 from a row-major copy.
(c) embedded real chart: weight bytes and simulated time per token (Run 9 / Run 10 cycle model).
F1 rules: gradient tensor stacks with * and =, teal chassis with orange engine cells in Memory, a Memory-Wall column,
red/green routing lines into a yellow lane circle, navy fat arrows out.
usage (repo root): python3 tools/solid_v2/s2_storyboard_f1.py <chart.png>  -> diagrams/solid_v2/S2v2_Storyboard_KV260_F1.drawio"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio"))
from zref import *
CHART = sys.argv[1]
OUT = os.path.join(ROOT, "diagrams", "solid_v2"); os.makedirs(OUT, exist_ok=True)
d = ZR("S2v2_Storyboard_KV260_F1", 1700, 1290)
d.zt(20, 6, "One decode token on the KV260: what crosses the memory wall (Qwen3-0.6B)", 20, w=1500, align="left", bold=True)
WALL_X = 640

def operands(Y, tiers, title, color):
    """x * W-planes = y, with W drawn as a 4-plane x 24-column grid (column state per tiers: 0 skip, 1 base, 2 refine)"""
    d.tensor(40, Y + 150, 70, 3, "#6b1030", "#c8174e", label="activation x (INT8)")
    d.zt(140, Y + 150, "∗", 30, w=30)
    gx, gy = 190, Y + 70
    d.zt(gx - 10, Y + 40, "weight planes of one matrix (DDR4)", 12, w=280)
    names = ("P0", "P1", "R0", "R1")
    for r, nm in enumerate(names):
        d.zt(gx - 2, gy + r * 26 + 2, nm, 11, w=24, align="left")
        for c, t in enumerate(tiers):
            on = (t >= 1 and r < 2) or (t == 2)
            if on:
                c0, c1 = (("#0d6f8c", "#1b8db6") if r < 2 else ("#a0526e", "#d08aa4"))
                d.box(gx + 26 + c * 10, gy + r * 26, 8, 22, "", f"rounded=0;html=1;fillColor={c0};gradientColor={c1};strokeColor=none;")
            else:
                d.box(gx + 26 + c * 10, gy + r * 26, 8, 22, "", "rounded=0;html=1;fillColor=#ffffff;strokeColor=#c8c8c8;")
    d.zt(gx + 10, gy + 108, title, 11, w=250, color=color, align="left")
    d.zt(gx + 280, Y + 150, "=", 30, w=30)
    return gx, gy

def wall(Y, h, label):
    d.box(WALL_X - 30, Y + 30, 26, h - 60, "", "rounded=0;html=1;fillColor=#c7c7d6;strokeColor=#8a2050;strokeWidth=1;")
    d.box(WALL_X - 52, Y + h - 30, 70, 20, "Memory Wall", f"text;html=1;fontSize=11;fontColor={MAROON};fontStyle=1;align=center;" + F)
    d.zt(WALL_X - 120, Y + 6, label, 11, w=220, color=GREY)

def lane(Y, txt):
    N = d.circ(WALL_X + 60, Y + 160, 92, txt, fill=YELLOW_N, fc="#000000", size=12)
    return N

def steps(x, Y, items, col):
    for k, s in enumerate(items):
        d.circ(x, Y + 40 + k * 44, 26, str(k + 1), fill=col, size=12)
        d.zt(x + 34, Y + 38 + k * 44, s, 12, w=330, align="left", h=34)

# ---------------- (a) dense baseline ----------------
YA = 80
d.zpanel(10, YA, 1680, 360, "(a) Dense INT4 baseline: every weight plane of every matrix crosses the memory wall", color="#000000")
operands(YA, [1] * 24, "all P0 + P1 chunks: 223.6 MB per token for the layers", "#000000")
d.tensor(510, YA + 150, 50, 3, "#1d8c2a", "#7ed37f", label="y")
wall(YA, 360, "4 HP ports · 16 GB/s · DDR4-2400 ×64")
NA = lane(YA, "Σ x·w\nall columns")
d.tl((75, YA + 185), None, NA, "b", pts=[(75, YA + 330), (WALL_X + 106, YA + 330)], color="#c8174e", sw=1.5)
d.tl((455, YA + 170), None, NA, "l", pts=[(455, YA + 206)], color=GREEN, sw=1.5)
d.barrow((WALL_X + 160, YA + 206), (WALL_X + 220, YA + 206), width=18, color=NAVY)
d.zchassis(WALL_X + 240, YA + 40, 230, 290, cpu="PS + PicoRV32", engine="INT4 PE", engine_n=5)
steps(1150, YA + 10, ["VU writes x to the scratchpad",
                      "every plane chunk of all 112 matrices is read (4 HP ports)",
                      "MACs on every column, even when x_j ≈ 0",
                      "LM head: 151 936 rows at INT8 (157 MB) or INT4 (79 MB)",
                      "y / logits back; VU continues"], "#000000")

# ---------------- (b) BitSieve ----------------
YB = 480
tiers = [2, 0, 1, 1, 0, 2, 1, 0, 1, 1, 1, 0, 1, 2, 1, 0, 1, 1, 0, 1, 1, 0, 1, 1]
d.zpanel(10, YB, 1680, 420, "(b) BitSieve N3.0 + two-pass LM head: the activation decides, once per token, which bit-planes cross",
         color=ORANGE, tcolor=ORANGE)
gx, gy = operands(YB, tiers, "only planned planes: 168.6 MB per token (0.75×)", ORANGE)
d.ob(gx + 20, YB + 220, 330, 46, "front-end: |x| → 15-bin histogram → exact budget\nscan → skip / 4-b / 8-b per column", size=11,
     fill="#fde3d8", stroke=ORANGE)
d.tensor(510, YB + 150, 50, 3, "#1d8c2a", "#7ed37f", label="y")
wall(YB, 420, "same 4 HP ports · fewer bytes")
d.ob(40, YB + 290, 520, 110, "", fill="none", stroke=ORANGE, sw=2)
d.zt(50, YB + 294, "LM head, two passes (Run 10)", 12, w=500, color=ORANGE, align="left", bold=True)
d.bmatrix(70, YB + 330, 3, 14, cell=8, gap=2, color="#1b8db6", hi={(0, 3), (1, 9), (2, 12)})
d.zt(225, YB + 334, "pass 1: N3.0 screen of all\n151 936 rows (same tiering)", 11, w=190, align="left", h=34)
d.bmatrix(420, YB + 330, 3, 4, cell=8, gap=2, color="#a0526e")
d.zt(400, YB + 366, "pass 2: top-128 rows\nat INT8 (row copy)", 11, w=160, h=34)
NB = lane(YB, "Σ sel(x)·w\nskip/4-b/8-b")
d.tl((75, YB + 185), None, NB, "b", pts=[(75, YB + 280), (WALL_X + 106, YB + 280)], color="#c8174e", sw=1.5)
d.tl((455, YB + 170), None, NB, "l", pts=[(455, YB + 206)], color=GREEN, sw=1.5)
d.barrow((WALL_X + 160, YB + 206), (WALL_X + 220, YB + 206), width=18, color=NAVY)
d.zchassis(WALL_X + 240, YB + 40, 230, 300, cpu="PS + PicoRV32", engine="BitSieve", engine_n=6)
steps(1150, YB + 10, ["VU writes x; the front-end reads it once",
                      "histogram + exact scan → tier per column",
                      "planner writes the burst list once (Plan RAM)",
                      "4 slices replay it for every tile: only planned chunks cross",
                      "LM head: N3.0 screen → top-128 rows refined at INT8",
                      "lanes select-shift-add; 4 DSPs per slice apply scales",
                      "y / top-K logits back; VU continues"], ORANGE)

# ---------------- (c) chart ----------------
YC = 930
d.zpanel(10, YC, 1680, 350, "(c) Weight bytes and simulated time per token on the KV260 (cycle-level model, Runs 9–10; engine only)", color="#000000")
d.image(120, YC + 30, 1460, 310, CHART)
d.save(os.path.join(OUT, "S2v2_Storyboard_KV260_F1.drawio")); print("ok")
