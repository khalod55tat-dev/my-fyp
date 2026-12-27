"""Figure R43.1 (format F6, CPU-microarchitecture style, pastel regions): the tile height h through the KV260 board layer
(Run 43). Left: host side (sw/bitsieve.h, bs_case.h, BUILD.HS). Middle: bs_shell job FSM with bs_dcheck (hs-scaled region
sizes, y region n_tiles * h, w6 rules) and the bus guards. Right: bs_core (unchanged since Run 42) and the 4 HP ports, with a
worked example of the real L13 o descriptor at h = 128 and the embedded R43_2 chart.
usage (repo root): python3 tools/runs/r43_fig1.py"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-27_run43_board_hs"); A = json.load(open(os.path.join(SIM, "analysis.json")))
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
from PIL import Image
a, b = Image.open(os.path.join(SIM, "R43_2_board_hs.png")).size; H2 = int(1640 * b / a)
J = A["jobs"]
d = ZR("R43_1_Board_Layer_Tile_Height_F6", 1700, 990 + H2 + 120)
d.zt(20, 6, "Run 43: tile height h = 1024 >> hs through the KV260 board layer (host driver → shell / descriptor check → bs_core) — format F6", 20, w=1660, align="left", bold=True)
X, Y = 20, 60
# ---------------- host
d.region(X, Y, 450, 800, P_FRONT)
d.zt(X + 10, Y + 6, "host (A53, sw/bitsieve.h, sw/bs_case.h)", 15, w=430, align="left", bold=True)
d.ob(X + 20, Y + 45, 410, 70, "bs_probe → BUILD (0x03C)\nbit 18 HS = 1: this bitstream accepts w6[27:26]\nolder bitstreams: fault 1 (descriptor)", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.ob(X + 20, Y + 130, 410, 60, "bs_desc_matrix(...)  then  bs_desc_height(w, hs)\nsets w6[27:26], keeps the rest of w6", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.ob(X + 20, Y + 205, 410, 60, "bs_desc_rows(w) = (1024 >> hs) · n_tiles\nbs_case_load: y rows of a Run-41 case = n_tiles · h", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.ob(X + 20, Y + 280, 410, 60, "bs_write_x → scratchpad (32-b AXI-Lite)\nSTART job → poll → bs_read_y (n_tiles · h words)", fill="#ffffff", sans=True, size=11)
d.zt(X + 20, Y + 355, "worked example: real L13 o, N3.0, h = 128", 12, w=410, align="left", bold=True)
words = ["w0 mode 1 (N3.0)", "w1 d_in 2048 | n_tiles 8", "w2 / w3 N0 / N1 base (1 MB each)", "w4 SC base (16 KB)", "w5 x_src | y_dst", "w6 [27:26] = 3  (h 128)", "w7 N_any | N_hi"]
for k, t in enumerate(words):
    hi = k == 5
    d.ob(X + 20, Y + 385 + k * 30, 410, 27, t, fill=P_ORANGE_L if hi else "#ffffff", stroke=P_ORANGE if hi else "#000000", sw=2 if hi else 1, sans=True, size=10.5)
d.ob(X + 20, Y + 605, 410, 175, "same bytes as h 1 024 (1 tile): N0 = 512·2048·8 >> 3 = 1 MB\nscales = 8·2048·8 >> 3 = 16 KB\ny = 8 · 128 = 1 024 words\n\nbefore Run 43 bs_dcheck rejected it (fault 1):\nw6[31:16] had to be 0 in a normal descriptor,\nand all region sizes assumed h 1 024", fill="#ffffff", sans=True, size=10.5)
# ---------------- shell
LX = X + 470
d.region(LX, Y, 610, 800, P_EXEC)
d.zt(LX + 10, Y + 6, "board shell (rtl/board/bs_shell.sv, bs_dcheck.sv, bs_guard.sv)", 15, w=590, align="left", bold=True)
st = ["IDLE", "CHECK", "CFG/RUN", "EXEC", "SNAP", "VERIFY", "HELD"]
for k, t in enumerate(st):
    d.ob(LX + 20 + k * 82, Y + 45, 76, 34, t, fill=P_ORANGE_L if t == "CHECK" else "#ffffff", stroke=P_ORANGE if t == "CHECK" else "#000000", sw=2 if t == "CHECK" else 1, sans=True, size=10.5)
d.zt(LX + 20, Y + 85, "job FSM: a descriptor runs only after bs_dcheck says code 0", 11, w=570, align="left")
d.stack3d(LX + 20, Y + 115, 270, 150, n=3, dx=6, dy=6, fill="#ffffff", back_dashed=True,
          label="bs_dcheck (≤ 24 cycles)\nD_IDLE gt = d_in/128 · n_tiles\nD_SIZE  ye, nsz, ssz (Run 43)\nD_FIELD shape / w6 rules\nD_REG / D_PAIR regions\n(alignment, window, overlap)", sans=True, size=10.5)
d.ob(LX + 310, Y + 115, 280, 150, "Run 43 (hs = w6[27:26], 0 for\nhead / STREAM):\nnsz = 512·d_in·n_tiles >> hs\nssz = 8·d_in·n_tiles >> hs\nye = y_dst + (1024·n_tiles >> hs)\nshift registered in D_SIZE", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(LX + 20, Y + 285, 570, 75, "rules: normal → w6[31:28] = 0, w6[25:16] = 0 (n_pad is a head field), n_tiles ≤ 256,\nn_tiles·h + y_dst ≤ 8 192, x / y no overlap;  head / STREAM → w6[31:26] = 0 (unchanged)\nVERIFY: words written = ye − y_dst = n_tiles · h", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
for k in range(4):
    d.ob(LX + 20 + k * 145, Y + 380, 135, 60, f"bs_guard {k}\nDDR window, 4 KB,\n≤ 16 outstanding", fill="#ffffff", sans=True, size=10)
dc = A["dcheck"][0]
d.ob(LX + 20, Y + 460, 570, 110, "bs_dcheck vs independent C++ reference (cpp/dcheck.cpp, A3 §7.1 rules, hs in both) [sim]\n"
     "20 M random descriptors, 0 differences, ≤ 24 cycles; 11.5 M accepted, 1.91 M of them with h < 1 024\n"
     "negative check: the same RTL with hs ignored (NOHS) → 10.9 % of descriptors wrong\n"
     "Yosys [est]: 754 → 778 LUT, 426 → 445 FF, 13 → 13 LUT levels", fill="#ffffff", sans=True, size=10.5)
d.ob(LX + 20, Y + 590, 570, 190, f"planted faults [sim]\n• shell fault 10 (descriptor check ignores hs): caught {A['inj10']} / 3\n"
     f"• FAULT 16 (router ignores hs, copy of rtl/): {A['f16']['fail_hs']} / {A['n_hs_jobs']} h < 1 024 jobs wrong y\n"
     f"• FAULT 17 (drain always 256 addresses): results still exact;\n  cycle budget 1.03 × reference: {A['f17_tol103']['over_hs']} / {A['n_hs_jobs']} jobs over, 0 false alarms\n"
     f"  exact budget: {A['f17_exact']['over_hs']} / {A['n_hs_jobs']}, but {A['f17_exact']['over_hs0']} false alarms at h 1 024\n• bus / host fault suite + 2 new bad w6 descriptors: PASS",
     fill="#ffffff", sans=True, size=10.5)
# ---------------- core
UX = LX + 630
d.region(UX, Y, 570, 800, P_MEM)
d.zt(UX + 10, Y + 6, "bs_core + DDR (unchanged since Run 42)", 15, w=550, align="left", bold=True)
d.ob(UX + 20, Y + 45, 530, 60, "bs_ctrl decodes hs itself (Run 41): strides, AGU lengths,\nrouter split, drain / reduce h/4, y at y_dst + τ·h + r", fill="#ffffff", sans=True, size=11)
d.stack3d(UX + 20, Y + 125, 250, 110, n=4, dx=6, dy=6, fill="#ffffff", back_dashed=True, label="4 replay slices\nAGU → HP0–HP3\n16 outstanding\n256-B / short reads", sans=True, size=10.5)
d.ob(UX + 300, Y + 125, 250, 110, "Verilator DDR model\nfast 40–60 cycles\nnominal 40–160 (90 / 95 %)\nharsh 20–300 (50 / 60 %)\n(assumptions, not KV260)", fill="#ffffff", sans=True, size=10.5)
o = {hh: [J[f"en.13.o.t1.N3.0.hs{i}|{t}"]["cycles"] for t in ("fast", "nominal", "harsh")] for i, hh in enumerate([1024, 512, 256, 128])}
d.ob(UX + 20, Y + 255, 530, 150, "real L13 o through the whole board layer [sim]\ncycles fast / nominal / harsh\n" +
     "\n".join(f"h {hh:>4}: {v[0]} / {v[1]} / {v[2]}" for hh, v in o.items()) + "\nharsh + h 128: +12 % (4-beat reads, latency up to 300)", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(UX + 20, Y + 425, 530, 115, f"{A['n_pass']} / {A['n_jobs']} jobs bit-exact: 16 synthetic + 7 real Run-41 cases × 3 timings\n(L0 qkv h 128 = 32 tiles, L13 o at all 4 heights, L27 down h 256,\nL13 gate;up h 512 = 6 144 rows → x moved to the scratchpad top)\nengine counters = beats and reads seen on the bus in every job",
     fill="#ffffff", sans=True, size=10.5)
d.ob(UX + 20, Y + 560, 530, 90, f"h 1 024: the 10 board-shell cases × 3 timings give cycle lines\nidentical to the 24-Dec results.txt ({A['base_pass']} / {A['base_jobs']}): the change does\nnot move a single cycle where hs = 0", fill="#ffffff", sans=True, size=10.5)
d.ob(UX + 20, Y + 670, 530, 110, "why: NM2 / A4 give every rank unit a row slice; the board\nshell is the first hardware that will run one. With hs accepted,\na KV260 run can now execute a unit's slice (e.g. 128 rows of o)\nwith the same driver code as the simulation.", fill="#ffffff", sans=True, size=10.5)
for k, (fc, tx) in enumerate([(P_FRONT, "host"), (P_EXEC, "board shell"), (P_MEM, "engine + DDR"), (P_ORANGE_L, "Run-43 change / result")]):
    d.ob(X + 470 + k * 200, Y + 815, 180, 34, tx, fill=fc, stroke="none", size=13, sans=True)
d.separator(LX - 10, Y + 10, Y + 800); d.separator(UX - 10, Y + 10, Y + 800)
d.itlabel(X + 130, Y + 860, 200, "per program"); d.itlabel(LX + 200, Y + 860, 200, "per job"); d.itlabel(UX + 190, Y + 860, 200, "per read / tile")
d.tri((X + 700, Y + 905), (X + 1100, Y + 905), label="Measure →", size=13)
d.image(X, Y + 925, 1640, H2, os.path.join(SIM, "R43_2_board_hs.png"))
d.zt(X, Y + 940 + H2, "Figure R43.1 (format F6). The board layer now accepts the tile height: the host sets w6[27:26], bs_dcheck scales the image regions and the "
     "result region by h, and bs_core (unchanged) runs the row slice. Chart: (a) real L13 o cycles by h through the board layer (3 DDR-model timings) and in the "
     "Run-41 Icarus bench; (b) FAULT 17 cycles / reference against the 1.03 budget; (c) check summary [sim / est].", 12, w=1660, h=70, align="left")
d.save(os.path.join(OUT, "R43_1_Board_Layer_Tile_Height_F6.drawio")); print("ok")
