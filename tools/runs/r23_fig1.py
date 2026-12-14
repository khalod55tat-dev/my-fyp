"""Figure R23.1 (format F6, CPU-microarchitecture style, pastel regions): the six Astra-port fixes placed on the
bs_core block diagram (Run 23). Pink = control (bs_ctrl: descriptor checks, RRESP, sticky err); yellow = front-end +
planner (empty pulse, finishing); blue = engine (Plan RAM 4 128 x 32 with one enabled read port, dispatcher plan_empty,
reduce y queue); white = scratchpad ports with sb_ready. Orange accent boxes = the fixes, numbered as in the port notes.
Dashed ellipse = failing-test-first loop. Embedded chart R23_2 (pre / post test matrix + Yosys Plan RAM mapping).
usage (repo root): python3 tools/runs/r23_fig1.py -> diagrams/daily/R23_1_Astra_Port_Fixes_F6.drawio"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-14_run23_astra_port")
A = json.load(open(os.path.join(SIM, "analysis.json")))
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
npre = len(A["pre"]); nfail = sum(1 for v in A["pre"].values() if v["verdict"] != "PASS")
d = ZR("R23_1_Astra_Port_Fixes_F6", 1700, 1480)
d.zt(20, 6, "Run 23: six corner-case fixes ported from the Astra review into bs_core (KV260, 4 slices) — format F6", 20, w=1660, align="left", bold=True)
X, Y = 20, 60
# ---------------- control
d.region(X, Y, 520, 660, P_FRONT)
d.zt(X + 10, Y + 6, "bs_ctrl.sv (A3 §6.7, §7.1)", 15, w=500, align="left", bold=True)
states = ["IDLE", "DESC\n8 words", "START", "RUN", "FLUSH", "DONE\nirq"]
for k, s in enumerate(states):
    d.vbox(X + 20 + k * 80, Y + 45, 70, 80, s, fill=("#ffffff" if k not in (2,) else P_ORANGE_L), size=11)
    if k < 5: d.tl((X + 90 + k * 80, Y + 85), None, (X + 100 + k * 80, Y + 85), None, sw=1.2)
d.tl((X + 215, Y + 125), None, (X + 455, Y + 125), None, pts=[(X + 215, Y + 145), (X + 455, Y + 145)], label="bad descriptor: no start, err", sw=1.2, size=10, sans=True, color=MAROON)
d.ob(X + 20, Y + 175, 480, 150, "⑥ descriptor check in START (normal modes):\nd_in = 0, > 4096 or not a multiple of 128 · n_tiles = 0 or > 4096\nN_hi > N_any · N_any > d_in · M0 with N_hi ≠ 0\nN0 / SC (/ N1) base not 16-B aligned\nSTREAM: n_reads = 0 or start not 256-B aligned\n→ err, DONE + irq, JOBS unchanged, nothing read", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.ob(X + 20, Y + 345, 480, 110, "⑥ bus error: an accepted R beat with RRESP ≠ OKAY\n→ sticky err; every response still drains (no hang);\ny writes of that job discarded; chain stops; irq\n(err cleared by the next bs.cfg)", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.ob(X + 20, Y + 475, 230, 90, "rresp[2s+1:2s] per HP port\n(new bs_core input)", fill="#ffffff", sans=True, size=11)
d.ob(X + 270, Y + 475, 230, 90, "monitor counters (Run 22)\nunchanged; CYC_FRONT now\nstops at FLUSH (empty plan)", fill="#ffffff", sans=True, size=11)
d.zt(X + 20, Y + 585, "Run-22 RTL ran every bad descriptor:\nd_in not a multiple of 128 and n_tiles = 0 hung it", 11, w=480, h=50, align="left", italic=True, color=MAROON)
# ---------------- scratchpad
SX = X + 540
d.region(SX, Y, 300, 660, "#ffffff")
d.zt(SX + 10, Y + 6, "scratchpad (64 KB)", 15, w=280, align="left", bold=True)
d.stack3d(SX + 30, Y + 60, 230, 110, n=2, dx=6, dy=6, fill=P_MEM, back_dashed=True, label="port A (read, 32 b)\ndescriptor + x words", sans=True, size=11)
d.stack3d(SX + 30, Y + 230, 230, 130, n=4, dx=6, dy=6, fill=P_MEM, back_dashed=True, label="port B (write): y_int,\n4 rows per beat\nwrite = sb_we && sb_ready", sans=True, size=11)
d.ob(SX + 30, Y + 400, 230, 110, "④ sb_ready (new input):\nport B may refuse a beat\n(bank conflict, CPU access);\ntested at 70 % / 30 % ready", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.hollow((X + 500, Y + 250), (SX + 30, Y + 110))
# ---------------- front-end + planner
FX = SX + 320
d.region(FX, Y, 400, 300, P_EXEC)
d.zt(FX + 10, Y + 6, "blocks 1–2: bs_frontend + bs_planner", 15, w=380, align="left", bold=True)
d.trap(FX + 20, Y + 45, 160, 56, "front-end\n(4 columns / cycle)", fill=P_ORANGE_L, size=11)
d.ob(FX + 200, Y + 45, 180, 56, "planner: SC / N0 / N1\nentries in group order", fill="#ffffff", sans=True, size=11)
d.tl((FX + 180, Y + 73), None, (FX + 200, Y + 73), None, sw=1.5)
d.ob(FX + 20, Y + 120, 360, 62, "② empty: pulse with done when no entry exists\n(every column skipped, e.g. N_any = 0)", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.ob(FX + 20, Y + 195, 360, 62, "③ finishing: busy until the last entry is accepted,\nthen done (was: done while the word was refused)", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.zt(FX + 20, Y + 265, "cost: +1 cycle per matrix", 11, w=360, align="left", italic=True)
d.hollow((SX + 260, Y + 110), (FX + 20, Y + 70))
# ---------------- engine
EX = FX
d.region(EX, Y + 320, 400, 340, P_MEM)
d.zt(EX + 10, Y + 326, "blocks 3–6: bs_engine", 15, w=380, align="left", bold=True)
d.ob(EX + 20, Y + 360, 175, 110, "①⑤ Plan RAM\n4 128 × 32 b (13-b addr)\nfull → p_ready 0, err\none enabled read port\n→ 9 RAMB18 (was LUTRAM)", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10)
d.ob(EX + 210, Y + 360, 170, 110, "② dispatcher\nplan_empty → plan\ncomplete with 0 units,\ndone; AGUs read nothing", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10)
d.stack3d(EX + 20, Y + 490, 170, 70, n=4, dx=6, dy=6, fill="#ffffff", back_dashed=True, label="4 slices: AGU →\nHP port → lanes", sans=True, size=10)
d.ob(EX + 210, Y + 490, 170, 120, "④ reduce y queue\n4 entries {τ, row, 4×36 b}\nread issued only with a\nreserved slot; empty\nplan → zero rows", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10)
d.tl((FX + 380, Y + 90), None, (EX + 100, Y + 360), None, pts=[(FX + 392, Y + 90), (FX + 392, Y + 345), (EX + 100, Y + 345)], sw=1.5)
d.tl((EX + 210, Y + 600), None, (EX + 14, Y + 600), None, sw=1.5, arrow=False)
d.hollow((EX + 14, Y + 600), (SX + 262, Y + 330))
# ---------------- verification
VX = FX + 420
d.dellipse(VX, Y + 20, 270, 360, "", dashed="4 3")
d.zt(VX + 20, Y + 45, "failing test first", 13, w=230, bold=True)
d.zt(VX + 20, Y + 70, "golden corner-case vectors\n(max plan d_in 4096 = 4 128\nentries, empty plans) +\ntb_core23 (+YBP, +RERR,\n+BAD) + tb_planner_hold\n→ Run-22 RTL snapshot\n→ fix → Run-23 RTL", 11, w=230, h=150)
d.zt(VX + 20, Y + 240, f"{nfail} / {npre} new tests FAIL on\nthe Run-22 RTL (1-tile max\nplan passes by luck); all\nPASS after the port [sim]", 12, w=230, h=80, color=MAROON, bold=True)
d.legend6(VX + 60, Y + 410, [(P_FRONT, "Control"), (P_EXEC, "Front-end"), (P_MEM, "Engine"), (P_ORANGE_L, "Astra fix")], w=150, h=36, gap=8, size=13)
d.separator(SX - 10, Y + 10, Y + 660); d.separator(FX - 10, Y + 10, Y + 660)
d.itlabel(X + 160, Y + 665, 200, "per descriptor"); d.itlabel(SX + 50, Y + 665, 200, "per word"); d.itlabel(FX + 100, Y + 665, 200, "per entry / beat")
d.image(X, Y + 700, 1500, 640 * 1500 // 1500, os.path.join(SIM, "R23_2_fail_first_matrix.png"))
d.zt(X, Y + 1355, "Figure R23.1 (format F6). The six Astra fixes on the bs_core microarchitecture (orange): ① Plan RAM sized for the analytic worst plan, ② empty plans finish with zero rows, "
     "③ the planner retires only after its last word is accepted, ④ the reduce respects y_ready, ⑤ the Plan RAM read becomes one block-RAM port, ⑥ the controller rejects bad descriptors and bus errors. "
     "Chart: each new test on the Run-22 and Run-23 RTL, and the Plan RAM mapping in Yosys.", 12, w=1660, h=60, align="left")
d.save(os.path.join(OUT, "R23_1_Astra_Port_Fixes_F6.drawio")); print("ok")
