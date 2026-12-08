"""R12.1 (Run 12): the pre-RTL verification harness, reference format F6 (CPU-microarchitecture, pastel regions, Calibri).
Pink (left) = golden model + vector files; yellow (middle) = the DUT slot (today the SystemVerilog reference, from ~12 Dec the
RTL): 4 slices, STREAM staging + in-order VU FIFO, reduce + top-K tracker; blue (right) = the randomised AXI read-slave BFM
for HP0-3 with its knobs, protocol checks and fault injection. Run-12 additions in orange. Embedded: the real R12_4 chart.
Numbers: sv/sv_results.txt, head_results.json, tracker_timing.json [sim / meas]."""
import os, sys, json, re
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-08_run12_verif_kit")
H = json.load(open(os.path.join(SIM, "head_results.json"))); TT = json.load(open(os.path.join(SIM, "tracker_timing.json")))["table"]
L = open(os.path.join(SIM, "sv", "sv_results.txt")).read().split("\n")
npass = sum(1 for l in L if l.startswith("tb_") and l.endswith("PASS")); nfail = sum(1 for l in L if l.startswith("tb_") and l.endswith("FAIL"))
d = ZR("R12_1_Verification_Harness_F6", 1600, 1080)
def zs(*a, **k):
    r = d.zt(*a, **k); c = list(d.cells[-1]); c[7] = c[7].replace(F, SANS); d.cells[-1] = tuple(c); return r
zs(20, 8, "Pre-RTL verification kit (Run 12): golden model → vector files → clocked testbench with a randomised AXI BFM", 20, w=1500, align="left", bold=True)
# ---- pink: golden model
d.region(20, 60, 330, 600, P_FRONT); zs(30, 66, "Golden model (Python)", 15, w=310, bold=True)
d.ob(40, 100, 290, 70, "model/golden/bitsieve_a3.py\nfront-end · planner · dispatch · AGU ·\nrouter · lanes · drain · reduce (Run 8)", fill="#ffffff", sans=True, size=11)
d.ob(40, 185, 290, 80, "Run 12 additions:\nagu16()  16-beat AXI reads\nstream_reads() / stream_fifo()  mode 2\ntopk_key() / topk_tracker()", fill=P_ORANGE_L, sans=True, size=11)
for k, t in enumerate(("desc · ddr", "axi16.hex", "reads · vufifo", "y · topk", "acc · ypart · y")):
    d.vbox(45 + k * 56, 285, 46, 210, t, fill="#ffffff", dashed=(k in (1, 2, 3)), size=12)
d.trap(50, 510, 270, 60, "$readmemh vector files\n(FORMAT.md + FORMAT_RUN12.md)", fill=P_ORANGE, size=12)
d.ob(40, 585, 290, 60, "real Qwen3-0.6B data: 3 engine cases (Run 8),\nlayer-13 K cache, LM-head screen (Run 12)", fill="#ffffff", sans=True, size=11)
# ---- yellow: DUT slot
d.region(380, 60, 560, 600, P_EXEC); zs(390, 66, "DUT slot  (SV reference now · RTL from ~12 Dec)", 15, w=540, align="left", bold=True)
d.stack3d(660, 110, 230, 80, n=4, dx=6, dy=6, fill="#ffffff", label="slice s: AXI master (16-beat,\n≤ 16 outstanding) · router ·\n64 lanes · drain (STALL_SCALE)", back_dashed=True, sans=True)
d.ob(400, 110, 230, 80, "reduce (36 b, 4 rows/cycle)\n→ y, or → top-K tracker", fill="#ffffff", sans=True, size=12)
d.ob(400, 225, 520, 95, "STREAM (mode 2): read k by slice k mod 4 → per-slice staging, 2 × 256 B →\nin-order drain (k = 0, 1, 2 …), cut-through, 64 B/cycle → VU FIFO\nVU sees the region in address order whatever the port latencies", fill=P_ORANGE_L, sans=True, size=12)
d.ob(400, 340, 520, 105, f"top-K tracker (LM head): uniform-S head → key = y_int (36 b), ties → lower row\nfill K rows · heapify · 4-wide pre-filter vs threshold → insert FIFO (8) →\nBRAM min-heap, ≤ 8 cycles per insert\nreal screens: {TT['uniformS K128 fifoNone c8']['inserts'][0]:.0f} mean / {TT['uniformS K128 fifoNone c8']['inserts'][1]} max replacements per token [sim]", fill=P_ORANGE_L, sans=True, size=12)
d.dellipse(400, 465, 520, 80, "scoreboard: AR list = agu16 · beats in order · RLAST · acc / partial y (tile 0) ·\nreduced y (all tiles) · VU words · top-K rows + keys", dashed="2 2", size=12)
d.ob(400, 565, 520, 75, f"Regression (run_sv.sh, Icarus 12): {npass} PASS, {nfail} FAIL lines;\nevery FAIL is a planted fault (swapped beats, flipped bit, early RLAST, wrong tie rule)", fill="#ffffff", sans=True, size=12, bold=True)
# ---- blue: BFM
d.region(970, 60, 330, 600, P_MEM); zs(980, 66, "AXI read-slave BFM (HP0…HP3)", 15, w=310, bold=True)
d.dellipse(985, 100, 300, 60, "4 ports · single ID · in-order beats", dashed="4 3")
d.ob(990, 175, 290, 115, "random knobs per run (+SEED):\nARREADY p_ar % · latency [lmin, lmax]\nRVALID gaps p_rv % · RREADY p_rr %\nprofiles: ideal / nominal / harsh / O = 4", fill="#ffffff", sans=True, size=12)
d.ob(990, 305, 290, 95, "protocol checks:\nARLEN ≤ 15 · 16-B aligned · no 4 KB crossing\n· outstanding ≤ OUT · RLAST position", fill="#ffffff", sans=True, size=12)
d.ob(990, 415, 290, 80, "fault injection (+FAULT):\n1 swap beats · 2 flip a data bit ·\n3 RLAST one beat early", fill=P_ORANGE_L, sans=True, size=12)
d.stack3d(1005, 520, 250, 50, n=3, dx=6, dy=6, fill="#ffffff", label="DDR image (ddr.hex, 128-b words)", back_dashed=True, sans=True)
d.ob(990, 595, 290, 50, "a stress model, not the PS timing", fill="#ffffff", sans=True, size=12, dashed=True)
d.hollow((345, 300), (395, 300)); d.hollow((965, 150), (915, 150), fill="#bcd6ee", width=14); d.hollow((655, 150), (635, 150), fill=P_ORANGE_L, width=12); d.hollow((965, 270), (925, 270), fill="#bcd6ee", width=14)
d.separator(365, 60, 680); d.separator(955, 60, 680)
d.itlabel(60, 665, 260, "offline, per case"); d.itlabel(540, 665, 260, "per cycle"); d.itlabel(1010, 665, 260, "per AXI read")
d.legend6(1320, 70, [(P_FRONT, "Golden /\nvectors"), (P_EXEC, "DUT slot"), (P_MEM, "BFM"), (P_ORANGE, "new in\nRun 12")], w=120, h=46, gap=10, size=14)
d.ob(1315, 330, 270, 200, "What is checked per run:\n• every AXI read vs agu16()\n• every beat in order, RLAST\n• acc + partial y (tile 0)\n• reduced y, all tiles\n• every 64-B VU word\n• top-K rows + keys", fill="#ffffff", sans=True, size=12, align="left", extra="spacingLeft=8;")
d.image(20, 700, 1000, 330, os.path.join(SIM, "R12_4_axi.png"))
d.ob(1040, 700, 540, 300, "", fill="#ffffff")
zs(1050, 706, "LM-head pass-1 ranking (K = 128) [meas, 768 positions]", 13, w=520, align="left", bold=True)
for c, h in enumerate(("ranking", "KL", "argmax miss")): zs(1055 + c * 170, 738, h, 12, w=170, align="left", bold=True)
for r_, (v, nm) in enumerate((("E", "exact S_i·y_int"), ("F", "fp32 key"), ("N", "y_int only (A3.1)"), ("U", "uniform S (Run 12)"))):
    x = H[f"{v}128"]; vals = [nm, f"{x['kl']:.4f}", f"{100 * (1 - x['rec']):.1f} %"]
    for k, s in enumerate(vals): zs(1055 + k * 170, 768 + r_ * 28, s, 12, w=170, align="left", bold=(v == "U"))
zs(1055, 890, "y_int alone: +21 % KL, FP argmax outside the top-128 at 0.8 % of\npositions (2.7 % at K = 32). Uniform S: +0.3 % KL, 100 % recall,\n+1.2 % weight error; no S_i stream, no FP multiplier.", 12, w=520, h=70, align="left", color=ORANGE, bold=True)
d.zt(20, 1036, "Figure R12.1 (format F6, CPU-microarchitecture). The Run-12 kit: the golden model writes vector files; a clocked SystemVerilog testbench drives the DUT slot (4 slices, STREAM staging, "
     "top-K tracker) against a randomised AXI read-slave BFM for the 4 HP ports and checks every beat, word and output. The same testbenches take the RTL from ~12 Dec.", 12, w=1560, align="left", h=46)
d.save(os.path.join(ROOT, "diagrams", "daily", "R12_1_Verification_Harness_F6.drawio")); print("ok")
