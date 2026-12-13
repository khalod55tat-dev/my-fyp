"""Figure R21.1 (format F6, CPU-microarchitecture style, pastel regions): RTL blocks 5-6 of BitSieve (Run 21).
Blue = 4 stacked lane blocks (x / tier RAM, operand bus {0,x,2x,3x}, 64 lanes with decode LUT, acc LUTRAM banks with
fresh flags, sign latch). Orange = scale stage (s8 buffer, 4 multipliers = 4 DSP48, partial y 2 parities x 4 banks).
Yellow = reduce (4-way adder tree, 4 rows/cycle, tiles_done back to the dispatcher). Worked example = S7(c) via the
golden lane_decode (x = 5, w/s = -5.6875 -> -455). Dashed ellipse = verification loop. Embedded chart R21_2.
usage (repo root): python3 tools/runs/r21_fig1.py -> diagrams/daily/R21_1_RTL_Lanes_Drain_Reduce_F6.drawio"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
sys.path.insert(0, os.path.join(ROOT, "model", "golden")); import bitsieve_a3 as G
SIM = os.path.join(ROOT, "sim", "2026-12-13_run21_rtl_lanes")
A = json.load(open(os.path.join(SIM, "analysis.json")))
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)

# ---- worked example from the golden lane decoder: w/s = -5.6875 -> t = -6, r = 5, x = 5
x, t, r = 5, -6, 5
sign, mag = (1 if t < 0 else 0), abs(t)
codes = {G.PT_P0: (sign << 1) | (mag >> 2), G.PT_P1: mag & 3, G.PT_R0: ((r >> 2) & 3), G.PT_R1: r & 3}
acc = [0, 0]; s = 0; steps = []
for pt in (G.PT_P0, G.PT_P1, G.PT_R0, G.PT_R1):
    c, aid, s = G.lane_decode(pt, codes[pt], x, s); acc[aid] += c; steps.append((pt, codes[pt], c, aid))
a = (acc[0] << 4) + acc[1]
assert a == (16 * t + r) * x == -455, a

d = ZR("R21_1_RTL_Lanes_Drain_Reduce_F6", 1700, 1360)
d.zt(20, 6, "Run 21: RTL blocks 5–6 — operand bus + 64 lanes, 4-DSP drain, partial y, 4-way reduce (KV260, 4 slices) — format F6", 20, w=1650, align="left", bold=True)
X, Y = 20, 60
# ---------------- lanes
d.region(X, Y, 640, 600, P_MEM)
d.zt(X + 10, Y + 6, "bs_lanes.sv: operand table + 64 lanes (A3 §6.5), × 4 slices", 15, w=620, align="left", bold=True)
d.ob(X + 20, Y + 45, 600, 40, "from bs_router: labelled beat {kind, 128-b codes, plane type, column, beat b, SC row, τ, group end}", fill="#ffffff", sans=True, size=11)
XR = d.trap(X + 20, Y + 110, 150, 56, "x / tier RAM\n4 096 × 10 b", fill=P_ORANGE, size=11)
d.ob(X + 190, Y + 105, 150, 66, "operand bus\n{0, x, 2x, 3x}\n(one adder: 3x = x + 2x)", fill="#ffffff", sans=True, size=11)
d.tl((X + 170, Y + 138), None, (X + 190, Y + 138), None, sw=1.5)
d.ob(X + 360, Y + 105, 260, 66, "keep = P-plane: tier ≠ skip or promo_en\nR-plane: tier = hi", fill="#ffffff", sans=True, size=11, dashed=True)
d.stack3d(X + 30, Y + 200, 300, 170, n=4, dx=8, dy=8, fill="#ffffff", label="", back_dashed=True, sans=True, size=11)
d.zt(X + 38, Y + 205, "lane l (× 64): 2-bit code → decode LUT", 12, w=290, align="left", bold=True)
for k, tt in enumerate(("sel\n4:1", "≪2", "±\n(carry-in)", "acc a\n[bank, b]")):
    d.vbox(X + 40 + k * 70, Y + 240, 62, 90, tt, fill=P_MEM, dashed=(k == 1), size=10)
d.zt(X + 38, Y + 340, "sign latch 16 × 64 (P0 sets, P1 uses)", 10, w=290, align="left", italic=True)
d.ob(X + 350, Y + 200, 270, 170, "one accumulator per row: a = 16·acc0 + acc1\n(P planes enter 4 bits up): 32 words\n{bank, beat} × 64 lanes × 24 b (LUTRAM,\n1 write + 2 async reads; v1: 2 × 20 b)\n\nfresh flags 2 × 16: a word not written\nin this group reads as 0 → no clearing", fill=P_ORANGE_L, sans=True, size=11)
# worked example
d.ob(X + 20, Y + 390, 600, 190, "", fill="#ffffff")
d.zt(X + 28, Y + 395, f"worked example (golden lane_decode, = S7(c)): x = {x}, w/s = −5.6875 → t = {t}, r = {r}", 12, w=590, align="left", bold=True)
names = {G.PT_P0: "P0", G.PT_P1: "P1", G.PT_R0: "R0", G.PT_R1: "R1"}
for k, (pt, code, c, aid) in enumerate(steps):
    d.ob(X + 30 + k * 146, Y + 425, 136, 64, f"{names[pt]} code {code:02b}\n→ {c:+d} into acc{aid}", fill=(P_MEM if aid == 0 else P_ORANGE), sans=True, size=11)
d.zt(X + 28, Y + 500, f"P-plane sum {acc[0]}, R-plane sum {acc[1]} → accumulator a = 16·({acc[0]}) + {acc[1]} = {a} = (16·t + r)·x\n"
     f"then the drain: y += s8 · a (÷16 and s_x·S_i later in the VU: {a/16:.4f})", 11, w=590, h=60, align="left")
# ---------------- drain / scale
SX = X + 660
d.region(SX, Y, 520, 600, P_ORANGE_L)
d.zt(SX + 10, Y + 6, "scale stage: drain + partial y (A3 §6.6)", 15, w=500, align="left", bold=True)
d.hollow((X + 620, Y + 285), (SX + 20, Y + 110))
d.ob(SX + 20, Y + 50, 230, 120, "group end → bank swap,\ndrain the other bank:\n256 cycles, 4 rows/cycle\nmultiplier k takes lane\n16k + m of beat b", fill="#ffffff", sans=True, size=11)
d.ob(SX + 270, Y + 50, 230, 120, "s8 buffer: 4 banks × 32 ×\n128 b (LUTRAM), SC beat of\nrows 16w…16w+15 → bank w mod 4\n(the bank of the next group\nfills while one drains)", fill="#ffffff", sans=True, size=11)
for k in range(4):
    d.vbox(SX + 30 + k * 120, Y + 200, 100, 70, f"DSP48 {k}\ns8 × a", fill=P_ORANGE, size=11)
d.ob(SX + 20, Y + 295, 480, 110, "partial y: 2 parities (tile τ mod 2) × 4 banks × 256 × 36 b (8 RAMB18)\nRMW y += s8·a; first drain of a tile writes s8·a (yval flag)\none read port shared: drain (own parity) / reduce (other parity)", fill="#ffffff", sans=True, size=11)
for k in range(4):
    d.tl((SX + 80 + k * 120, Y + 270), None, (SX + 80 + k * 120, Y + 295), None, sw=1.2)
d.zt(SX + 20, Y + 420, "stall rule (STALL_SCALE): a group-end beat waits while the previous drain runs", 11, w=480, h=36, align="left", italic=True, color=MAROON)
tl = A.get("tail", {})
d.ob(SX + 15, Y + 465, 490, 115, "", fill="#ffffff", dashed=True)
d.zt(SX + 22, Y + 470, "measured in the RTL [sim, real Qwen3 matrices]", 12, w=470, align="left", bold=True)
d.zt(SX + 22, Y + 494, f"last beat → last y: {tl.get('min','?')}–{tl.get('max','?')} cycles per matrix\n(drain ≈ 259 + reduce ≈ 259 cycles; {tl.get('pct_mean','?')} % of a matrix)\n"
     f"STALL_SCALE slice-cycles: {A.get("stall_real_max","?")} max per matrix ({A.get('stall_real_runs','?')} of {A.get('real_runs','?')} runs > 0)", 11, w=480, h=80, align="left")
# ---------------- reduce
RX = SX + 540
d.region(RX, Y, 460, 300, P_EXEC)
d.zt(RX + 10, Y + 6, "bs_reduce.sv (A3 §6.3, §6.6)", 15, w=440, align="left", bold=True)
d.hollow((SX + 500, Y + 350), (RX + 20, Y + 120))
d.ob(RX + 20, Y + 50, 200, 110, "count drain-done events\nper parity; tile ready when\ncount = units per tile\n(from the dispatcher)", fill="#ffffff", sans=True, size=11)
d.adder_tree(RX + 250, Y + 50, levels=2)
d.zt(RX + 240, Y + 150, "4-way tree, 4 rows/cycle,\n256 cycles per tile", 11, w=200, h=40)
YT = d.trap(RX + 270, Y + 200, 160, 50, "y_tile → scratchpad\n/ top-K tracker", fill=P_ORANGE, size=11)
d.zt(RX + 20, Y + 180, "then rr_clr + tiles_done++\n→ dispatcher window\nopens tile τ + 2", 11, w=220, h=60, align="left", color=MAROON)
d.legend6(RX + 300, Y + 320, [(P_MEM, "Lanes"), (P_ORANGE_L, "Drain"), (P_EXEC, "Reduce")], w=110, h=44, gap=10, size=12)
d.dellipse(RX, Y + 320, 290, 280, "", dashed="4 3")
d.zt(RX + 25, Y + 340, "verification loop", 13, w=240, bold=True)
d.zt(RX + 25, Y + 365, "golden plan / agu16 / run_matrix\n→ y.hex (Run-8, relocated,\n48 + 3 real Qwen3 matrices, STREAM)\n→ tb_engine.sv: Plan RAM → y_tile\nall RTL, tiles_done from RTL", 11, w=240, h=110)
d.zt(RX + 25, Y + 480, f"{A.get('n_pass','?')} / {A.get('n_runs','?')} runs PASS\n{A.get('fault_detected','?')} / {A.get('n_faults','?')} planted faults FAIL", 12, w=240, h=50, color=MAROON, bold=True)
d.separator(X + 650, Y + 10, Y + 600); d.separator(SX + 530, Y + 10, Y + 600)
d.itlabel(X + 220, Y + 605, 200, "per beat"); d.itlabel(SX + 160, Y + 605, 200, "per unit (group)"); d.itlabel(RX + 120, Y + 605, 200, "per tile")
d.image(X, Y + 650, 1180, 373, os.path.join(SIM, "R21_2_util_tail.png"))
st = A.get("synth_engine", {})
d.zt(X + 1200, Y + 660, f"Yosys 0.33 estimate [est, not Vivado]: one lane block ≈ {st.get('lanes_LUT','?')} logic LUT + {st.get('lanes_LUTRAM','?')} LUTRAM LUT, "
     f"11 RAMB18, 4 DSP48; reduce ≈ {st.get('reduce_LUT','?')} LUT. Whole engine blocks 1–6 ≈ {st.get('total_LUT','?')} LUT "
     f"({st.get('total_pct','?')} % of the XCK26) — the 4 × 64 lanes are {st.get('lanes_share','?')} % of it. "
     f"Longest paths: {st.get('lanes_levels','?')} LUT levels (20-b accumulate + select; CARRY8 in Vivado).", 12, w=460, h=220, align="left")
d.zt(X, Y + 1035, "Figure R21.1 (format F6). The arithmetic end of the KV260 engine: each slice's 64 lanes add multiplier-free contributions into LUTRAM accumulator banks, "
     "four DSP48s drain a finished group into the tile's partial-y buffer, and the reduce adds the four slices' partial y at 4 rows per cycle and tells the dispatcher which tile is free.", 12, w=1650, h=50, align="left")
d.save(os.path.join(OUT, "R21_1_RTL_Lanes_Drain_Reduce_F6.drawio")); print("ok", steps, acc, a)
