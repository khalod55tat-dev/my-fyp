"""R26.1 (Run 26, format F1 storyboard): the end of a matrix on the 4 replay slices, plan order vs largest unit first.
Real unit sizes of Qwen3-0.6B layer-13 o (N3.0, 16 scale-group units, one 1024-row tile); embedded: R26.3 slice timelines
(unit-level model) and R26.2 RTL results.  usage (repo root): python3 tools/runs/r26_fig1.py"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); SIM = os.path.join(ROOT, "sim", "2026-12-16_run26_matrix_tail")
sys.path.insert(0, SIM)
from zref import *
import tailmodel as T, json
m = T.load("en.13.o.t1.N3.0"); ub = [int(b) for b in m["ub"]]
A = json.load(open(os.path.join(SIM, "analysis.json")))
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
d = ZR("R26_1_Matrix_Tail_Dispatch_F1", 1720, 1180)
d.zt(20, 6, "Run 26 · The end of a matrix: which slice waits? Plan order vs largest unit first (KV260 engine, 4 replay slices)", 20, w=1650, align="left", bold=True)

def units_row(Y, order, title, col):
    d.tensor(40, Y + 150, 62, 3, "#6b1030", "#c8174e", label="x (INT8, 2048)")
    d.zt(118, Y + 140, "∗", 30, w=30)
    gx, base = 160, Y + 190; mx = max(ub)
    d.zt(gx - 6, Y + 38, title, 13, w=360, color=col, align="left", bold=True)
    for k, u in enumerate(order):
        h = 8 + int(110 * ub[u] / mx)
        last = k >= len(order) - 4
        c0, c1 = (("#a0526e", "#d08aa4") if last else ("#0d6f8c", "#1b8db6"))
        d.box(gx + k * 22, base - h, 18, h, "", f"rounded=0;html=1;fillColor={c0};gradientColor={c1};strokeColor=#000000;strokeWidth=0.5;")
        d.zt(gx + k * 22 - 3, base + 2, str(u), 9, w=24)
    d.zt(gx - 6, base + 18, "units in grant order (bar = beats of one scale group; maroon = last four)", 10, w=380, align="left", color=GREY)
    d.zt(gx + 360, Y + 140, "=", 30, w=30)
    d.tensor(gx + 410, Y + 150, 50, 2, "#1d8c2a", "#7ed37f", label="partial y × 4")
    return base

# panel (a) plan order
d.zpanel(20, 50, 700, 280, "(a) Runs 20–25: units in plan order (ORD 0)", color=GREY, tsize=13)
units_row(60, list(range(len(ub))), "plan order 0, 1, 2 … 15", ORANGE)
# panel (b) largest first
srt = sorted(range(len(ub)), key=lambda k: (-ub[k], k))
pd_units = 4   # the first grants go out before the plan is complete (overlap kept)
order_b = list(range(pd_units)) + [u for u in srt if u >= pd_units]
d.zpanel(20, 350, 700, 300, "(b) Run 26: largest unit first once the plan is complete (ORD 1)", color=TEAL_D, tsize=13)
units_row(370, order_b, "first grants in plan order, then largest → smallest", TEAL_D)
# dispatcher + slices (chassis look)
d.zchassis(760, 60, 260, 300, cpu="Planner", engine="slice", engine_n=4, cache="Plan RAM", bus="4 × AXI HP")
DS = d.ob(760, 400, 260, 150, "", fill=P_EXEC, rounded=1, sw=1.2)
d.zt(770, 404, "Dispatcher, ORD 1 (bs_dispatch)", 12, w=240, bold=True)
d.zt(770, 428, "• Σ beats per unit from the snooped Plan RAM words (SC 64, N0/N1 32 per column)\n• taken mask per tile\n• serial scanner: largest untaken unit, ≤ nu + 1 cycles after a grant (hidden by the look-ahead claim)", 10, w=245, align="left", h=110)
d.barrow((890, 395), (890, 365), width=14, color=NAVY)
d.tl((720, 480), None, DS, "l", label="", color=GREEN, sw=1.5)
N = d.circ(1060, 230, 92, "4 slices\nwork until\nthe last unit", fill=YELLOW_N, fc="#000000", size=11)
d.barrow((1020, 230), (1058, 230), width=12, color=NAVY)
# embedded timeline + chart
d.ob(1170, 50, 530, 330, "", fill="#ffffff", stroke=GREY)
d.image(1175, 55, 520, 318, os.path.join(SIM, "R26_3_slice_timeline.png"))
d.zt(1170, 384, "R26.3 slice timelines, layer-13 o N3.0 (unit model; maroon line = last unit ends)", 11, w=530, color=GREY)
d.tri((1110, 180), (1168, 150), label="Measure →", size=12)
d.ob(20, 680, 1680, 470, "", fill="#ffffff", stroke=GREY)
d.image(140, 690, 1440, 451, os.path.join(SIM, "R26_2_dispatch_order.png"))
bo = A["by_group"]
txt = "RTL [sim]: o {:+.1f} %, down {:+.1f} %, qkv {:+.1f} %, gate;up {:+.1f} % cycles; imbalance {:.2f} → {:.2f} % of slice-cycles".format(
    100 * bo["o"]["d_mean"], 100 * bo["down"]["d_mean"], 100 * bo["qkv"]["d_mean"], 100 * bo["gate;up"]["d_mean"], 100 * A["overall"]["imb0"], 100 * A["overall"]["imb1"])
d.zt(760, 580, txt, 12, w=930, align="left", color=MAROON, bold=True)
d.zt(760, 610, "F1 rules: tensor stacks with ∗ and =, gradient unit bars, teal chassis with engine cells, yellow lane circle, navy fat arrows, Measure → triangle line.", 10, w=930, align="left", color=GREY)
d.save(os.path.join(OUT, "R26_1_Matrix_Tail_Dispatch_F1.drawio")); print("ok")
