"""R39.1 (Run 39, format F2 hierarchy zoom): where the NM2 units sit. Host (element-wise VU, control) -> one shared DDR4
channel -> N ranks / DIMMs, each with its own BitSieve unit -> one unit: 4 slices on the rank's own data path -> the
unit's row slice of a matrix (h rows per tile, same columns in every unit) -> one column chunk of h/2 B.
Numbers from sim/2026-12-25_run39_nm2_ranks (analysis.json); embedded R39.2.
usage (repo root): python3 tools/runs/r39_fig1.py"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); SIM = os.path.join(ROOT, "sim", "2026-12-25_run39_nm2_ranks")
from zref import *
A = json.load(open(os.path.join(SIM, "analysis.json")))
t06, t8 = A["tok|Qwen3-0.6B|N3.0"], A["tok|Qwen3-8B|N3.0"]
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
d = ZR("R39_1_NM2_Rank_Units_Hierarchy_F2", 1720, 1300)
d.zt(20, 6, "Run 39 · NM2: one BitSieve unit per rank / DIMM, rows of every matrix split over the units (hierarchy zoom)", 20, w=1650, align="left", bold=True)
# level 0: host
d.ob(40, 70, 220, 150, "", rounded=1)
d.zt(40, 74, "Host (SoC / CPU)", 14, w=220, bold=True)
d.ob(55, 105, 190, 34, "element-wise VU: norms, RoPE,\nSiLU, quantise, sampling", size=10)
d.ob(55, 145, 190, 30, "control: descriptors, x broadcast", size=10)
d.ob(55, 180, 190, 30, "collect y, merge N local top-K", size=10, fill="#fde3d6")
d.tl((260, 150), None, (330, 150), None, sw=3)
d.zt(40, 226, "→ shared DDR4 channel (host link): 16.2 GB/s, RTT 100 ns", 10, w=300, align="left")
# level 1: ranks / DIMMs
d.zt(340, 52, "N ranks / DIMMs on the channel (N = 1, 2, 4, 8)", 12, w=440, align="left")
for k in range(4):
    x = 340 + k * 112
    d.stack3d(x, 90, 96, 130, n=2, dx=6, dy=-6, fill="#e6e6e6", stroke="#666666")
    for c in range(4): d.ob(x + 8 + c * 21, 100, 17, 60, "", fill="#ffffff", stroke="#888888", sw=0.8)
    hi = (k == 1)
    d.ob(x + 14, 172, 68, 36, "BitSieve\nunit", size=10, fill=("#f2603d" if hi else "#f9cfa6"), fc=("#ffffff" if hi else "#000000"),
         stroke=(NAVY if hi else "#000000"), sw=(2.5 if hi else 1))
    d.zt(x, 222, f"rank {k}", 11, w=96)
d.zt(340, 244, "each unit reads only its own rank: N × 19.2 GB/s inside, one channel outside", 11, w=440, align="left", color=NAVY)
# zoom to level 2: one unit
d.curved((620, 80), (875, 110), (750, 30))
d.ob(880, 60, 420, 220, "", rounded=1, stroke=NAVY, sw=1.5)
d.zt(880, 64, "One unit = the KV260 engine (A3), on the rank's own data path", 12, w=420, bold=True)
d.ob(895, 95, 110, 70, "front-end +\nplanner\n(same plan\nin every unit)", size=10)
for s in range(4):
    d.stack3d(1020 + s * 66, 105, 56, 60, n=1, fill="#fdf2c4", label=f"slice\n{s}", size=10)
d.ob(1020, 180, 256, 26, "reduce → y rows (64-b words) · top-K tracker · pass 2", size=10)
d.ob(895, 215, 390, 50, "attention: the unit's kv heads (8 / N), KV stream from its own rank\nhost link per matrix: x in (broadcast), y out", size=10, fill="#eef4fb")
# zoom to level 3: row slice of a matrix
d.curved((1090, 285), (900, 400), (1080, 380))
d.ob(380, 330, 520, 300, "", rounded=1, stroke=NAVY, sw=1.5)
d.zt(380, 334, "(row) policy: a matrix's d_out rows split over N units; every unit gets all planned columns", 12, w=520, bold=True)
cols = [1, 1, 0, 1, 0, 0, 1, 1, 1, 0, 1, 0, 0, 1, 1, 0, 1, 1, 0, 1]
for u in range(4):
    y0 = 370 + u * 56
    d.grid(450, y0, 4, 20, cell=10, gap=2, stroke="#888888",
           color=lambda r, c, u=u: (("#f2603d" if u == 1 else "#f9cfa6") if cols[c] else "#ffffff"))
    d.zt(390, y0 + 14, f"unit {u}", 11, w=56)
d.zt(700, 380, "h = d_out / N rows per tile\n(o, down at N=8: 128 rows)\n\nwhole 1 024-row tiles instead:\nidle units, Qwen3-0.6B N=8\n" +
     f"{100 * A['pol|Qwen3-0.6B|8']['tile_imb']:.0f} % idle → {A['pol|Qwen3-0.6B|8']['tile']:.0f} vs {A['pol|Qwen3-0.6B|8']['row']:.0f} tok/s", 11, w=190, align="left", h=130)
# zoom to level 4: column chunk
d.curved((378, 600), (335, 560), (356, 650))
d.ob(30, 420, 300, 210, "", rounded=1, stroke=NAVY, sw=1.5)
d.zt(30, 424, "One selected column of a unit's tile", 12, w=300, bold=True)
for k in range(8):
    d.ob(50 + k * 32, 465, 30, 34, ["P0", "P1"][k % 2], size=9, fill=("#f2603d" if k in (2, 3) else "#ffffff"), fc=("#ffffff" if k in (2, 3) else "#000000"))
d.zt(40, 505, "2 planes × h/4 B = h/2 B contiguous\n(h 1024: 512 B · h 128: 64 B = one DDR4 burst)", 10, w=280, align="left", h=40)
ram = A["ram"]
d.zt(40, 555, f"Ramulator 2.1, one unit's real N3.0 stream:\n{100 * ram['N3.0|1024']['ram_eff']:.1f} % (h 1024) … {100 * ram['N3.0|128']['ram_eff']:.1f} % (h 128) of peak:\nshort slices cost no DRAM efficiency", 10, w=285, align="left", h=60, color=NAVY)
# findings
txt = (f"1. Rank-level units multiply the bandwidth the host cannot see: Qwen3-0.6B {t06['host']:.1f} → {t06['nm'][3]:.0f} tok/s at N=8 "
       f"({t06['nm'][3] / t06['host']:.1f}×), Qwen3-8B {t8['host']:.1f} → {t8['nm'][3]:.1f} ({t8['nm'][3] / t8['host']:.1f}×) [sim].\n\n"
       f"2. Rows must be sliced, not dealt out as whole tiles (single-tile o / down).\n\n"
       f"3. Column choice still pays inside each unit: BitSieve / dense INT4 at N=8 {A['gain|Qwen3-0.6B'][3]:.2f}× (0.6B) … {A['gain|Qwen3-8B'][3]:.2f}× (8B).\n\n"
       f"4. Small model at N=8: the host VU and the shared link are 19 % of the token.")
d.zt(940, 330, txt, 12, w=740, align="left", h=300)
d.ob(20, 660, 1680, 520, "", fill="#ffffff", stroke=GREY)
d.image(50, 670, 1620, 490, os.path.join(SIM, "R39_2_units_tok_s.png"))
d.zt(20, 1190, "F2 rules: white boxes, thin outlines, stacked ranks, curved navy zoom arrows, one highlighted element per level (orange unit, navy outline); embedded R39.2 [sim].", 10, w=1680, align="left", color=GREY)
d.save(os.path.join(OUT, "R39_1_NM2_Rank_Units_Hierarchy_F2.drawio")); print("ok")
