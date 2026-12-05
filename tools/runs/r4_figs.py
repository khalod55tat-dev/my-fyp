"""Run 4 Zafri-style figures.
R4.1 layer stack + plot: (a) GPT-2 block stack, (b) measured layer x type sensitivity grid, (c) allocated bits per matrix.
R4.2 loop / agent flow: offline budget allocator -> per-matrix descriptors -> BitSieve budget scan."""
import sys, json, math
sys.path.insert(0, "/home/claude/day1/tools")
from zstyle import *
R = json.load(open("/home/claude/day1/model/results_run4.json"))
TY = ["qkv", "o", "fc", "down"]; FULL = {"qkv": "attn.c_attn", "o": "attn.c_proj", "fc": "mlp.c_fc", "down": "mlp.c_proj"}
UNITS = {"qkv": 3, "o": 1, "fc": 4, "down": 4}
BAL = float(sys.argv[1]) if len(sys.argv) > 1 else 3.0
CL = R.get(f"C+|layer|B{BAL}", R[f"C|layer|B{BAL}"]); ALLOC = CL["assign"]
# bit-width colour bar (6+ shades, light -> dark); nested options use orange-red family
SH = {"S1.5": "#d6ecf4", "S2.0": "#a9d6e8", "S2.5": "#6fbad8", "S3.0": "#1b8db6", "S3.5": "#0d6f8c", "I4": "#08485c",
      "N3.0": "#fbe0d6", "N3.5": "#f9c9b9", "N4.0": "#f7a48c", "N5.0": "#f2603d", "N6.0": "#c8174e", "I8": "#6b1030"}
LIGHT = {"S1.5", "S2.0", "N3.0", "N3.5"}
def lab(o): return {"I4": "4", "I8": "8"}.get(o, o[1:]) + ("n" if o[0] == "N" else "")
def stack(z, x, y, colour_fn, text_fn, unit=19, h=30, gap=9, depth_grad=True, label_left=True):
    """12 layer bars, L0 at the bottom; each bar = 4 sub-blocks with width ~ params"""
    tops = {}
    for l in range(12):
        yy = y + (11 - l) * (h + gap); xx = x
        if label_left: z.zt(x - 40, yy + 5, f"L{l}", 12, w=32, align="right")
        for t in TY:
            w = UNITS[t] * unit; f = colour_fn(l, t)
            z.zb(xx, yy, w - 2, h, text_fn(l, t), fill=f, fc="#000000" if f in ("#d6ecf4", "#a9d6e8", "#f9c9b9", "#fbe0d6", "#ffffff", "#f6d3c8") else "#ffffff", size=10)
            xx += w
        tops[l] = yy
    return tops
def heat(v, lo, hi):
    a = (math.log(max(v, lo)) - math.log(lo)) / (math.log(hi) - math.log(lo)); a = min(max(a, 0), 1)
    ramp = ["#ffffff", "#f6d3c8", "#f7a48c", "#f2603d", "#c8174e", "#6b1030"]
    return ramp[min(int(a * 5.999), 5)]
def fig1():
    z = Z("R4_1_Layer_Stack_Sensitivity", 1340, 760)
    z.zt(0, 8, f"Per-matrix byte budgets on GPT-2 124M (real weights; simulated datapath)", 18, w=1340, bold=True)
    # (a) model stack, depth gradient
    grad = ["#c9e6f0", "#b4dcea", "#9fd2e4", "#8ac8de", "#75bed8", "#60b4d2", "#4baacc", "#36a0c6", "#2196c0", "#1b8db6", "#147ea3", "#0d6f8c"]
    z.zpanel(60, 80, 300, 560, "(a) GPT-2 blocks: 4 matrix types per block", color=TEAL_D, tsize=14)
    for k, t in enumerate(TY):
        off = sum(UNITS[s] for s in TY[:k]) * 19
        z.zt(100 + off, 92, t, 12, w=UNITS[t] * 19 - 2, color=TEAL_D, bold=True)
    tops = stack(z, 100, 120, lambda l, t: grad[l], lambda l, t: "", unit=19)
    for l in range(11):   # residual arcs on the right
        z.box(332, tops[l + 1] + 15, 16, 39, "", f"shape=partialRectangle;left=0;html=1;fillColor=none;strokeColor={TEAL};strokeWidth=1.5;")
    z.zt(296, 600, "⊕ residual", 11, w=70, color=TEAL)
    z.zt(80, 645, "bytes ∝ block width:  qkv 3 · o 1 · fc 4 · down 4", 12, w=270, color="#333333", italic=True)
    z.barrow((372, 360), (452, 360), "", width=26)
    z.zt(366, 318, "Measure", 14, w=90, bold=True); z.zt(366, 384, "48 probes", 12, w=90, italic=True)
    # (b) heat grid of measured sensitivities
    H = {(l, t): R[f"B|{l}|{t}|S2.0"]["kl"] for l in range(12) for t in TY}
    lo, hi = min(H.values()), max(H.values())
    z.zpanel(470, 80, 330, 560, "(b) measured s(l,t): KL, one matrix at {4,skip} B = 2", color=CRIMSON, tsize=14)
    for k, t in enumerate(TY): z.zt(530 + k * 62, 92, t, 12, w=58, color=CRIMSON, bold=True)
    for l in range(12):
        yy = 120 + (11 - l) * 39; z.zt(488, yy + 5, f"L{l}", 12, w=34, align="right")
        for k, t in enumerate(TY):
            f = heat(H[(l, t)], lo, hi)
            z.zb(530 + k * 62, yy, 58, 30, f"{H[(l, t)]:.3f}", fill=f, fc="#000000" if f in ("#ffffff", "#f6d3c8", "#f7a48c") else "#ffffff", size=10,
                 stroke="#cccccc" if f == "#ffffff" else "none")
    ramp = ["#ffffff", "#f6d3c8", "#f7a48c", "#f2603d", "#c8174e", "#6b1030"]
    for k, f in enumerate(ramp): z.zb(540 + k * 36, 600, 36, 14, "", fill=f, stroke="#cccccc")
    z.zt(470, 616, f"{lo:.4f}  (log scale)  {hi:.3f}", 11, w=330)
    z.barrow((812, 360), (892, 360), "", width=26)
    z.zt(800, 318, "Allocate", 14, w=100, bold=True); z.zt(796, 384, "exact DP", 12, w=100, italic=True)
    # (c) allocation
    m = CL; u = min([R[k] for k in (f"U|S{BAL}", f"U|N{BAL}") if k in R], key=lambda v: v["kl"])
    z.zpanel(910, 80, 330, 560, f"(c) allocated option per matrix at B = {BAL} b", color=ORANGE, tsize=14)
    for k, t in enumerate(TY):
        off = sum(UNITS[s] for s in TY[:k]) * 19
        z.zt(970 + off, 92, t, 12, w=UNITS[t] * 19 - 2, color=ORANGE, bold=True)
    stack(z, 970, 120, lambda l, t: SH[ALLOC[f"{l}.{FULL[t]}"]], lambda l, t: lab(ALLOC[f"{l}.{FULL[t]}"]), unit=19)
    # bit-width colour bar legend
    z.zt(60, 672, "bit-width colour bar:", 12, w=130, align="left", bold=True)
    xx = 190
    for o in ["S1.5", "S2.0", "S2.5", "S3.0", "S3.5", "I4", "N3.0", "N3.5", "N4.0", "N5.0", "N6.0", "I8"]:
        z.zb(xx, 670, 44, 20, lab(o), fill=SH[o], fc="#000000" if o in LIGHT else "#ffffff", size=11); xx += 46
    z.zt(190, 692, "{4,skip} at B (teal)  ·  INT4  ·  nested {8,4,skip} at B (\"n\", orange-red)  ·  INT8", 11, w=600, align="left", italic=True)
    # worked numbers box
    z.zpanel(800, 662, 440, 60, "", color=CRIMSON, dash="", sw=1.5)
    z.zt(810, 666, f"B = {BAL} b/weight (same bytes):", 12, w=420, align="left", bold=True)
    z.zt(810, 688, f"best uniform KL {u['kl']:.3f}  →  per-matrix KL {m['kl']:.3f}   ({u['kl']/m['kl']:.2f}× lower, measured)", 12, w=430, align="left", color=CRIMSON)
    z.zt(0, 730, f"Figure R4.1  Layer stack + plot: (a) the 48 weight matrices, (b) how sensitive each one is (measured), (c) the bytes the allocator gives each one at B = {BAL} b.", 13, w=1340)
    z.save("/home/claude/day1/drawio/R4_1_Layer_Stack_Sensitivity.drawio")
def fig2():
    z = Z("R4_2_Budget_Allocator_Loop", 1340, 700)
    z.zt(0, 8, "Offline budget allocator → per-matrix descriptors → BitSieve budget scan", 18, w=1340, bold=True)
    # environment
    z.zpanel(40, 70, 330, 470, "Environment (offline calibration)", color=TEAL_D, dash="10 6", tpos="inside", tsize=14)
    z.zb(70, 110, 120, 34, "calibration text", fill=GREY, size=12)
    z.zt(70, 146, "(24 × 128 tokens)", 11, w=120, italic=True)
    for l in range(12):
        z.zb(220, 112 + l * 22, 120, 18, "", fill=["#9fd2e4", "#60b4d2", "#1b8db6", "#0d6f8c"][l // 3])
    z.zt(220, 380, "GPT-2 124M (48 matrices)", 12, w=130)
    z.barrow((190, 127), (218, 127), "", width=14)
    z.zb(70, 420, 270, 40, "KL(P_FP ‖ P_BitSieve)", fill=TEAL, size=14)
    z.zt(70, 462, "(per-token next-token distribution)", 11, w=270, italic=True)
    z.zline((280, 380 + 14), None, (280, 418), None, color=TEAL, sw=2)
    # agent
    z.zpanel(470, 70, 380, 470, "Budget allocator (agent)", color=MAROON, dash="10 6", tpos="inside", tsize=14)
    z.zb(500, 115, 320, 70, "1  Probe\n(one matrix or type at a time → s(l,t), KL_t(o))", fill=MAROON, size=13)
    z.zb(500, 225, 320, 70, "2  Solve\n(exact DP: min Σ ΔKL  s.t.  Σ bytes ≤ B)", fill=MAROON, size=13)
    z.zb(500, 335, 320, 70, "3  Validate\n(joint run of the chosen plan)", fill=MAROON, size=13)
    for y0 in (185, 295): z.barrow((660, y0 + 2), (660, y0 + 38), "", width=16)
    z.zb(500, 440, 320, 60, "options per matrix: {4,skip} 1.5…3.5 b · INT4 ·\nnested {8,4,skip} 3.0…6 b · INT8", fill="#ffffff", fc=MAROON, size=12, stroke=MAROON)
    # loop arrows
    z.barrow((372, 150), (468, 150), "", width=22); z.zt(372, 112, "State", 14, w=96, bold=True); z.zt(372, 162, "s(l,t), KL_t(o)", 11, w=96, italic=True)
    z.barrow((468, 300), (372, 300), "", width=22); z.zt(372, 262, "Action", 14, w=96, bold=True); z.zt(372, 312, "option per matrix", 11, w=96, italic=True)
    z.barrow((372, 440), (468, 440), "", width=22); z.zt(372, 402, "Reward", 14, w=96, bold=True); z.zt(372, 452, "− KL (joint)", 11, w=96, italic=True)
    # after: descriptor + engine
    z.barrow((852, 270), (930, 270), "", width=26); z.zt(846, 232, "compile", 14, w=90, bold=True)
    z.zpanel(940, 70, 360, 230, "Layer descriptors (DRAM, written once)", color=TEAL_D, tpos="inside", tsize=13)
    rows = [("L0.qkv", ALLOC["0.attn.c_attn"]), ("L0.o", ALLOC["0.attn.c_proj"]), ("L0.fc", ALLOC["0.mlp.c_fc"]), ("L0.down", ALLOC["0.mlp.c_proj"]), ("…", None), ("L11.down", ALLOC["11.mlp.c_proj"])]
    for hx, hw, ht in ((955, 70, "matrix"), (1030, 100, "tier set"), (1135, 70, "N_hi / d"), (1210, 70, "N_any / d")): z.zt(hx, 96, ht, 11, w=hw, bold=True)
    import r4_bits as RB
    for k, (n, o) in enumerate(rows):
        yy = 118 + k * 28
        if o is None: z.zt(955, yy, "…", 13, w=40, align="left"); continue
        mode, fh, ft = RB.fracs(o)
        z.zb(955, yy, 70, 22, n, fill=TEAL, size=11)
        z.zb(1030, yy, 100, 22, mode, fill=SH[o], fc="#000000" if o in LIGHT else "#ffffff", size=11)
        z.zb(1135, yy, 70, 22, f"{fh:.2f}", fill="#e6e6e6", fc="#000000", size=11)
        z.zb(1210, yy, 70, 22, f"{ft:.2f}", fill="#e6e6e6", fc="#000000", size=11)
    z.barrow((1120, 302), (1120, 350), "", width=22); z.zt(1135, 312, "bs.cfg (PCPI) per matrix", 12, w=170, align="left", italic=True)
    z.zpanel(940, 360, 360, 180, "BitSieve engine (near memory)", color=ORANGE, tpos="inside", tsize=13)
    z.zb(960, 395, 150, 56, "Budget scan (Ckt-1)\nN from descriptor", fill=ORANGE, size=12)
    z.zb(1130, 395, 150, 56, "Planner / coalescer\n(Ckt-2)", fill=ORANGE, size=12)
    for k in range(16): z.box(960 + k * 20, 470, 16, 16, "", f"rounded=0;html=1;fillColor={ORANGE};strokeColor=none;")
    z.zt(960, 490, "lanes: unchanged datapath", 11, w=320, italic=True)
    z.zt(960, 508, "cost: a few descriptor bits per matrix", 11, w=320, italic=True, color=CRIMSON)
    z.zline((1110, 423), None, (1128, 423), None, color=BLACK, sw=2)
    # before/after strip
    z.zpanel(40, 580, 1260, 60, "", color="#999999")
    z.zt(50, 584, "before:", 13, w=60, align="left", bold=True)
    for l in range(12): z.zb(110 + l * 26, 590, 22, 40, "", fill=SH[f"S{BAL}"] if f"S{BAL}" in SH else SH["I4"])
    z.zt(430, 600, f"uniform B = {BAL} b", 12, w=130, align="left")
    z.zt(600, 584, "after:", 13, w=50, align="left", bold=True)
    for l in range(12):
        for k, t in enumerate(TY):
            z.zb(660 + l * 26, 590 + k * 10, 22, 9, "", fill=SH[ALLOC[f"{l}.{FULL[t]}"]])
    z.zt(980, 600, f"per matrix, same bytes (rows: qkv/o/fc/down)", 12, w=300, align="left")
    z.zt(0, 660, "Figure R4.2  Loop / agent flow: the allocator probes the model, solves for per-matrix options under one byte budget, validates, and compiles the result into descriptors read by the Ckt-1 budget scan.", 13, w=1340)
    z.save("/home/claude/day1/drawio/R4_2_Budget_Allocator_Loop.drawio")
fig1(); fig2(); print("figs ok")
