"""Figure R33.1 (format F6, CPU-microarchitecture style, pastel regions): the Run-33 review follow-ups.
Pink = review findings -> actions (CI split, one-adder lane, scratchpad bounds); yellow = one lane of a replay slice,
Run-32 single-cycle update vs the adopted Run-33 pipeline S1 -> SA -> SB -> SC with a worked example (lane_equiv.json);
blue = bs_ctrl scratchpad bounds check with the bs_soc scratchpad map and the failing-first results.
Embedded charts R33_2 (cost) and R33_3 (verification).
usage (repo root): python3 tools/runs/r33_fig1.py -> diagrams/daily/R33_1_Review_Fixes_Lane_Pipeline_F6.drawio"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-22_run33_review_fixes")
A = json.load(open(os.path.join(SIM, "analysis.json"))); EX = A["lane_equiv"]["examples"]; Y = A["yosys"]
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
d = ZR("R33_1_Review_Fixes_Lane_Pipeline_F6", 1700, 2200)
d.zt(20, 6, "Run 33: review follow-ups — CI in 4 parts, one-adder pipelined lane, scratchpad bounds check — format F6", 20, w=1660, align="left", bold=True)
X, Y0 = 20, 60
# ---------------- findings -> actions
d.region(X, Y0, 400, 760, P_FRONT)
d.zt(X + 10, Y0 + 6, "review (22 Dec) → Run 33", 15, w=380, align="left", bold=True)
items = [("finding 1: GitHub CI cancelled at the\n20-min limit on every push since Run 30",
          "→ 4 parallel matrix parts (Runs 8–22 /\n23 + 26 + bounds / 24 SoC / 27–32),\nlimit 45 min per part"),
         ("finding 3: lane describes 2 adds + a\ncarry add per lane (≈ 31 % too large)",
          "→ one 25-b adder per lane, operand\nregister, +2 pipeline stages (adopted\nfrom the review prototype)"),
         ("finding 6: a descriptor larger than the\nscratchpad wraps and overwrites x /\ndescriptors / results",
          "→ bs_ctrl rejects it in START\n(SPY / SPX parameters; bs_soc 8 Ki / 16 Ki)")]
yy = Y0 + 45
for f, a in items:
    d.ob(X + 15, yy, 370, 62, f, fill="#ffffff", sans=True, size=10)
    d.tl((X + 200, yy + 62), None, (X + 200, yy + 80), None, sw=1.2)
    d.ob(X + 15, yy + 80, 370, 66, a, fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10)
    yy += 170
d.zt(X + 15, yy + 5, "not done here: Vivado OOC (needs Khalid),\nbs_refine pipelining, VU / PS side, speed table\nrestatement (review numbers quoted in the report)", 10.5, w=370, h=60, align="left", color=MAROON)
# ---------------- lane pipeline
LX = X + 420
d.region(LX, Y0, 760, 760, P_EXEC)
d.zt(LX + 10, Y0 + 6, "one lane of a replay slice (×64 per slice, ×4 slices)", 15, w=740, align="left", bold=True)
d.zt(LX + 20, Y0 + 40, "Run 32: everything in ONE cycle", 12.5, w=400, align="left", bold=True)
st32 = ["x RAM\nbank mux", "decode +\n4:1 select", "<<2,\nXOR (−)", "o + cs", "+ carry\n(−: +1)", "LUTRAM\nwrite"]
for i, s in enumerate(st32):
    d.ob(LX + 20 + i * 122, Y0 + 70, 108, 54, s, fill="#ffffff", sans=True, size=10)
    if i: d.tl((LX + 20 + i * 122 - 14, Y0 + 97), None, (LX + 20 + i * 122, Y0 + 97), None, sw=1.2)
d.zt(LX + 20, Y0 + 128, "two 24-b adders + a carry add per lane; Yosys counts a 24-b add after a mux/select chain",
     10.5, w=720, h=24, align="left")
d.zt(LX + 20, Y0 + 165, "Run 33 (adopted): S1 → SA → SB → SC, one adder", 12.5, w=500, align="left", bold=True)
st33 = [("S1", "x RAM bank\nselect (reg)"), ("SA", "operand bus\n{0,x,2x,3x} reg,\nkeep decision"),
        ("SB", "decode, select,\n<<2, XOR → 17-b\noperand reg dr, nr"), ("SC", "ONE add:\n(o<<1|1) +\n(dr<<1|nr)  >> 1")]
for i, (t, s) in enumerate(st33):
    d.ob(LX + 20 + i * 182, Y0 + 195, 160, 78, t + ": " + s, fill=P_ORANGE_L if t in ("SB", "SC") else "#ffffff", stroke=P_ORANGE if t in ("SB", "SC") else "#000000", sw=2 if t in ("SB", "SC") else 1, sans=True, size=10)
    if i: d.tl((LX + 20 + i * 182 - 22, Y0 + 234), None, (LX + 20 + i * 182, Y0 + 234), None, sw=1.5)
d.stack3d(LX + 560, Y0 + 300, 170, 70, n=3, dx=6, dy=6, fill="#ffffff", back_dashed=True, label="acc LUTRAM\n32 × 64 × 24 b", sans=True, size=10)
d.tl((LX + 646, Y0 + 273), None, (LX + 646, Y0 + 300), None, both=True, sw=1.5)
d.zt(LX + 20, Y0 + 305, "carry-in for − and the P-plane ×16 offset are folded into\nthe operand: P: dr = {cs, 4×neg}, R: dr = sext(cs);\nthe +1 of (o<<1|1) supplies the carry", 10.5, w=520, h=60, align="left")
d.zt(LX + 20, Y0 + 385, "worked example (one lane, 4 planes of one column; lane_equiv.py):", 12, w=720, align="left", bold=True)
d.ob(LX + 20, Y0 + 412, 720, 26, "plane | code | x | old word | operand cs | neg | Run-32 result | Run-33 result", fill="#eef5fb", sans=True, size=10)
for k, e in enumerate(EX):
    d.ob(LX + 20, Y0 + 440 + 28 * k, 720, 26,
         f"{e['plane']} | {e['code']} | {e['x']} | {e['old_word']} | {e['operand']} | {e['neg']} | {e['result_old']} | {e['result_new']}",
         fill="#ffffff", sans=True, size=10)
d.zt(LX + 20, Y0 + 560, f"exhaustive over plane × code × x × sign × fresh × 4 096 words: {A['lane_equiv']['cases']:,} updates, "
     f"{A['lane_equiv']['mismatches']} mismatches [model]", 10.5, w=720, h=24, align="left")
yl = Y.get("bs_lanes_run32") or {}; yn = Y.get("bs_lanes_run33") or {}
d.zt(LX + 20, Y0 + 600, f"Yosys [est], one lane block: {yl.get('lut', 0):,} → {yn.get('lut', 0):,} LUT, {yl.get('ff', 0):,} → {yn.get('ff', 0):,} FF, "
     f"LUT levels {yl.get('levels')} → {yn.get('levels')}\n(×4 slices: {4 * (yl.get('lut', 0) - yn.get('lut', 0)):,} LUT saved before Vivado)", 11.5, w=720, h=48, align="left", color=MAROON, bold=True)
lp = A["lane_pos"]; dd = sorted({p["d"] for p in A["lane_pairs"]})
d.zt(LX + 20, Y0 + 665, f"{lp['new_pass']} / {lp['new_n']} engine + bs_core runs bit-exact, faults 7–9 caught, fuzz {A['fuzz']['passed']} / {A['fuzz']['n']};\n"
     f"cycles per run change by {', '.join(f'{v:+d}' for v in dd)} (the 2 extra stages at the end of each matrix) [sim]", 11.5, w=720, h=48, align="left")
# ---------------- bounds
BX = LX + 780
d.region(BX, Y0, 480, 760, P_MEM)
d.zt(BX + 10, Y0 + 6, "bs_ctrl: scratchpad bounds (START)", 15, w=460, align="left", bold=True)
d.ob(BX + 20, Y0 + 45, 440, 92, "normal: y_end = y_dst + 1024·n_tiles  (64-b words)\ntopk: y_dst + K;  refine: y_dst + 2K + 2\nx_end = x_src + d_in / 4  (32-b words)\nreject if y_end > SPY or x_end > SPX (STREAM: none)", fill="#ffffff", sans=True, size=10.5)
# scratchpad map
MX, MY, MW, MH = BX + 40, Y0 + 165, 120, 300
d.ob(MX, MY, MW, MH, "", fill="#ffffff")
d.ob(MX, MY, MW, 70, "y region\n(n_tiles × 1024)", fill=P_ORANGE_L, stroke=P_ORANGE, sans=True, size=10)
d.ob(MX, MY + 180, MW, 60, "x words\n(x_src …)", fill="#ffffff", sans=True, size=10)
d.ob(MX, MY + 255, MW, 45, "descriptors", fill="#ffffff", sans=True, size=10)
d.zt(MX - 30, MY - 22, "bs_soc scratchpad: 4 × 2 048 × 64 b", 10.5, w=260, align="left")
d.zt(MX + MW + 10, MY + 290, "8 192 words (SPY)", 10, w=150, align="left")
d.ob(MX + 150, MY + 40, 260, 120, "Run 32: a y region past the end\nwraps (13-b bank address) and lands\non x / descriptors; an x region past\nthe end reads descriptors as x\n— nothing flagged", fill="#ffffff", stroke=MAROON, sw=2, sans=True, size=10)
d.ob(MX + 150, MY + 185, 260, 70, "Run 33: rejected in START →\nerr + irq, nothing read, JOBS 0", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10)
B = A["bounds"]
def v(rtl, bad):
    q = [r["verdict"] for r in B if r["rtl"] == rtl and r["bad"] == bad]; return q[0] if q else "?"
d.zt(BX + 20, Y0 + 500, "failing test first (tb_core23, syn_m1_d256) [sim]:", 12, w=440, align="left", bold=True)
tx = (f"BAD 9  (y_dst 0xFE00):   Run 32 {v('pre', 9)}  →  Run 33 {v('post', 9)};  check off (F14) {v('F14', 9)}\n"
      f"BAD 10 (x_src 0xFFF0):   Run 32 {v('pre', 10)}  →  Run 33 {v('post', 10)};  F14 {v('F14', 10)}\n"
      f"BAD 11 (y_dst 0x1E00, SPY 8 192):  Run 33 {v('post8k', 11)}\n"
      "(PASS = rejected with nothing read or written)")
d.zt(BX + 20, Y0 + 530, tx, 10.5, w=450, h=90, align="left")
yc = Y.get("bs_ctrl_run32") or {}; yc3 = Y.get("bs_ctrl_run33") or {}
d.zt(BX + 20, Y0 + 640, f"bs_ctrl [est]: {yc.get('lut', 0):,} → {yc3.get('lut', 0):,} LUT, FF {yc.get('ff', 0)} → {yc3.get('ff', 0)},\nlevels {yc.get('levels')} → {yc3.get('levels')}; all CI descriptors unaffected", 11.5, w=450, h=48, align="left", color=MAROON, bold=True)
for k, (f, t) in enumerate([(P_FRONT, "findings"), (P_EXEC, "lane datapath"), (P_MEM, "control check"), (P_ORANGE_L, "Run 33")]):
    d.ob(X + 480 + k * 180, Y0 + 775, 160, 34, t, fill=f, stroke="none", size=13, sans=True)
d.separator(LX - 10, Y0 + 10, Y0 + 760); d.separator(BX - 10, Y0 + 10, Y0 + 760)
d.itlabel(X + 100, Y0 + 820, 200, "per push"); d.itlabel(LX + 280, Y0 + 820, 200, "per beat"); d.itlabel(BX + 140, Y0 + 820, 200, "per descriptor")
d.image(X, Y0 + 860, 1640, int(1640 * 4.6 / 13), os.path.join(SIM, "R33_2_cost.png"))
d.tri((X + 900, Y0 + 1450), (X + 1300, Y0 + 1450), label="Measure →", size=13)
d.image(X + 120, Y0 + 1465, 1400, int(1400 * 4.4 / 13), os.path.join(SIM, "R33_3_verif.png"))
d.zt(X, Y0 + 1960, "Figure R33.1 (format F6). The three review findings acted on in Run 33: the CI job split into four parallel parts, the lane "
     "update reduced to one adder behind two pipeline registers (worked example and exhaustive check), and a scratchpad bounds check in "
     "bs_ctrl. Charts: Yosys cost and CI wall time; verification counts and the cycle cost of the extra stages [sim, est, meas].",
     12, w=1660, h=80, align="left")
d.save(os.path.join(OUT, "R33_1_Review_Fixes_Lane_Pipeline_F6.drawio")); print("ok")
