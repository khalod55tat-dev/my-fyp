"""Figure R25.1 (format F4, loop / agent flow, Zafri Fig 3.2 style): the Run-25 A-QED-style formal loop.
Long-dashed environment box = the symbolic environment (anyconst tier matrix / plan / descriptor fields, anyseq
handshakes with a fairness limit); maze icon = the RTL copies under test (planner A + B miter, dispatcher, AGU);
agent icon = the solver (ABC bmc3 via SymbiYosys); State / Reward / Actions loop drawn with thin lines; before -> after
grids = a real counterexample (Run-22 planner, cycles x signals) and the fixed RTL. Right: the A-QED2-style
decomposition planner -> dispatcher -> AGU (each block's guarantees are the next block's assumptions).
Embedded chart R25_2 (results of every job) [formal, bounded].
usage (repo root): python3 tools/runs/r25_fig1.py -> diagrams/daily/R25_1_AQED_Formal_Loop_F4.drawio"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-15_run25_formal_aqed")
A = json.load(open(os.path.join(SIM, "analysis.json")))
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
def st(j): return A.get(j, {}).get("status", "n/a")
def cx(j): return A.get(j, {}).get("cex_steps", "-")
d = ZR("R25_1_AQED_Formal_Loop_F4", 1700, 1520)
d.zt(20, 6, "Run 25: A-QED-style bounded proofs of the BitSieve replay control (planner, dispatcher, AGU) — format F4", 20, w=1660, align="left", bold=True)
Y = 60
# ---------------- environment (long-dashed)
d.ob(30, Y + 40, 330, 560, "", fill="none", dashed="10 6", sw=1.5)
d.zt(30, Y + 10, "Symbolic environment (assumptions only)", 15, w=330, align="left", bold=True)
d.zt(45, Y + 55, "tier matrix ($anyconst): every pattern", 12, w=300, align="left")
pat = [0, 1, 1, 0, 2, 2, 1, 0, 0, 1, 0, 1, 2, 0, 0, 1]
d.grid(55, Y + 80, 2, 8, cell=14, gap=2, color=lambda r, c: ["#ffffff", "#23407a", ORANGE][pat[r * 8 + c]], stroke="#999999")
d.zt(200, Y + 80, "skip / 4-b / hi\n2 groups × G", 11, w=150, h=34, align="left")
d.zt(45, Y + 125, "mode M0/M1/M3, θ 0–7, d_in, n_tiles,\nbases, entries (well-formed)", 12, w=300, h=36, align="left")
d.zt(45, Y + 175, "handshakes ($anyseq): valid / ready,\nARREADY, grants, completions", 12, w=300, h=36, align="left")
for k in range(10):
    d.ob(55 + k * 26, Y + 222, 20, 20, "", fill=("#23407a" if (k * 7) % 3 else "#ffffff"), stroke="#999999")
d.zt(45, Y + 248, "fairness: a stall lasts ≤ STALL cycles", 11, w=300, align="left", italic=True)
d.zt(45, Y + 285, "symbolic index J, column C, group Q\n(one check covers every word / column)", 12, w=300, h=36, align="left")
d.tri((360, Y + 320), (400, Y + 320), "")
# ---------------- maze = RTL copies, agent = solver
MZ = d.ob(450, Y + 380, 74, 74, ""); d.icon_maze(455, Y + 385, 64)
d.zt(400, Y + 460, "RTL under test\nplanner A ‖ planner B (miter)\ndispatcher · AGU", 12, w=180, h=52)
AG = d.ob(450, Y + 110, 74, 74, ""); d.icon_agent(455, Y + 115, 64)
d.zt(400, Y + 190, "solver: ABC bmc3\n(SymbiYosys 0.33)", 12, w=180, h=36)
d.tl(MZ, "l", AG, "l", pts=[(420, Y + 417), (420, Y + 147)], sw=1.5)
d.zt(430, Y + 250, "State:\nunrolled\ncycles", 12, w=110, h=52, align="left")
d.tl(AG, "r", MZ, "r", pts=[(560, Y + 147), (560, Y + 417)], sw=1.5)
d.zt(566, Y + 230, "Actions:\nchoose inputs\nand timing", 12, w=110, h=52, align="left")
d.zt(566, Y + 300, "Reward:\nan assertion\nfails?", 12, w=110, h=52, align="left", color=MAROON)
# ---------------- properties box
d.ob(690, Y + 40, 330, 330, "", fill="#ffffff")
d.zt(700, Y + 46, "Checked properties", 14, w=310, align="left", bold=True)
props = ["FC  J-th word of copy A = J-th word of copy B\n     (plan independent of back-pressure)",
         "RB  done within BOUND cycles of start",
         "SAC every word well-formed, runs maximal,\n     each non-skip column read exactly once",
         "D   each (tile, unit) granted once, in order,\n     only when complete; ping-pong window",
         "A   reads ≤ 16 beats, never cross 4 KB,\n     contiguous, unit_end on the last read"]
for k, p in enumerate(props):
    d.zt(705, Y + 80 + k * 56, p, 11.5, w=310, h=50, align="left")
d.tl((690, Y + 120), None, (528, Y + 120), None, sw=1.2, dashed=True)
# ---------------- before -> after (real counterexample)
d.zt(30, Y + 625, f"Before → after: Run-22 planner (pre-Astra), counterexample of {cx('fv_planner_bp_pre')} cycles", 13, w=640, align="left", bold=True)
CE = json.load(open(os.path.join(SIM, "cex_planner_pre.json")))   # real trace values (formal/vcd -> vcd_rows.py)
sig = [("t_valid", "t_valid_a"), ("p_valid", "p_valid_a"), ("p_ready", "pr_a"), ("done", "done_a"), ("busy", "busy_a")]
cyc = len(CE["done_a"]); dcy = CE["done_a"].index(1) if 1 in CE["done_a"] else 0
for r, (s, k) in enumerate(sig):
    d.zt(30, Y + 660 + r * 20, s, 11, w=70, align="left")
    d.grid(100, Y + 662 + r * 20, 1, cyc, cell=14, gap=2, color=lambda rr, c, v=CE[k]: ("#23407a" if v[c] else "#ffffff"), stroke="#999999")
d.ob(100 + dcy * 16 - 2, Y + 656, 18, 104, "", fill="none", stroke=ORANGE, sw=2)
d.zt(100, Y + 765, "real counterexample (ABC): done pulses and busy drops\nwhile a Plan RAM word is still valid and refused", 11, w=330, h=32, align="left", color=MAROON)
d.tri((350, Y + 710), (400, Y + 710), "")
d.ob(410, Y + 650, 250, 120, f"fixed RTL (Astra port 3, Run 23):\nno counterexample\nbp (back-pressure): {st('fv_planner_bp')}, depth 32\nfc (2 copies): {st('fv_planner_fc')}\nsac (always ready): {st('fv_planner_sac')}, depth 44", fill="#ffffff", size=11)
# ---------------- decomposition (A-QED2 style)
DX = 1060
d.ob(DX, Y + 40, 610, 740, "", fill="none", dashed="10 6", sw=1.5)
d.zt(DX + 10, Y + 46, "Decomposition: each block's guarantees = the next block's assumptions", 14, w=590, align="left", bold=True)
blocks = [("bs_planner", "fv_planner_sac", "G = 8, 1–2 groups; FC with 2 copies", "Plan RAM words: well-formed, maximal runs,\ngroup_end / last correct, every column once"),
          ("bs_dispatch", "fv_dispatch_main", "S = 4, MAXU = 32, 0–3 units, 1–3 tiles", "each (tile, unit) once, in order, complete,\nwindow τ ≤ tiles_done + 1, offsets exact"),
          ("bs_agu", "fv_agu_main", "OUT = 16, PF = 0, 1–2 units", "every entry read once and fully,\n≤ 16 beats, no 4 KB crossing, unit_end once")]
for k, (b, j, cfg, g) in enumerate(blocks):
    yy = Y + 90 + k * 225
    d.stack3d(DX + 30, yy, 200, 110, n=(2 if k == 0 else 1), dx=8, dy=8, fill="#ffffff", back_dashed=True, label=f"{b}\n{cfg}", size=11)
    d.ob(DX + 270, yy, 320, 110, g, fill="#ffffff", size=11)
    ok = st(j); col = TEAL_D if ok in ("PASS", "BOUNDED") else MAROON
    d.zt(DX + 270, yy + 114, f"{j}: {ok}" + (f" (to depth {A[j].get('frames')})" if ok == "BOUNDED" else ""), 11, w=320, align="left", color=col, bold=True)
    d.tl((DX + 230, yy + 55), None, (DX + 270, yy + 55), None, sw=1.2)
    if k < 2: d.barrow((DX + 430, yy + 135), (DX + 430, yy + 222), width=16)
d.zt(DX + 30, Y + 760, "Run-22 bugs found again: planner done before the last word (bp_pre), empty plan hangs (dispatch pre)", 11, w=580, align="left", color=MAROON)
# ---------------- chart
d.image(30, Y + 810, 1640, int(1640 * 5.6 / 14), os.path.join(SIM, "R25_2_formal_results.png"))
d.zt(20, Y + 1475 - 40, "Figure R25.1 (format F4). Run 25 formal loop: a symbolic environment (dashed) drives the RTL (maze) and the solver (agent) "
     "searches every input and timing up to the bound for an assertion that fails; a failure comes back as a counterexample trace "
     "(before → after: the Run-22 planner bug and the fixed RTL). Right: the three replay-control blocks checked separately, chained by "
     "assume-guarantee. Chart: every job's result and time, counterexample lengths [formal, bounded].", 12, w=1660, h=70, align="left")
d.save(os.path.join(OUT, "R25_1_AQED_Formal_Loop_F4.drawio")); print("ok")
