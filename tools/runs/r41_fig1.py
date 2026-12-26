"""Figure R41.1 (format F6, CPU-microarchitecture style, pastel regions): the tile height h in the RTL (Run 41).
Left: descriptor + bs_ctrl (hs = w6[27:26], y region, planned-beat counter). Middle: replay side (dispatcher tile strides,
AGU entry address / length, router field split by hs). Right: lanes drain h/4, reduce h/4, y address in bs_core.
A worked example with real L13 o (N3.0) addresses at h = 128, the verification summary, and the embedded R41_2 chart.
usage (repo root): python3 tools/runs/r41_fig1.py"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-26_run41_tile_height"); A = json.load(open(os.path.join(SIM, "analysis.json")))
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
from PIL import Image
a, b = Image.open(os.path.join(SIM, "R41_2_tile_height_rtl.png")).size; H2 = int(1640 * b / a)
R = A["real"]; PF = A.get("pf", {})
d = ZR("R41_1_Tile_Height_RTL_F6", 1700, 1010 + H2 + 120)
d.zt(20, 6, "Run 41: tile height h = 1024 >> hs in the RTL — what each block changes (NM2 row slices, A4 §7.1) — format F6", 20, w=1660, align="left", bold=True)
X, Y = 20, 60
# ---------------- control
d.region(X, Y, 450, 820, P_FRONT)
d.zt(X + 10, Y + 6, "descriptor + control (bs_ctrl, bs_core)", 15, w=430, align="left", bold=True)
words = ["w0 mode, promo, θ, topk_en …", "w1 d_in | n_tiles", "w2–w4 N0 / N1 / SC base", "w5 x_src | y_dst",
         "w6 [27:26] hs  | [15:0] next", "w7 N_any | N_hi"]
for k, t in enumerate(words):
    hi = k == 4
    d.ob(X + 20, Y + 45 + k * 34, 410, 30, t, fill=P_ORANGE_L if hi else "#ffffff", stroke=P_ORANGE if hi else "#000000", sw=2 if hi else 1, sans=True, size=11)
d.ob(X + 20, Y + 265, 410, 95, "hs = 0 for STREAM and head descriptors\n(a head with w6[31:26] ≠ 0 is rejected, as before)\nh = 1024 / 512 / 256 / 128 rows per tile\nd_out = h · n_tiles", fill="#ffffff", sans=True, size=11)
d.ob(X + 20, Y + 375, 410, 60, "scratchpad bound: y_end = y_dst + n_tiles · h\nBEATS_PLANNED: (SC 64, N 32·ncols) >> hs", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.ob(X + 20, Y + 450, 410, 50, "bs_core: row r of tile τ → y_dst + τ·h + r", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.ob(X + 20, Y + 515, 410, 70, "front-end + planner: unchanged\n(the plan is per column; it does not\ndepend on how many rows a tile has)", fill="#ffffff", sans=True, size=11)
nall = A["n_runs"]; npass = A["n_pass"]
d.ob(X + 20, Y + 600, 410, 200, f"verification [sim, Icarus, Run-12 BFM]\n{npass} / {nall} tb_core41 runs bit-exact\n• 16 synthetic (M0 / M1 / M3, h 1024–128,\n  regions moved off 4 KB) + 4 harsh BFM\n• 7 real Qwen3-0.6B (L13 o at 4 heights,\n  L0 qkv h 128 = 32 tiles, L27 down, L13 gu)\n• h 1024: cycles identical to Run 40\n• faults 16, CTL 15 caught; 17 only in cycles",
     fill="#ffffff", sans=True, size=11)
# ---------------- replay side
LX = X + 470
d.region(LX, Y, 610, 820, P_EXEC)
d.zt(LX + 10, Y + 6, "replay side (bs_dispatch, bs_agu, bs_router) × 4 slices", 15, w=590, align="left", bold=True)
d.ob(LX + 20, Y + 45, 570, 60, "dispatcher: tile offsets  noff += d_in · h/2   (N0 / N1),   scoff += d_in · h/8   (SC)\nunits per tile unchanged (one per scale group)", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.ob(LX + 20, Y + 120, 570, 75, "AGU entry:  SC  g · h,  h B = 64 >> hs beats\n               N0 / N1  col · h/2,  ncols · h/2 B = ncols · (32 >> hs) beats\nthen the unchanged 4 KB / 16-beat splitter", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.zt(LX + 20, Y + 210, "router: field split of the 16-B offset inside the tile region", 12, w=570, align="left", bold=True)
hdr = ["hs", "h", "chunk", "column", "plane bit", "beat bits", "SC rows/beat blk"]
tab = [["0", "1024", "256 B", "off ≫ 5", "off[4]", "[3:0]", "[5:0]"], ["1", "512", "128 B", "off ≫ 4", "off[3]", "[2:0]", "[4:0]"],
       ["2", "256", "64 B", "off ≫ 3", "off[2]", "[1:0]", "[3:0]"], ["3", "128", "32 B", "off ≫ 2", "off[1]", "[0]", "[2:0]"]]
cw = [40, 60, 70, 90, 90, 90, 130]
for r, row in enumerate([hdr] + tab):
    xx = LX + 20
    for c, t in enumerate(row):
        d.ob(xx, Y + 240 + r * 30, cw[c], 28, t, fill=("#eeeeee" if r == 0 else (P_ORANGE_L if r == 4 else "#ffffff")), sans=True, size=10.5)
        xx += cw[c]
d.zt(LX + 20, Y + 395, "worked example: real L13 o (N3.0, 1 024 × 2 048), h = 128 → 8 tiles", 12, w=570, align="left", bold=True)
col, tau, h = 1234, 5, 128
n0 = tau * 2048 * (h // 2) + col * (h // 2)
d.ob(LX + 20, Y + 425, 570, 100, f"column {col} of tile {tau}:  N0_base + {tau}·2048·64 + {col}·64 = N0_base + {n0:#x}\n"
     f"P0 beats at +0x00, +0x10 (rows 0–63, 64–127),  P1 at +0x20, +0x30\nSC group {col // 128}: SC_base + {tau}·16·128 + {col // 128}·128 (8 beats)\n"
     f"a run of 3 selected columns = one 192-B read (12 beats); at h = 1 024 it was 3 × 512 B", fill="#ffffff", sans=True, size=10.5)
for k in range(8):
    d.ob(LX + 40 + k * 64, Y + 540, 60, 34, ["P0 b0", "P0 b1", "P1 b0", "P1 b1"][k % 4], size=10, sans=True,
         fill=("#f2603d" if k < 4 else "#ffffff"), fc=("#ffffff" if k < 4 else "#000000"))
d.zt(LX + 40, Y + 578, f"column {col} (64 B)               column {col + 1}", 10.5, w=520, align="left")
o = {hh: R[f"en.13.o.t1.N3.0.hs{i}"] for i, hh in enumerate([1024, 512, 256, 128])}
d.ob(LX + 20, Y + 610, 570, 190, "what it costs on one unit (real L13 o, nominal BFM) [sim]\n"
     + "\n".join(f"h {hh:>4}: {o[hh]['cycles']} cycles, {o[hh]['txn']} AXI reads ({o[hh]['beats'] / o[hh]['txn']:.1f} beats each), util {o[hh]['util']:.2f}" for hh in o)
     + "\nshorter drain / reduce tail and better slice fill help down to h 256;\nat h 128, 1-column runs are 4-beat reads: 16 outstanding reads\nno longer cover the 40–160-cycle latency (right: 32 outstanding)",
     fill="#ffffff", sans=True, size=10.5)
# ---------------- lanes / reduce
UX = LX + 630
d.region(UX, Y, 570, 820, P_MEM)
d.zt(UX + 10, Y + 6, "lanes, drain, reduce (bs_lanes × 4, bs_reduce)", 15, w=550, align="left", bold=True)
d.stack3d(UX + 20, Y + 45, 250, 110, n=4, dx=6, dy=6, fill="#ffffff", back_dashed=True, label="64 lanes per slice\nbeats 0 .. h/64 − 1\n(accumulator words\nindexed from 0: unchanged)", sans=True, size=10.5)
d.ob(UX + 300, Y + 45, 250, 110, "drain: 4 DSPs, h/4 cycles\n(last address 255 ≫ hs)\npartial y: h/4 addresses\nof each parity", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.ob(UX + 20, Y + 175, 530, 60, "reduce: h/4 reads per tile (4 rows each), tiles_done after h rows;\nping-pong window and y_ready queue unchanged", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.ob(UX + 20, Y + 255, 530, 75, "exposed tail per matrix: drain + reduce = h/4 + h/4 + ≈ 7 cycles\nh 1024: ≈ 519 cycles (Run 21) → h 128: ≈ 71 cycles\n(the last tile is h rows, so its drain and reduce are short)", fill="#ffffff", sans=True, size=11)
pf = PF.get("en.13.o.t1.N3.0.hs3", {}); pq = PF.get("en.0.qkv.t1.N3.0.hs3", {})
pftxt = ("AGU next-entry prefetch (Run 22, rejected at h 1024):\n" + (
    f"L13 o h 128: PF 0 {pf['0']['cycles']} → PF 2 {pf['2']['cycles']} cycles\n" if '0' in pf and '2' in pf else "") + (
    f"L0 qkv h 128: PF 0 {pq['0']['cycles']} → PF 2 {pq['2']['cycles']} cycles" if '0' in pq and '2' in pq else ""))
OT = A.get("out", {}); oo = OT.get("en.13.o.t1.N3.0.hs3", {}); oq = OT.get("en.0.qkv.t1.N3.0.hs3", {})
if "32" in oo and "32" in oq:
    pftxt += f"\noutstanding reads 16 → 32 (above the HP limit; a rank unit):\nL13 o h 128: {oo['16']['cycles']} → {oo['32']['cycles']},  L0 qkv h 128: {oq['16']['cycles']} → {oq['32']['cycles']}"
d.ob(UX + 20, Y + 350, 530, 90, pftxt, fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(UX + 20, Y + 460, 530, 90, "Yosys [est, not Vivado]: router 45 → 66 LUT, AGU 420 → 509,\ndispatcher 280 → 324 (9 → 11 levels: variable shift in the\nstride add; register the strides at start), bs_ctrl 1 250 → 1 345", fill="#ffffff", sans=True, size=11)
d.ob(UX + 20, Y + 570, 530, 120, "why: NM2 (Run 39) gives every rank unit a row slice of every\nmatrix; with whole 1 024-row tiles 72 % of unit-time is idle at\nN = 8 on Qwen3-0.6B. With h, a unit's slice of o / down (1 024 rows)\nis 128 rows = one tile of h 128 per unit.", fill="#ffffff", sans=True, size=11)
for k, (fc, tx) in enumerate([(P_FRONT, "control"), (P_EXEC, "replay side"), (P_MEM, "datapath"), (P_ORANGE_L, "Run-41 change")]):
    d.ob(X + 500 + k * 180, Y + 835, 160, 34, tx, fill=fc, stroke="none", size=13, sans=True)
d.separator(LX - 10, Y + 10, Y + 820); d.separator(UX - 10, Y + 10, Y + 820)
d.itlabel(X + 130, Y + 880, 200, "per descriptor"); d.itlabel(LX + 200, Y + 880, 200, "per entry / read"); d.itlabel(UX + 190, Y + 880, 200, "per unit / tile")
d.tri((X + 700, Y + 925), (X + 1100, Y + 925), label="Measure →", size=13)
d.image(X, Y + 945, 1640, H2, os.path.join(SIM, "R41_2_tile_height_rtl.png"))
d.zt(X, Y + 960 + H2, "Figure R41.1 (format F6). The tile height h enters the RTL as one 2-bit descriptor field; the front-end and planner do not change, the "
     "replay side scales addresses and lengths by h, the lanes drain and the reduce read h/4 addresses. Chart: (a) real L13 o cycles against h, RTL vs the "
     "Run-39 cycle model; (b) mean AXI read length (same bytes); (c) synthetic matrices on 4 slices [sim / golden].", 12, w=1660, h=70, align="left")
d.save(os.path.join(OUT, "R41_1_Tile_Height_RTL_F6.drawio")); print("ok")
