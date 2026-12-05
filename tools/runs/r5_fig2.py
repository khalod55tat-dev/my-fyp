"""Figure R5.2 - matrix-grid figure (Zafri Fig 5.1 type): the per-layer x type plan at B = 3.0 b/w under three storage caps
(GPT-2, plans fitted on half H0), each matrix drawn as a row of small squares (one square = 589,824 weights),
coloured by its tier-set option; N1-stored matrices carry a second strip. Right: DDR3 512 MB memory map estimate for Qwen3-0.6B."""
import sys, json; sys.path.insert(0, "/home/claude/day1/tools"); sys.path.insert(0, "/home/claude/day1/model")
from zstyle import *
import os; os.chdir("/home/claude/day1/model")
import r5_holdout as H
D = H.load_all(); S = json.load(open("r5_summary.json"))
d = Z("R5_2_Footprint_Capped_Plans", 1560, 900)
COL = {"S2.0": "#f6d3c8", "S2.5": "#f7a48c", "S3.0": "#f2603d", "S3.5": "#b8401f", "N3.0": "#0d6f8c", "N3.5": "#06465a", "I4": "#888888"}
NAME = {"S2.0": "{4,skip} 2.0", "S2.5": "{4,skip} 2.5", "S3.0": "{4,skip} 3.0", "S3.5": "{4,skip} 3.5", "N3.0": "nested 3.0", "N3.5": "nested 3.5"}
UN = [3, 1, 4, 4]; TN = ["qkv", "o", "fc", "down"]; CELL = 13; GAP = 2
caps = [(4.0, "(a) stored ≤ 4 b/w (INT4 footprint)"), (5.0, "(b) stored ≤ 5 b/w"), (8.0, "(c) no cap (6.9 b/w stored)")]
for p, (cap, title) in enumerate(caps):
    a = D[f"J|layer|h0|B3.0|cap{cap}"]["assign"]; X = 40 + p * 360; Y = 80
    d.zpanel(X, Y, 330, 610, "", color=BLACK)
    d.zt(X, Y + 618, title, 15, w=330)
    # column headers
    cx = X + 60
    for t, u in zip(TN, UN):
        d.zt(cx, Y + 10, t, 13, w=u * (CELL + GAP), bold=True); cx += u * (CELL + GAP) + 12
    for l in range(12):
        yy = Y + 40 + l * 44; d.zt(X + 6, yy + 4, f"L{l}", 12, w=40, align="left")
        cx = X + 60
        for t, u in zip(H.TY, UN):
            o = a[f"{l}.{t}"]
            d.grid(cx, yy, 1, u, CELL, GAP, color=lambda r, c, o=o: COL[o])                       # N0 strip (always stored)
            d.grid(cx, yy + CELL + 3, 1, u, CELL, GAP, color=lambda r, c, o=o: ("#5fb3d3" if o.startswith("N") else "#ececec"))   # N1 strip
            cx += u * (CELL + GAP) + 12
    k = f"3.0|{cap}"; c = S["caps"][k]
    d.zb(X + 10, Y + 572, 310, 30, f"held-out KL {c['heldout']:.3f} · stored {c['store']:.1f} b/w · {c['n_nested']:.0f}/48 nested",
         fill="none", fc=CRIMSON, size=12, stroke=CRIMSON)
# legend
lx = 40; ly = 750
for i, o in enumerate(["S2.0", "S2.5", "S3.0", "S3.5", "N3.0", "N3.5"]):
    d.chip(lx + i * 150, ly, COL[o], NAME[o], 12, w=120)
d.chip(lx, ly + 28, "#5fb3d3", "N1 residual strip stored (+4 b/w)", 12, w=260)
d.chip(lx + 300, ly + 28, "#ececec", "no N1 stored", 12, w=120)
d.zt(lx, ly + 58, "One square = 589,824 weights (qkv = 3, o = 1, fc = 4, down = 4 squares per layer). Fetched budget B = 3.0 b/w in all three panels.",
     12, w=1050, align="left")
d.zt(lx, ly + 82, "Allocator: exact 2-D multiple-choice knapsack — Σ fetched bits ≤ B·N and Σ stored bits ≤ cap·N — on probes from half H0, KL measured on half H1 and vice versa.",
     12, w=1080, align="left", color=MAROON)
d.barrow((1125, 380), (1175, 380), "", width=20)
# memory map (estimate)
d.zpanel(1190, 80, 330, 610, "", color=TEAL)
d.zt(1190, 88, "(d) A7-Lite DDR3 512 MB, Qwen3-0.6B", 14, w=330, bold=True, color=TEAL_D)
d.zt(1190, 110, "(estimate, see caption)", 12, w=330, color="#555555", italic=True)
base = 439.0; L = 440e6          # A3 spec §5: M0 layers + INT8 tied LM head + 1k INT8 KV = 439 MB [est]
scale = 440 / 620.0; top = 150; bot = top + 470
d.zb(1215, bot - 512 * scale, 4, 512 * scale, "", fill=BLACK)
d.zt(1222, bot - 512 * scale - 24, "512 MB", 11, w=60, align="left")
for i, (cap, st) in enumerate([(4.0, 4.0), (5.0, 5.0), (8.0, S["caps"]["3.0|8.0"]["store"])]):
    x = 1260 + i * 85; extra = (st - 4.0) * L / 8 / 1e6; tot = base + extra
    d.zb(x, bot - base * scale, 55, base * scale, "M0 layers\n+ INT8\nLM head\n+ KV\n439", fill=TEAL_D, size=11)
    if extra > 0: d.zb(x, bot - tot * scale, 55, extra * scale, f"N1\n+{extra:.0f}", fill="#5fb3d3", size=11)
    ok = tot <= 512
    d.zt(x - 10, bot - tot * scale - 26, f"{tot:.0f} MB", 12, w=75, bold=True, color=(BLACK if ok else CRIMSON))
    d.zt(x - 10, bot + 6, ["≤ 4", "≤ 5", "none"][i], 12, w=75)
    d.zt(x - 10, bot + 26, ("fits" if tot <= 480 else "tight") if ok else "does not fit", 12, w=75, color=(GREEN if tot <= 480 else ("#b8860b" if ok else CRIMSON)), bold=True)
d.line((1250, bot - 512 * scale), (1510, bot - 512 * scale), color=CRIMSON, dash="6 3", sw=1.5)
d.save("/home/claude/day1/drawio/R5_2_Footprint_Capped_Plans.drawio"); print("ok")
