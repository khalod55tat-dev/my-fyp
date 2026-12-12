"""Figure R19.1 (format F6, CPU-microarchitecture style, pastel regions): the first two RTL blocks of BitSieve (Run 19).
Pink region = front-end (rtl/bs_frontend.sv): scratchpad word (4 columns) -> 4 log-bin encoders (stacked) -> bin register
-> 4 partial histograms -> sum -> two top-down scans -> r = N - cum -> pass-2 tier logic with prefix-count admit -> tier FIFO.
Yellow region = planner (rtl/bs_planner.sv): shift-register collector -> run start / end bit vectors -> lowest-bit search
(prefix OR, found bits cleared) -> event register -> pending entry (theta merge, group_end, last) -> Plan RAM.
Blue region = memory side: Plan RAM 4096 x 32 b -> 4 replay slices on the AXI HP ports (KV260).
Dash-dot separators with italic labels (per matrix / per group / per unit); legend on the right; dashed ellipse =
verification loop (golden model -> vectors -> tb_fe_plan). Embedded measured charts R19_2 (timeline) and R19_3 (Yosys).
usage (repo root): python3 tools/runs/r19_fig1.py -> diagrams/daily/R19_1_RTL_Frontend_Planner_F6.drawio"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-12_run19_rtl_frontend")
A = json.load(open(os.path.join(SIM, "analysis.json")))
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
d = ZR("R19_1_RTL_Frontend_Planner_F6", 1700, 1300)
d.zt(20, 6, "Run 19: the first RTL blocks — front-end (budget-exact tiering) and planner / coalescer, bit-exact against the golden model — format F6", 20, w=1650, align="left", bold=True)
X, Y = 20, 60
# ---------------- front-end region ----------------
d.region(X, Y, 620, 560, P_FRONT)
d.zt(X + 10, Y + 6, "bs_frontend.sv  (A3 §6.1)", 15, w=300, align="left", bold=True)
d.ob(X + 15, Y + 45, 130, 50, "scratchpad\nx word = 4 × int8", fill="#ffffff", sans=True, size=12)
d.stack3d(X + 175, Y + 50, 120, 42, n=4, dx=6, dy=6, fill=P_FRONT, label="|x| → log-bin\n(×4 per cycle)", back_dashed=True, sans=True, size=11)
d.ob(X + 330, Y + 50, 80, 42, "bin reg\n(new stage)", fill="#ffffff", sans=True, size=11, dashed=True)
d.tl((X + 145, Y + 70), None, (X + 175, Y + 70), None, sw=1.5)
d.tl((X + 313, Y + 70), None, (X + 330, Y + 70), None, sw=1.5)
d.stack3d(X + 440, Y + 50, 150, 42, n=4, dx=6, dy=6, fill="#ffffff", label="4 partial histograms\n15 bins × 13 b", back_dashed=True, sans=True, size=11)
d.tl((X + 410, Y + 70), None, (X + 440, Y + 70), None, sw=1.5)
d.zt(X + 410, Y + 112, "pass 1: d/4 cycles", 11, w=200, italic=True, color=P_BLUE_LINE)
for k, t in enumerate(("Σ (1 cycle)", "scan N_hi\n15 cycles", "scan N_any\n15 cycles", "r = N − cum\n(new cycle)")):
    d.vbox(X + 340 + k * 66, Y + 150, 56, 150, t, fill=P_FRONT, dashed=(k == 3), size=12)
d.tl((X + 515, Y + 130), None, (X + 368, Y + 150), None, sw=1.2)
d.ob(X + 15, Y + 150, 300, 150, "", fill="#ffffff")
d.zt(X + 22, Y + 154, "pass 2: tier logic, 4 columns per cycle", 12, w=290, align="left", bold=True)
d.zt(X + 22, Y + 180, "hi  = bin > b_hi, or boundary bin and\n        (# boundary columns before it in the word) < admit_hi\nany = same with b_any, admit_any\ntier: 2 hi · 1 lo · 0 skip   (M0: hi→1, M3: all 1)\ncounters −= prefix count once per word", 11, w=290, h=110, align="left")
d.tl((X + 340, Y + 225), None, (X + 315, Y + 225), None, sw=1.5)
FQ = d.trap(X + 120, Y + 320, 110, 50, "tier\nFIFO 4", fill=P_ORANGE, size=12)
d.tl((X + 165, Y + 300), None, (X + 175, Y + 320), None, sw=1.5)
d.zt(X + 245, Y + 362, "valid / ready; reads issued only when a FIFO slot is free", 11, w=370, h=22, align="left", italic=True)
d.ob(X + 15, Y + 395, 590, 150, "", fill="#ffffff", dashed=True)
sv = A["scan_valid"]; fe = A["first_entry"]
d.zt(X + 22, Y + 400, "measured in the RTL (Icarus, real matrices) [sim]", 12, w=560, align="left", bold=True)
d.zt(X + 22, Y + 426, f"scan result valid at  d/4 + {sv['min_minus_d4']} cycles (every case)\n"
     f"first Plan RAM entry at  d/4 + {fe['min_minus_d4']}  (→ replay of group 0 may start)\n"
     f"front-end done at  d/2 + {A['fe_done_minus_d2']['min']} … {A['fe_done_minus_d2']['max']}   ·   planner tail {A['planner_tail']['min']} … {A['planner_tail']['max']} cycles\n"
     f"exposed per N3.0 token: {A['token']['N3.0']['exposed_ms']:.3f} ms = {A['token']['N3.0']['exposed_pct']:.2f} % of the 11.59 ms engine time", 11, w=570, h=110, align="left")
# ---------------- planner region ----------------
PX = X + 640
d.region(PX, Y, 420, 560, P_EXEC)
d.zt(PX + 10, Y + 6, "bs_planner.sv  (A3 §6.2)", 15, w=300, align="left", bold=True)
d.hollow((X + 232, Y + 345), (PX + 20, Y + 345))
d.ob(PX + 20, Y + 45, 380, 46, "collector: 128-column shift registers  c0 (non-skip), c1 (hi)", fill="#ffffff", sans=True, size=11)
d.grid(PX + 30, Y + 98, 2, 48, cell=6, gap=1, color=lambda r, c: (ORANGE if (r == 1 and c in (3, 4, 20)) or (r == 0 and c not in (7, 8, 9, 30, 31)) else "#e9e9e9"))
d.zt(PX + 30, Y + 116, "one group: N0 runs (row 1) and N1 runs (row 2)", 10, w=360, align="left", italic=True, color=GREY)
d.stack3d(PX + 20, Y + 150, 170, 52, n=2, dx=6, dy=6, fill=P_EXEC, label="run starts s = c & ~(c≪1)\nrun ends   e = c & ~(c≫1)", back_dashed=True, sans=True, size=11)
d.ob(PX + 215, Y + 150, 185, 58, "lowest set bit of s and of e\n(prefix OR, no adder),\nthen clear both bits", fill="#ffffff", sans=True, size=11)
d.tl((PX + 196, Y + 180), None, (PX + 215, Y + 180), None, sw=1.5)
d.ob(PX + 215, Y + 230, 185, 46, "event register\nSC · RUN(s, e) · group end · end", fill="#ffffff", sans=True, size=11, dashed=True)
d.tl((PX + 307, Y + 208), None, (PX + 307, Y + 230), None, sw=1.5)
d.ob(PX + 20, Y + 230, 170, 112, "pending entry\nθ merge (N0 only)\ngroup_end, last\nheld until the next\nevent arrives", fill="#ffffff", sans=True, size=11)
d.tl((PX + 215, Y + 253), None, (PX + 190, Y + 253), None, sw=1.5)
PR = d.trap(PX + 60, Y + 370, 110, 50, "Plan\nRAM", fill=P_ORANGE, size=13)
d.tl((PX + 105, Y + 342), None, (PX + 112, Y + 370), None, sw=1.5)
d.zt(PX + 200, Y + 300, "1 entry per cycle when the\nPlan RAM port is free;\nsearch needs entries + 3–4\ncycles per group", 11, w=210, h=70, align="left", italic=True)
if "entries_per_group" in A:
    e = A["entries_per_group"]["N3.0"]; e5 = A["entries_per_group"]["N3.5"]
    txt = (f"real activations [meas]: entries per group N3.0 mean {e['mean']}, max {e['max']}; N3.5 max {e5['max']}\n"
           f"groups the planner cannot plan within 64 cycles (4 slices): N3.0 {100*e['frac_over_60']:.2f} %")
else:
    txt = "real activations: see Table R19.3"
d.ob(PX + 15, Y + 440, 390, 105, "", fill="#ffffff", dashed=True)
d.zt(PX + 22, Y + 445, txt, 11, w=375, h=95, align="left")
# ---------------- memory / replay region ----------------
MX = PX + 440
d.region(MX, Y, 590, 300, P_MEM)
d.zt(MX + 10, Y + 6, "replay side (next RTL blocks, A3 §6.3)", 15, w=400, align="left", bold=True)
d.hollow((PX + 170, Y + 395), (MX + 20, Y + 175), pts=[(PX + 405, Y + 395), (PX + 405, Y + 175)])
d.ob(MX + 20, Y + 50, 160, 140, "Plan RAM\n4 096 × 32 b\n[31:30] region\n[29:18] start\n[17:10] ncols\n[7] group_end [6] last", fill="#ffffff", sans=True, size=11)
d.stack3d(MX + 230, Y + 70, 140, 60, n=4, dx=8, dy=8, fill=P_MEM, label="replay slice\n(AGU, router,\n64 lanes)", back_dashed=True, sans=True, size=11)
d.tl((MX + 180, Y + 110), None, (MX + 230, Y + 100), None, sw=1.5)
DD = d.dellipse(MX + 440, Y + 70, 130, 70, "PS DDR4\n4 × HP ports", dashed="1 0", sw=2, fill="#ffffff")
d.tl((MX + 400, Y + 105), None, DD, "l", sw=3, both=True)
d.zt(MX + 20, Y + 210, "dynamic group dispatch: a slice takes the next unit (one group's SC + N0 + N1 entries) when free;\nreplay may start as soon as group 0's entries exist (A3.1 overlap) — the RTL now measures that point.", 11, w=560, h=50, align="left")
d.legend6(MX + 450, Y + 330, [(P_FRONT, "Front-end"), (P_EXEC, "Planner"), (P_MEM, "Replay /\nmemory")], w=120, h=44, gap=10, size=13)
# verification loop
d.dellipse(MX, Y + 330, 430, 220, "", dashed="4 3")
d.zt(MX + 30, Y + 345, "verification loop", 13, w=370, bold=True)
res = A["sv_results"]
npos = sum(1 for l in res if l.startswith("POS") and l.endswith("PASS")); nneg = sum(1 for l in res if l.startswith("NEG") and l.endswith("FAIL"))
real = [l for l in res if "POS real BP" in l]
d.zt(MX + 30, Y + 370, "golden model (bitsieve_a3.py) → vectors\n(suite 220 · Run-8 7 · real 1 792 cases)\n→ tb_fe_plan.sv: tier words, histograms,\nscan, every Plan RAM entry", 11, w=370, h=80)
d.zt(MX + 30, Y + 455, f"{npos} positive runs PASS (0 mismatches), random\nPlan-RAM back-pressure 0 / 30 %;  {nneg} / 6 planted faults FAIL", 11, w=370, h=44, color=MAROON)
d.separator(X + 630, Y + 10, Y + 560); d.separator(PX + 430, Y + 10, Y + 560)
d.itlabel(X + 200, Y + 565, 260, "per matrix, per token"); d.itlabel(PX + 100, Y + 565, 220, "per scale group"); d.itlabel(MX + 200, Y + 565, 220, "per work unit")
# charts
d.image(X, Y + 610, 1060, 375, os.path.join(SIM, "R19_2_rtl_timeline.png"))
d.image(X + 1075, Y + 610, 585, 202, os.path.join(SIM, "R19_3_synth_versions.png"))
sf, sp = A["synth_final"]["bs_frontend"], A["synth_final"]["bs_planner"]
d.zt(X + 1075, Y + 825, f"Yosys 0.33 estimate [est, not Vivado]: front-end {sf['LUT']} LUT / {sf['FF']} FF ({sf['LUT_pct_XCK26']} % of the XCK26 LUTs), "
     f"planner {sp['LUT']} LUT / {sp['FF']} FF ({sp['LUT_pct_XCK26']} %). The first versions had 15 and 57 LUT levels between flops; "
     f"three local changes (bin register, prefix-count admit, cleared-bit run search) bring them to {sf['lut_levels']} and {sp['lut_levels']} with identical cycle behaviour.", 12, w=585, h=150, align="left")
d.zt(X, Y + 1000, "Figure R19.1 (format F6). The first two BitSieve RTL blocks on the KV260 path: the front-end turns one token's x into a budget-exact tier map at 4 columns per cycle, "
     "the planner turns the tier map into Plan RAM entries one per cycle; both are bit-exact with the A3.1 golden model on synthetic, Run-8 and real Qwen3-0.6B cases.", 12, w=1650, h=50, align="left")
d.save(os.path.join(OUT, "R19_1_RTL_Frontend_Planner_F6.drawio")); print("ok")
