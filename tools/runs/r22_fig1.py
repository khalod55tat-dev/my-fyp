"""Figure R22.1 (format F6, CPU-microarchitecture style, pastel regions): RTL block 7 (bs_ctrl) and the first
descriptor-to-y top (bs_core) of BitSieve (Run 22). Pink = control (PCPI commands, FSM, descriptor registers,
monitor counters); yellow = front-end + planner (blocks 1-2) with the new 4-column x / tier write; blue = engine
(blocks 3-6) with the AGU next-entry prefetch register (orange accent); white = scratchpad ports A / B.
Dashed ellipse = verification loop. Embedded chart R22_2 (cycle attribution + prefetch A/B/C).
usage (repo root): python3 tools/runs/r22_fig1.py -> diagrams/daily/R22_1_Ctrl_Core_Top_F6.drawio"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-14_run22_agu_prefetch")
A = json.load(open(os.path.join(SIM, "analysis.json")))
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
E4 = A.get("E4_core", {}); E3 = A.get("E3_real_pf1_vs_run21", {})

d = ZR("R22_1_Ctrl_Core_Top_F6", 1700, 1330)
d.zt(20, 6, "Run 22: RTL block 7 (control FSM, descriptor fetch, monitor counters) + bs_core top: descriptor → x → y_int, all RTL (KV260, 4 slices) — format F6", 20, w=1660, align="left", bold=True)
X, Y = 20, 60
# ---------------- control
d.region(X, Y, 520, 640, P_FRONT)
d.zt(X + 10, Y + 6, "bs_ctrl.sv (A3 §6.7, §7.1–7.3)", 15, w=500, align="left", bold=True)
d.ob(X + 20, Y + 40, 480, 44, "PCPI (custom-0): bs.cfg rs1 → base · bs.run → start chain · bs.wait → busy · bs.stat → counter[rs1]", fill="#ffffff", sans=True, size=11)
states = ["IDLE", "DESC\n8 words", "START\n1 pulse", "RUN\n(blocks run\noverlapped)", "FLUSH\ncounters", "DONE\nirq"]
for k, s in enumerate(states):
    d.vbox(X + 20 + k * 80, Y + 105, 70, 120, s, fill=("#ffffff" if k != 3 else P_EXEC), size=11)
    if k < 5: d.tl((X + 90 + k * 80, Y + 165), None, (X + 100 + k * 80, Y + 165), None, sw=1.2)
d.tl((X + 445, Y + 228), None, (X + 105, Y + 228), None, pts=[(X + 445, Y + 245), (X + 105, Y + 245)], label="w6 ≠ 0: next descriptor (no CPU)", sw=1.2, size=10, sans=True)
d.stack3d(X + 20, Y + 280, 220, 150, n=3, dx=6, dy=6, fill="#ffffff", back_dashed=True, label="", sans=True)
d.zt(X + 28, Y + 285, "descriptor registers w0–w7 (32 B)", 11, w=210, align="left", bold=True)
d.zt(X + 28, Y + 305, "w0 mode, promo, Θ, irq_en\nw1 d_in, n_tiles\nw2–w4 N0 / N1 / SC base\nw5 x_src, y_dst\nw6 next · w7 N_hi, N_any", 11, w=210, h=110, align="left")
d.ob(X + 260, Y + 280, 240, 220, "monitor counters, 64 b\n0 CYC_BUSY   1 CYC_FRONT\n2 BEATS_TOTAL  3 BEATS_PLANNED\n5 AXI_TXN   6 STALL_DRAM\n7 STALL_SCALE  8 SLICE_IDLE\n11 JOBS\n(event popcounts registered\nfirst: 1 cycle late)", fill="#ffffff", sans=True, size=11)
d.zt(X + 20, Y + 450, "RUN ends when the engine is done (reads back,\nevery tile reduced, lanes idle) and the\nfront-end + planner are idle", 11, w=230, h=60, align="left", italic=True, color=MAROON)
d.ob(X + 20, Y + 525, 480, 100, "", fill="#ffffff", dashed=True)
d.zt(X + 28, Y + 530, "checked against the plan [sim]", 12, w=460, align="left", bold=True)
d.zt(X + 28, Y + 552, "BEATS_PLANNED = BEATS_TOTAL = golden beats × jobs,\nAXI_TXN = golden reads × jobs, JOBS = 2 for a\n2-descriptor chain, one irq — in every tb_core run", 11, w=460, h=66, align="left")
# ---------------- scratchpad
SX = X + 540
d.region(SX, Y, 300, 640, "#ffffff")
d.zt(SX + 10, Y + 6, "scratchpad (64 KB)", 15, w=280, align="left", bold=True)
d.stack3d(SX + 30, Y + 60, 230, 120, n=2, dx=6, dy=6, fill=P_MEM, back_dashed=True, label="port A (read, 32 b)\ndescriptor words in DESC,\nx words (4 × int8) in\nfront-end pass 1 / pass 2", sans=True, size=11)
d.stack3d(SX + 30, Y + 230, 230, 150, n=4, dx=6, dy=6, fill=P_MEM, back_dashed=True, label="port B (write): y_int, 4 rows\nper cycle (row + 16k),\nrow r of tile τ at\ny_dst + 1024τ + r;\n4 banks by row[5:4]", sans=True, size=11)
d.ob(SX + 30, Y + 420, 230, 90, "tb: word 0 = descriptor A\n(y_dst 0x0000, next = 8),\nword 8 = descriptor B\n(y_dst 0x8000, irq_en)", fill="#ffffff", sans=True, size=11, dashed=True)
d.hollow((X + 500, Y + 330), (SX + 30, Y + 120))
# ---------------- front-end + planner
FX = SX + 320
d.region(FX, Y, 400, 300, P_EXEC)
d.zt(FX + 10, Y + 6, "blocks 1–2: bs_frontend + bs_planner", 15, w=380, align="left", bold=True)
d.trap(FX + 20, Y + 45, 170, 56, "pass 1 histogram +\nscan, pass 2 tiers\n(4 columns / cycle)", fill=P_ORANGE_L, size=11)
d.ob(FX + 210, Y + 45, 170, 56, "planner: SC / N0 / N1\nentries in group order", fill="#ffffff", sans=True, size=11)
d.tl((FX + 190, Y + 73), None, (FX + 210, Y + 73), None, sw=1.5)
d.ob(FX + 20, Y + 125, 360, 70, "Run 22: the tier FIFO also carries the word's 4 x bytes (t_x)\n→ one 4-column write per tier word into all four\nlane blocks' x / tier RAMs (now 4 banks × 1024 × 10 b)", fill=P_ORANGE, sans=True, size=11)
d.zt(FX + 20, Y + 210, f"first Plan RAM entry at d/4 + 58 + 11 cycles\n(+11 = DESC + START); measured exposed front-end\n(CYC_FRONT) {E4.get('front_pct_mean', 0):.2f} % of a real matrix [sim]", 11, w=370, h=70, align="left")
d.hollow((SX + 260, Y + 110), (FX + 20, Y + 70))
# ---------------- engine
EX = FX
d.region(EX, Y + 320, 400, 320, P_MEM)
d.zt(EX + 10, Y + 326, "blocks 3–6: bs_engine (Runs 20–21)", 15, w=380, align="left", bold=True)
d.ob(EX + 20, Y + 360, 120, 50, "Plan RAM\n4096 × 32 b", fill="#ffffff", sans=True, size=11)
d.stack3d(EX + 160, Y + 360, 220, 110, n=4, dx=6, dy=6, fill="#ffffff", back_dashed=True, label="", sans=True)
d.zt(EX + 166, Y + 364, "slice s (× 4): AGU → HP port s", 11, w=210, align="left", bold=True)
d.ob(EX + 170, Y + 390, 95, 70, "FETCH WAIT\nLOAD PREP\nISSUE", fill="#ffffff", sans=True, size=10)
d.ob(EX + 275, Y + 390, 95, 70, "PF option: next\nentry read ahead\n(Run 22: no gain,\noff by default)", fill=P_ORANGE, sans=True, size=10)
d.ob(EX + 20, Y + 490, 360, 60, "router → 64 lanes + 4-DSP drain → partial y\n→ 4-way reduce → y_tile, tiles_done", fill="#ffffff", sans=True, size=11)
d.tl((EX + 90, Y + 410), None, (EX + 90, Y + 490), None, sw=1.2)
d.tl((FX + 380, Y + 90), None, (EX + 80, Y + 360), None, pts=[(FX + 392, Y + 90), (FX + 392, Y + 340), (EX + 80, Y + 340)], sw=1.5)
d.zt(FX + 270, Y + 270, "Plan RAM writes →", 10, w=115, align="right")
d.zt(EX + 20, Y + 560, f"prefetch on real matrices: port utilisation {E3.get('util_pf0_mean', 0):.3f} → {E3.get('util_pf1_mean', 0):.3f};\n"
     "the entry change was never the bottleneck (16 reads outstanding)", 11, w=370, h=50, align="left", color=MAROON)
d.hollow((EX + 20, Y + 525), (SX + 260, Y + 300))
# ---------------- verification
VX = FX + 420
d.dellipse(VX, Y + 20, 270, 330, "", dashed="4 3")
d.zt(VX + 20, Y + 45, "verification loop", 13, w=230, bold=True)
d.zt(VX + 20, Y + 70, "golden tiers / plan / y.hex\n(Run-8, relocated,\n48 + 3 real Qwen3 matrices,\nSTREAM) → tb_core.sv:\nonly the scratchpad and the\nHP ports (random AXI BFM)\nare modelled", 11, w=230, h=140)
sv = A.get("core_results") or {}
d.zt(VX + 20, Y + 225, f"{sv.get('PASS','?')} tb_core runs PASS\n{sum(1 for f in sv.get('faults', []) if f[1] == 'DETECTED')} / {len(sv.get('faults', []))} planted control faults FAIL", 12, w=230, h=50, color=MAROON, bold=True)
d.legend6(VX + 60, Y + 380, [(P_FRONT, "Control"), (P_EXEC, "Front-end"), (P_MEM, "Engine")], w=150, h=40, gap=10, size=13)
d.separator(SX - 10, Y + 10, Y + 640); d.separator(FX - 10, Y + 10, Y + 640)
d.itlabel(X + 160, Y + 645, 200, "per descriptor"); d.itlabel(SX + 50, Y + 645, 200, "per word"); d.itlabel(FX + 100, Y + 645, 200, "per column / beat")
d.image(X, Y + 680, 1500, 493, os.path.join(SIM, "R22_2_attribution_prefetch.png"))
d.zt(X, Y + 1185, "Figure R22.1 (format F6). The controller fetches a chained descriptor from the scratchpad, starts the front-end, planner and engine on one pulse and lets them overlap; "
     "the front-end now writes x and the tier code of 4 columns per cycle into the lane blocks, y_int goes back to the scratchpad, and the monitor counters reproduce the plan's byte count. "
     "Chart: where the engine's port cycles go, and why the AGU prefetch changes nothing.", 12, w=1660, h=60, align="left")
d.save(os.path.join(OUT, "R22_1_Ctrl_Core_Top_F6.drawio")); print("ok")
