"""Figure R42.1 (Run 42, format F4 loop / agent flow, Zafri Fig 3.2 style): calibrating the tile-height engine model
against the RTL. Long-dashed environment box = the RTL bench (bs_core in Icarus + the Run-12 randomised AXI BFM, real
Qwen3-0.6B matrices at h 1 024 ... 128); maze icon = the engine model (nm_cycle42); agent icon = the fit (memory model,
dispatch order, pipe); State / Reward / Actions loop with thin lines; before -> after grids = the model's error on every
real case (Run-39 model, BFM memory without ORD 1, calibrated). Right: what the calibrated model is used for (latency /
outstanding sweep, NM2 table) and the Run-42 RTL changes. Embedded R42.2 and R42.3.
Numbers from sim/2026-12-27_run42_tile_followups/analysis.json.   usage (repo root): python3 tools/runs/r42_fig1.py"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-27_run42_tile_followups")
A = json.load(open(os.path.join(SIM, "analysis.json")))
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
C = A["calib"]["rows"]; o16 = [r for r in C if r["O"] == 16]
L = A["lat_sweep"]; cy = L["cyc"]
tok = {(r["var"], r["model"], r["point"], r["N"]): r["tok_s"] for r in A["token"] if r["ctx"] == 512}

def ecol(e):
    e = abs(e)
    return "#ffffff" if e < 0.01 else ("#f9cfa6" if e < 0.03 else (ORANGE if e < 0.06 else MAROON))

d = ZR("R42_1_Model_RTL_Calibration_F4", 1720, 1700)
d.zt(20, 6, "Run 42 · Calibrating the tile-height engine model against the RTL, then asking what 16 outstanding reads cost (format F4)", 20, w=1680, align="left", bold=True)
Y = 60
# ---------------- environment = RTL bench
d.ob(30, Y + 40, 360, 560, "", fill="none", dashed="10 6", sw=1.5)
d.zt(30, Y + 10, "Environment: the RTL bench (measured cycles)", 15, w=360, align="left", bold=True)
for k, t in enumerate(("bs_core RTL (Icarus 12): control, front-end,\nplanner, dispatcher (ORD 1), 4 slices, reduce",
                       "Run-12 AXI BFM per HP port: ARREADY 90 %,\nRVALID 95 %, latency 40–160 cycles, 16 outstanding",
                       "real Qwen3-0.6B: L0 qkv, L13 o / gate;up,\nL27 down; tile height h 1 024 … 128")):
    d.ob(50, Y + 60 + k * 70, 320, 56, t, size=11.5)
tiers = [int(l, 16) for l in open(os.path.join(ROOT, "work/run41/real/en.13.o.t1.N3.0.hs0/tiers.hex")) if not l.startswith("//")] \
    if os.path.exists(os.path.join(ROOT, "work/run41/real/en.13.o.t1.N3.0.hs0/tiers.hex")) else [0] * 64
d.zt(50, Y + 275, "real L13 o tier map, first 64 columns (white skip · navy 4-b · orange 8-b)", 11, w=320, align="left", h=30)
d.grid(55, Y + 310, 2, 32, cell=8, gap=2, color=lambda r, c: ["#ffffff", "#23407a", ORANGE, ORANGE][tiers[r * 32 + c] & 3], stroke="#999999")
d.zt(50, Y + 345, "15 runs: 7 cases × O 16, plus O 32 / 64 at h 1 024 / 256 / 128\n(the O 32 / 64 runs are not used for the fit)", 11, w=320, align="left", h=34)
d.zt(50, Y + 395, "Run 41 open question: at h 128 the RTL was 7 % slower than\nthe Run-39 model predicted (1.029 vs 0.912 of h 1 024)", 11.5, w=330, align="left", h=36, color=MAROON)
d.zt(50, Y + 450, "Run 42 RTL change in the bench: bs_dispatch tile strides\nset once at start → 30 / 30 runs PASS, cycles identical\nto Run 41; +CYCMAX budget (1.03 × Run 41)", 11.5, w=330, align="left", h=52, color=NAVY)
d.tri((392, Y + 320), (432, Y + 320), "")
d.zt(392, Y + 290, "Measure →", 12, w=80, align="left")
# ---------------- agent / maze loop
MZ = d.ob(500, Y + 400, 74, 74, ""); d.icon_maze(505, Y + 405, 64)
d.zt(450, Y + 480, "engine model nm_cycle42\n(Run-9 rules, tile height h,\nO outstanding, BFM or DDR memory)", 11.5, w=180, h=52)
AG = d.ob(500, Y + 110, 74, 74, ""); d.icon_agent(505, Y + 115, 64)
d.zt(450, Y + 190, "fit: memory model,\ndispatch order, pipe", 12, w=180, h=36)
d.tl(MZ, "l", AG, "l", pts=[(465, Y + 437), (465, Y + 147)], sw=1.5)
d.zt(470, Y + 260, "State:\ncycles\nper case", 12, w=80, h=52, align="left")
d.tl(AG, "r", MZ, "r", pts=[(610, Y + 147), (610, Y + 437)], sw=1.5)
d.zt(616, Y + 220, f"Actions:\n1 BFM memory\n2 ORD 1\n3 pipe = {A['calib']['best_pipe']} cycles", 12, w=120, h=70, align="left")
d.zt(616, Y + 305, "Reward:\n|model / RTL − 1|", 12, w=120, h=36, align="left", color=MAROON)
# ---------------- before -> after grids
GX = 760
d.ob(GX, Y + 40, 430, 420, "", fill="#ffffff")
d.zt(GX + 10, Y + 46, "Before → after: model error on the 7 real cases (O 16)", 13, w=410, align="left", bold=True)
rowsd = [("Run-39 model\n(DDR 300 ns, plan order)", [r["run39_model"] / r["rtl"] - 1 for r in o16]),
         ("BFM memory,\nplan order", [r["model_ord0"] / r["rtl"] - 1 for r in o16]),
         ("BFM memory + ORD 1\n(calibrated)", [r["err"] for r in o16])]
for i, (lab, es) in enumerate(rowsd):
    yy = Y + 90 + i * 95
    d.zt(GX + 10, yy + 6, lab, 11, w=150, h=34, align="left")
    for j, e in enumerate(es):
        d.ob(GX + 165 + j * 36, yy, 32, 32, "", fill=ecol(e), stroke="#888888")
        d.zt(GX + 160 + j * 36, yy + 34, f"{100 * e:+.1f}", 8.5, w=42)
    if i < 2: d.tri((GX + 290, yy + 56), (GX + 290, yy + 86), "")
for j, r in enumerate(o16):
    d.zt(GX + 160 + j * 36, Y + 372, r["case"].replace("en.", "L").split(".t1")[0] + f"\nh{r['h']}", 8, w=42, h=26)
d.zt(GX + 10, Y + 405, "white < 1 % · light orange 1–3 % · orange 3–6 % · maroon > 6 %\n"
     f"calibrated: MAE {100 * A['calib_mae']:.2f} %, max {100 * A['calib_max']:.2f} % on all 15 runs [sim]", 11, w=410, h=40, align="left")
# ---------------- right: use of the calibrated model
RX = 1220
d.ob(RX, Y + 40, 470, 420, "", fill="none", dashed="10 6", sw=1.5)
d.zt(RX + 10, Y + 46, "Use: the calibrated model in DDR mode", 13, w=450, align="left", bold=True)
c = lambda h, O, Lns: cy[f"{h}|{O}|{Lns}"]
txt = (f"L13 o on one engine, h 128 (mean read {L['mean_read_beats']['128']:.1f} beats):\n"
       f"  O 16: {c(128,16,300):.0f} / {c(128,16,500):.0f} / {c(128,16,600):.0f} cycles at 300 / 500 / 600 ns\n"
       f"  O 32: {c(128,32,300):.0f} / {c(128,32,500):.0f} / {c(128,32,600):.0f}\n"
       f"  → O 16 costs {100*(c(128,16,500)/c(128,32,500)-1):.0f} % at 500 ns, {100*(c(128,16,600)/c(128,32,600)-1):.0f} % at 600 ns\n"
       f"h 1 024: O 16 = O 32 within {100*abs(c(1024,16,600)/c(1024,32,600)-1):.1f} % up to 600 ns\n\n"
       f"NM2, Qwen3-0.6B, N = 8 units, ctx 512 [sim]:\n"
       f"  Run 39 {tok[('R39','Qwen3-0.6B','N3.0',8)]:.1f} tok/s → with ORD 1 {tok[('O16_L300','Qwen3-0.6B','N3.0',8)]:.1f}\n"
       f"  O 16 at 600 ns {tok[('O16_L600','Qwen3-0.6B','N3.0',8)]:.1f} vs O 32 {tok[('O32_L600','Qwen3-0.6B','N3.0',8)]:.1f}\n"
       f"  Qwen3-8B: {tok[('O16_L600','Qwen3-8B','N3.0',8)]:.1f} vs {tok[('O32_L600','Qwen3-8B','N3.0',8)]:.1f} (proxy activations)\n\n"
       "→ 32 outstanding reads are not needed for the NM2 table:\nonly o / down use h 128, and their column runs\nare mostly ≥ 2 columns (16-beat reads).")
d.zt(RX + 15, Y + 80, txt, 12, w=450, h=330, align="left")
# ---------------- embedded charts
d.ob(20, Y + 620, 1680, 500, "", fill="#ffffff", stroke=GREY)
d.image(40, Y + 630, 1640, 480, os.path.join(SIM, "R42_2_model_vs_rtl.png"))
d.ob(20, Y + 1130, 1680, 480, "", fill="#ffffff", stroke=GREY)
d.image(40, Y + 1140, 1640, 460, os.path.join(SIM, "R42_3_outstanding_latency.png"))
d.zt(20, Y + 1615, "F4 rules: long-dashed environment box, drawn agent / maze icons (no logos), State / Reward / Actions loop with thin lines, "
     "before → after grids of small squares, triangle-head 'Measure →'; embedded charts R42.2 / R42.3 [sim].", 10, w=1680, align="left", color=GREY)
d.save(os.path.join(OUT, "R42_1_Model_RTL_Calibration_F4.drawio")); print("ok")
