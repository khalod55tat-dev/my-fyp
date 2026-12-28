"""Figure R44.1 (Run 44, format F4 loop / agent flow): finding the state that made board-bench cycle counts depend on the
jobs before them. Long-dashed environment box = the Verilator board bench (bs_shell + bs_core, per-job memory streams,
the same 69 synthetic jobs in three orders); maze icon = the bench; agent icon = the search (hypothesis -> RTL variant);
State / Reward / Actions loop; before -> after grids = per-job cycle spread across orders for each RTL variant (seed 1).
Right: the fix and the exact cycle budget. Embedded R44.2. Numbers from sim/2026-12-28_run44_job_state/.
usage (repo root): python3 tools/runs/r44_fig1.py"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-28_run44_job_state"); O = os.path.join(SIM, "order")
A = json.load(open(os.path.join(SIM, "analysis.json")))
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
def rd(f): return {' '.join(l.split()[:2]): int(l.split()[2]) for l in open(f) if l.strip()}
def spread(v, s="1"):
    q = [rd(os.path.join(O, f"v{v}_s{s}_{x}.txt")) for x in ("fwd", "rev", "alone")]
    return [(max(d[k] for d in q) - min(d[k] for d in q)) / min(d[k] for d in q) for k in q[0]]
def scol(e): return "#ffffff" if e == 0 else ("#f9cfa6" if e < 0.01 else (ORANGE if e < 0.03 else MAROON))

d = ZR("R44_1_Job_State_Search_F4", 1720, 1240)
d.zt(20, 6, "Run 44 · Why did the same job take a different number of cycles after other jobs? Search loop and fix (format F4)", 20, w=1680, align="left", bold=True)
Y = 60
d.ob(30, Y + 40, 360, 520, "", fill="none", dashed="10 6", sw=1.5)
d.zt(30, Y + 10, "Environment: Verilator board bench", 15, w=360, align="left", bold=True)
for k, t in enumerate(("bs_shell + bs_core RTL, host = real\ndriver sw/bitsieve.h, no reset between jobs",
                       "4-port DDR model; each job draws from its\nown random stream (seed, case, timing)",
                       "23 synthetic cases (16 tile-height, 3 Run-8,\n4 LM heads) × fast / nominal / harsh = 69 jobs",
                       "orders: list · reversed · each case alone\n(+ a PL reset before every job)")):
    d.ob(50, Y + 60 + k * 70, 320, 56, t, size=11.5)
d.zt(50, Y + 350, "Run 43 symptom: an exact cycle budget gave false\nalarms at h 1 024 after slower FAULT-17 jobs; the CI\nbudget had to use 1.03 × and missed small faults", 11.5, w=330, align="left", h=54, color=MAROON)
d.zt(50, Y + 425, "clue: with a PL reset before every job the spread\nvanished → the state is in the RTL, not in the bench", 11.5, w=330, align="left", h=40, color=NAVY)
d.tri((392, Y + 300), (432, Y + 300), ""); d.zt(395, Y + 262, "Measure →", 12, w=80, align="left")
MZ = d.ob(500, Y + 400, 74, 74, ""); d.icon_maze(505, Y + 405, 64)
d.zt(450, Y + 480, "bench run: cycles of every\njob in every order", 11.5, w=180, h=36)
AG = d.ob(500, Y + 110, 74, 74, ""); d.icon_agent(505, Y + 115, 64)
d.zt(450, Y + 190, "search: which register\nsurvives a job?", 12, w=180, h=36)
d.tl(MZ, "l", AG, "l", pts=[(465, Y + 437), (465, Y + 147)], sw=1.5)
d.zt(470, Y + 260, "State:\nspread\nper job", 12, w=80, h=52, align="left")
d.tl(AG, "r", MZ, "r", pts=[(610, Y + 147), (610, Y + 437)], sw=1.5)
d.zt(616, Y + 215, "Actions:\n1 reset per job\n2 clear bs_replay\n   Plan RAM prr\n3 clear bs_dispatch rr", 12, w=140, h=86, align="left")
d.zt(616, Y + 320, "Reward:\njobs that differ", 12, w=120, h=36, align="left", color=MAROON)
GX = 770
d.ob(GX, Y + 40, 440, 520, "", fill="#ffffff")
d.zt(GX + 10, Y + 46, "Before → after: spread of each of the 69 jobs (seed 1)", 13, w=420, align="left", bold=True)
rows = [("v0 Run-43 RTL", "0"), ("vP Plan RAM\narbiter cleared", "P"), ("vD / v2 dispatcher\nround robin cleared", "2")]
for i, (lab, v) in enumerate(rows):
    sp = spread(v); yy = Y + 90 + i * 130; nd = sum(x > 0 for x in sp)
    d.zt(GX + 10, yy + 18, lab, 11, w=120, h=34, align="left")
    d.grid(GX + 135, yy, 3, 23, cell=11, gap=2, color=lambda r, c, sp=sp: scol(sp[r * 23 + c]), stroke="#999999")
    d.zt(GX + 135, yy + 44, f"{nd} / 69 differ, max {100 * max(sp):.1f} %", 11, w=300, align="left")
    if i < 2: d.tri((GX + 280, yy + 68), (GX + 280, yy + 118), "")
d.zt(GX + 10, Y + 470, "white 0 · light orange < 1 % · orange 1–3 % · maroon ≥ 3 %\n"
     f"seed 2: v0 {A['E1']['v0_s2']['differ']} / 69 (max {A['E1']['v0_s2']['max_pct']} %), v2 0 / 69; v2 = reset per job in 69 / 69 [sim]", 11, w=420, h=40, align="left")
RX = 1240
d.ob(RX, Y + 40, 450, 520, "", fill="none", dashed="10 6", sw=1.5)
d.zt(RX + 10, Y + 46, "Fix and use", 13, w=430, align="left", bold=True)
e2 = A["E2"]
txt = ("Cause: bs_dispatch picks the next slice round robin\nfrom rr; rr kept the last job's value, so the first\n"
       "grants of a job went to other slices after a different\nprevious job. The Plan RAM arbiter's prr has the same\n"
       "pattern but changes no cycle (vP = v0 in every job).\n\n"
       "RTL: rr <= 0 and prr <= 0 at start (every job starts\nfrom the same control state). Results unchanged;\n"
       f"Yosys bs_dispatch 473 → 491 LUT, 10 levels [est].\n\n"
       f"Exact budget (1.00 ×), Run-43 job set, 69 jobs:\n  unchanged RTL: 0 over in list order, reversed,\n  and the 12-job CI subset alone\n"
       f"  FAULT 17: {e2['f17_fwd']['over_hlt1024']} / {e2['n_jobs_hlt1024']} h < 1 024 jobs over,\n  {e2['f17_fwd']['over_h1024']} / {e2['n_jobs_h1024']} false alarms at h 1 024\n"
       f"  smallest overrun {e2['f17_overrun_pct']['min']} %: only an exact\n  budget sees it (1.03 × misses {e2['f17_overrun_pct']['n_below_3pct']} jobs)\n\nCI run.sh: budget now 1.00 × cycles_ref_ci.txt.")
d.zt(RX + 15, Y + 80, txt, 12, w=430, h=340, align="left")
d.ob(20, Y + 590, 1680, 560, "", fill="#ffffff", stroke=GREY)
d.image(40, Y + 600, 1640, 540, os.path.join(SIM, "R44_2_job_state.png"))
d.zt(20, Y + 1155, "F4 rules: long-dashed environment box, drawn agent / maze icons, State / Reward / Actions loop with thin lines, "
     "before → after grids of small squares, triangle-head 'Measure →'; embedded chart R44.2 [sim].", 10, w=1680, align="left", color=GREY)
d.save(os.path.join(OUT, "R44_1_Job_State_Search_F4.drawio")); print("ok")
