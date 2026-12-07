"""R9.1 (Run 9): the KV260 cycle-level engine model, reference format F6 (CPU-microarchitecture, pastel regions).
Front-end (pink), 4 replay slices (yellow, stacked dashed copies), memory subsystem (blue: HP ports, FPD switch, DDRC, DDR4),
orange trapezoid read queue (O outstanding 256-B reads), dashed ellipse grouping the 4 HP ports, hollow pastel arrows,
dash-dot blue separators ("per matrix" / "per work unit" / "per 256-B read"), legend, Calibri. Numbers come from
sim/2026-12-07_run9_cycle_model/results.json (simulated); the embedded heat map is the real R9_3 chart."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-07_run9_cycle_model"); R = json.load(open(os.path.join(SIM, "results.json")))
N = R["E1"]["nominal"]; E4 = R["E4"]
d = ZR("R9_1_KV260_Cycle_Model_F6", 1600, 980)
def zs(*a, sans=False, **k):
    r = d.zt(*a, **k)
    if sans:
        c = list(d.cells[-1]); c[7] = c[7].replace(F, SANS); d.cells[-1] = tuple(c)
    return r
zs(20, 8, "KV260 cycle-level engine model (Run 9): what one decode token waits for", 20, w=1300, align="left", bold=True)
# ---------- front-end (pink)
d.region(20, 60, 330, 560, P_FRONT)
zs(30, 66, "Front-end (once per matrix)", 15, w=300, bold=True, sans=True)
d.ob(35, 100, 140, 44, "Descriptor\nfetch  L + 8", fill=P_FRONT, sans=True, size=12)
d.ob(190, 100, 145, 44, "x → slice\nx buffers", fill=P_FRONT, sans=True, size=12)
for k, t in enumerate(("Pass 1  d_in / 4", "Scan  15 cyc", "Pass 2  4 col/cyc", "Planner")):
    d.vbox(40 + k * 74, 160, 62, 220, t, fill=P_FRONT, dashed=(k == 0), size=13)
d.trap(70, 400, 220, 56, "Plan RAM  (unit queue,\n(tile, group) order)", fill=P_ORANGE, size=12)
d.dellipse(40, 480, 280, 120, f"exposed per token:\n{N['N3.0']['fe_ms']:.2f} ms front-end\n+ {N['N3.0']['tail_ms']:.2f} ms matrix tails\n(o, down: ≈ 4 % each)", dashed="2 2", size=13)
# ---------- slices (yellow)
d.region(380, 60, 470, 560, P_EXEC)
zs(390, 66, "4 replay slices (dynamic group dispatch)", 15, w=450, bold=True, sans=True)
d.stack3d(400, 110, 170, 60, n=4, dx=6, dy=6, fill="#ffffff", label="AGU: 1 read/cycle\nclaims next unit at\nlast issue (look-ahead)", back_dashed=True, sans=True)
d.trap(600, 108, 230, 66, "Read queue\nO ≤ 16 × 256 B in flight", fill=P_ORANGE, size=13)
d.vbox(400, 210, 50, 290, "Stream router", fill=P_ORANGE_L, size=13)
d.dellipse(462, 210, 50, 290, "64 lanes × 4", horizontal=False)
d.stack3d(530, 225, 140, 60, n=4, dx=5, dy=5, fill="#f4b6a6", label="acc banks\nping-pong", back_dashed=True, sans=True)
d.stack3d(530, 320, 140, 60, n=4, dx=5, dy=5, fill="#b5d99c", label="4-DSP drain\n256 cycles", back_dashed=True, sans=True)
d.stack3d(530, 415, 140, 60, n=4, dx=5, dy=5, fill=P_MEM, label="2 partial-y\nbuffers (36 b)", back_dashed=True, sans=True)
d.ob(700, 225, 130, 250, f"stall sources\n\n• DRAM data late\n• bank not drained\n  (STALL_SCALE:\n  {N['N3.0']['stall_scale_cyc']:.0f} cyc / token)\n• no unit left\n  (matrix end)", fill="#ffffff", sans=True, size=12, align="left", extra="spacingLeft=6;")
d.ob(400, 520, 430, 80, "Tile-end reduce 4 rows/cycle (256 cyc), overlapped except the last tile.\nPartial-y buffer reuse violations: 0 (two buffers suffice).", fill="#ffffff", sans=True, size=12)
# ---------- memory (blue)
d.region(880, 60, 360, 560, P_MEM)
zs(890, 66, "Memory subsystem (PS)", 15, w=340, bold=True, sans=True)
d.dellipse(895, 100, 330, 80, "S_AXI_HP0 … HP3_FPD  (128 b, 4 GB/s each)", dashed="4 3")
d.ob(900, 200, 320, 50, "PS slices bursts > 16 beats; issuing capability ≤ 16", fill=P_MEM, sans=True, size=12)
d.ob(900, 265, 320, 50, "FPD switch → DDRC ports  (latency L, 300 ns nominal)", fill=P_MEM, sans=True, size=12)
d.ob(900, 330, 320, 60, f"DDRC: FCFS, 16.2 GB/s sustained (84.5 % of 19.2, Li et al.)\n+ {R['pen_ns']:.1f} ns per run start (Run-3 calibrated)", fill=P_MEM, sans=True, size=12)
DD = d.dellipse(960, 410, 200, 70, "DDR4-2400 ×64\n4 GB", dashed="1 0", sw=2, fill="#ffffff")
d.ob(900, 500, 320, 100, "4 ports × 4 GB/s = 16 GB/s ≈ DRAM sustained 16.2 GB/s:\nthe KV260 is balanced, so every DRAM\ninefficiency of a sparse plan shows up in time\n(8 slices: only −0.8 %).", fill="#ffffff", sans=True, size=12)
d.hollow((352, 140), (395, 140)); d.hollow((833, 140), (893, 140)); d.hollow((893, 300), (833, 300), fill="#bcd6ee")
d.separator(365, 60, 640); d.separator(865, 60, 640)
d.itlabel(60, 625, 260, "per matrix"); d.itlabel(470, 625, 300, "per work unit (one scale group)"); d.itlabel(930, 625, 260, "per 256-B read")
# ---------- legend + embedded heat map + result strip
d.legend6(1260, 70, [(P_FRONT, "Front-end"), (P_EXEC, "Execution\n(slices)"), (P_MEM, "Memory\nsubsystem"), (P_ORANGE, "Queues")], w=120, h=46, gap=10, size=14)
d.image(1255, 300, 330, 120, os.path.join(SIM, "R9_3_outstanding.png"))
zs(1255, 424, "O × L efficiency (R9.3, real plot): O ≥ 8 needed at 300 ns, 16 at ≥ 500 ns", 11, w=330, align="left", h=36, sans=True)
rows = [("dense INT4", "D4"), ("nested N3.0", "N3.0"), ("nested N3.5", "N3.5"), ("{4,skip} S2.5", "S2.5")]
d.ob(20, 680, 1220, 200, "", fill="#ffffff")
zs(30, 686, "Result per token, Qwen3-0.6B, real plans of 8 tokens, nominal DRAM [sim, engine only, VU excluded]", 14, w=1200, align="left", bold=True, sans=True)
hdr = ["point", "MB layers", "layers ms", "port util", "+ INT8 head tok/s", "+ INT4 head tok/s"]
for c, h in enumerate(hdr): zs(40 + c * 195, 716, h, 13, w=190, align="left", bold=True, sans=True)
for r_, (nm, p) in enumerate(rows):
    v = N[p]; vals = [nm, f"{v['MB']:.0f}", f"{v['ms_mean']:.2f}", f"{v['port_util']:.2f}", f"{v['tok_s_lm_int8']:.1f}", f"{v['tok_s_lm_int4']:.1f}"]
    for c, s in enumerate(vals): zs(40 + c * 195, 744 + r_ * 30, s, 13, w=190, align="left", sans=True, bold=(p == "N3.0"))
zs(1255, 690, f"LM head INT8: {N['lm_int8']['ms']:.2f} ms\n= {100*N['lm_int8']['ms']/(N['lm_int8']['ms']+N['N3.0']['ms_mean']):.0f} % of an N3.0 token", 14, w=330, h=60, align="left", sans=True, color=ORANGE, bold=True)
zs(20, 900, "Figure R9.1 (format F6, CPU-microarchitecture). The cycle-level model of the KV260 build: the front-end plans once per matrix, 4 slices claim scale-group units "
     "and stream 256-B reads through their HP ports into a shared DDR4 controller; numbers are simulated on real Qwen3-0.6B plans.", 12, w=1560, align="left", h=40)
d.save(os.path.join(ROOT, "diagrams", "daily", "R9_1_KV260_Cycle_Model_F6.drawio")); print("ok")
