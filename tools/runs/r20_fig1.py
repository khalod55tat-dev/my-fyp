"""Figure R20.1 (format F6, CPU-microarchitecture style, pastel regions): RTL blocks 3-4 of BitSieve (Run 20).
Yellow = Plan RAM + dispatcher (unit table snooped from the planner writes, round-robin grants, ping-pong window).
Blue = 4 stacked replay slices: AGU (FETCH -> LOAD -> PREP -> ISSUE, 4 KB splitter, <= 16 outstanding) -> AXI HP port ->
router (tag FIFO, beat labels) -> lanes (next blocks). Pink = STREAM merge (2 x 256 B staging per slice) -> VU FIFO.
Worked example (golden agu16 on a relocated region): one N0 entry cut into 16-beat reads, a 13-beat read at 4 KB and a 3-beat tail.
Dashed ellipse = verification loop. Embedded chart R20_2.
usage (repo root): python3 tools/runs/r20_fig1.py -> diagrams/daily/R20_1_RTL_Replay_AGU_Router_F6.drawio"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
sys.path.insert(0, os.path.join(ROOT, "model", "golden")); import bitsieve_a3 as G
SIM = os.path.join(ROOT, "sim", "2026-12-12_run20_rtl_replay")
A = json.load(open(os.path.join(SIM, "analysis.json")))
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
lay = dict(N0_base=0x130, N1_base=0, SC_base=0, n_tiles=1, d_in=256, n_groups=2)
ex = G.agu16((G.REG_N0, 6, 2, 3, 0, 0, 0), 0, lay)          # N0 run: columns 6-7, region moved to 0x130
d = ZR("R20_1_RTL_Replay_AGU_Router_F6", 1700, 1340)
d.zt(20, 6, "Run 20: RTL blocks 3–4 — dispatcher, replay AGU + 4 KB splitter, stream router, STREAM merge (KV260, 4 HP ports) — format F6", 20, w=1650, align="left", bold=True)
X, Y = 20, 60
# ---------------- Plan RAM + dispatcher
d.region(X, Y, 400, 600, P_EXEC)
d.zt(X + 10, Y + 6, "Plan RAM + bs_dispatch.sv (A3 §6.2–6.3)", 15, w=380, align="left", bold=True)
d.ob(X + 20, Y + 45, 360, 40, "from bs_planner: one Plan RAM word per cycle", fill="#ffffff", sans=True, size=11)
PR = d.trap(X + 30, Y + 110, 140, 56, "Plan RAM\n4 096 × 32 b", fill=P_ORANGE, size=12)
d.tl((X + 100, Y + 85), None, (X + 100, Y + 110), None, sw=1.5)
d.ob(X + 200, Y + 105, 180, 66, "unit table (snoop):\nfirst entry of each unit,\nunit ready at group_end", fill="#ffffff", sans=True, size=11, dashed=True)
d.tl((X + 290, Y + 85), None, (X + 290, Y + 105), None, sw=1.2)
d.ob(X + 20, Y + 200, 170, 96, "read arbiter\nround robin, 1 entry\nper cycle, data next\ncycle (shared port)", fill="#ffffff", sans=True, size=11)
d.tl((X + 100, Y + 166), None, (X + 100, Y + 200), None, sw=1.5)
d.ob(X + 205, Y + 200, 175, 150, "grant logic\nnext unit (tile-major)\n→ first slice asking\n(look-ahead claim)\nwindow: τ ≤ tiles_done+1\ntile offsets by adding\nd_in·512 / d_in·8", fill="#ffffff", sans=True, size=11)
d.tl((X + 290, Y + 171), None, (X + 290, Y + 200), None, sw=1.5)
d.zt(X + 20, Y + 365, "fix found by the testbench: a slice granted last\ncycle still shows req → masked (double grant\nlost a unit of tile 1 in the first version)", 11, w=360, h=60, align="left", italic=True, color=MAROON)
d.ob(X + 15, Y + 440, 370, 145, "", fill="#ffffff", dashed=True)
ov = A.get("overlap", {}); ra = A.get("real_first_ar", {})
d.zt(X + 22, Y + 446, "measured in the RTL [sim]", 12, w=350, align="left", bold=True)
d.zt(X + 22, Y + 470, f"first read {ra.get('min','?')}–{ra.get('max','?')} cycles after the matrix start\n(plan written at 50 % rate in parallel)\n"
     f"reads before the plan was complete: {ov.get('first_ar_before_plan_done','?')} / {ov.get('cases','?')} runs\n"
     f"Plan RAM port conflicts ≤ {100*A.get('real_pr_wait_max_frac',0):.2f} % of cycles", 11, w=360, h=110, align="left")
# ---------------- slices
SX = X + 420
d.region(SX, Y, 760, 600, P_MEM)
d.zt(SX + 10, Y + 6, "4 replay slices: bs_agu.sv + bs_router.sv (A3 §6.3–6.4)", 15, w=600, align="left", bold=True)
d.hollow((X + 380, Y + 270), (SX + 20, Y + 110))
d.stack3d(SX + 20, Y + 50, 220, 150, n=4, dx=8, dy=8, fill="#ffffff", label="", back_dashed=True, sans=True, size=11)
d.zt(SX + 28, Y + 55, "AGU (per slice)", 12, w=200, align="left", bold=True)
for k, t in enumerate(("FETCH", "LOAD", "PREP", "ISSUE")):
    d.vbox(SX + 30 + k * 52, Y + 85, 44, 100, t, fill=P_MEM, dashed=(t in ("LOAD", "PREP")), size=10)
d.zt(SX + 20, Y + 236, "addr = tile base + col·512 (SC: g·1024)\nlen = min(16, beats left, beats to 4 KB)\n≤ 16 outstanding; tag pushed per read", 11, w=240, h=60, align="left")
DD = d.dellipse(SX + 300, Y + 70, 150, 90, "PS DDR4\nAXI HP0–3\n(random BFM)", dashed="1 0", sw=2, fill="#ffffff")
d.tl((SX + 248, Y + 105), None, DD, "l", sw=2.5)
d.zt(SX + 250, Y + 82, "AR", 11, w=40, bold=True)
d.stack3d(SX + 500, Y + 50, 230, 150, n=4, dx=8, dy=8, fill="#ffffff", label="", back_dashed=True, sans=True, size=11)
d.zt(SX + 508, Y + 55, "router (per slice)", 12, w=200, align="left", bold=True)
d.ob(SX + 515, Y + 85, 90, 100, "tag\nFIFO 16\n{τ, end,\nlen, reg,\noffset}", fill=P_ORANGE, sans=True, size=10)
d.ob(SX + 615, Y + 85, 100, 100, "beat label\noff = tag + bi\nSC: row\nN0/N1: col,\nplane, beat", fill="#ffffff", sans=True, size=10)
d.tl(DD, "r", (SX + 500, Y + 115), None, sw=2.5)
d.zt(SX + 452, Y + 92, "R", 11, w=40, bold=True)
d.zt(SX + 500, Y + 236, "in-order R (single ID): no tag RAM;\nRREADY = output register free;\nerr if RLAST ≠ beat len−1", 11, w=240, h=60, align="left")
# worked example
d.ob(SX + 20, Y + 305, 540, 160, "", fill="#ffffff")
d.zt(SX + 28, Y + 310, "worked example (golden agu16): N0 run, columns 6–7\n(1 024 B), N0 region moved to 0x130 (shift set)", 12, w=520, h=36, align="left", bold=True)
cx = SX + 35
for (a, nb) in ex:
    w = max(40, nb * 5)
    d.ob(cx, Y + 352, w, 44, f"{a:#x}\n{nb} beats", fill=(P_ORANGE if nb < 16 else P_MEM), sans=True, size=10)
    cx += w + 8
d.zt(SX + 28, Y + 400, "reads start mid-chunk (beat 3 of a 256-B chunk), so one read carries the end of plane P0 and the start of P1:\nthe router labels each beat from tag offset + beat counter. 0xf30 + 13 beats = 0x1000 → the splitter cuts that read to 13 beats at the 4 KB boundary; the entry ends with a 3-beat read.", 10, w=525, h=62, align="left")
d.trap(SX + 560, Y + 475, 150, 50, "lanes + scale\n(blocks 5–6, next)", fill="#ffffff", size=11)
d.tl((SX + 665, Y + 200), None, (SX + 635, Y + 475), None, sw=2)
d.zt(SX + 20, Y + 480, "beats to the lanes: kind (SC / operand), plane type, column, beat (row block),\nSC row, tile τ (partial-y buffer), group end (bank swap + drain)", 11, w=520, h=50, align="left")
# ---------------- STREAM merge
MX = SX + 780
d.region(MX, Y, 460, 300, P_FRONT)
d.zt(MX + 10, Y + 6, "bs_stream_merge.sv (STREAM, A3 §6.4)", 15, w=440, align="left", bold=True)
d.stack3d(MX + 20, Y + 50, 180, 80, n=4, dx=6, dy=6, fill="#ffffff", label="staging 2 × 256 B\nper slice (LUTRAM,\n4 banks × 8 words)", back_dashed=True, sans=True, size=10)
VQ = d.trap(MX + 270, Y + 60, 150, 56, "VU FIFO\n64 B / cycle", fill=P_ORANGE, size=12)
d.tl((MX + 206, Y + 90), None, (MX + 270, Y + 88), None, sw=2)
d.zt(MX + 20, Y + 150, "read k from slice k mod 4; drain in global order\nk = 0, 1, 2 …, word w once beats 4w … 4w+3 are in\n→ the VU sees K / V / head rows in address order", 11, w=420, h=60, align="left")
s = A.get("stream", {})
d.zt(MX + 20, Y + 220, "VU words per cycle [sim]: " + ", ".join(f"{k.replace('stream_','')} {v:.2f}" for k, v in s.items()), 11, w=430, h=40, align="left", color=MAROON)
d.hollow((SX + 735, Y + 140), (MX + 20, Y + 90))
d.legend6(MX + 300, Y + 320, [(P_EXEC, "Plan /\ndispatch"), (P_MEM, "Replay\nslices"), (P_FRONT, "STREAM")], w=120, h=44, gap=10, size=12)
# verification loop
d.dellipse(MX, Y + 320, 290, 280, "", dashed="4 3")
d.zt(MX + 25, Y + 340, "verification loop", 13, w=240, bold=True)
bs = A.get("by_set", {}); npass = A.get("n_pass", 0); nrun = A.get("n_runs", 0)
d.zt(MX + 25, Y + 365, f"golden plan/agu16/run_matrix\n→ reads.hex, y.hex (Run-8, relocated,\n48 real Qwen3 matrices, STREAM)\n→ tb_replay.sv + Run-12 AXI BFM\nreads, labels, units, y", 11, w=240, h=110)
d.zt(MX + 25, Y + 480, f"{npass} / {nrun} runs PASS\n{A.get('fault_detected','?')} / 6 planted faults FAIL", 12, w=240, h=50, color=MAROON, bold=True)
d.separator(X + 410, Y + 10, Y + 600); d.separator(SX + 770, Y + 10, Y + 600)
d.itlabel(X + 120, Y + 605, 200, "per matrix"); d.itlabel(SX + 260, Y + 605, 240, "per unit / per read"); d.itlabel(MX + 120, Y + 605, 220, "per stream")
d.image(X, Y + 650, 1180, 373, os.path.join(SIM, "R20_2_util_rtl_vs_run12.png"))
st = A.get("synth_total_4slices", {})
d.zt(X + 1200, Y + 660, f"Yosys 0.33 estimate [est, not Vivado]: 4 × (AGU + router) + dispatcher + merge ≈ {st.get('LUT','?')} LUT / {st.get('FF','?')} FF "
     f"({st.get('LUT_pct_XCK26','?')} % of the XCK26 LUTs) + 4 RAMB36 for the Plan RAM. Non-adder logic ≤ 9 LUT levels; the AGU's longest paths "
     f"(13) are plain 32-bit additions, which Vivado maps to CARRY8 chains. The STREAM staging moved from flops (16 k FF) to LUTRAM.", 12, w=460, h=200, align="left")
d.zt(X, Y + 1035, "Figure R20.1 (format F6). The replay side of the KV260 engine up to the lanes: the dispatcher hands whole scale-group units to whichever slice asks first, "
     "each slice's AGU turns Plan RAM entries into 16-beat AXI reads (cut at 4 KB), and its router labels every returning beat for the lanes; STREAM descriptors bypass the lanes through the merge into the VU FIFO.", 12, w=1650, h=50, align="left")
d.save(os.path.join(OUT, "R20_1_RTL_Replay_AGU_Router_F6.drawio")); print("ok", ex)
