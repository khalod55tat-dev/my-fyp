"""Run 3, Figure R3.1: hierarchy zoom (Zafri Fig 2.9 type): DDR3 x16 chip -> bank -> 2 KB row -> 256-B plane chunks
-> one tile's real GPT-2 fetch plan and its coalesced runs at Theta = 0 / 2, plus N1 placement (sep vs intl)."""
import sys, json, numpy as np
sys.path.insert(0, "/home/claude/day1/tools"); sys.path.insert(0, "/home/claude/day1/model")
from zstyle import *
import r3_dram as D
S = json.load(open("/home/claude/day1/model/r3_summary.json"))
v = D.A["transformer.h.5.attn.c_attn"][0]
k = D.tiers("T4S", 2.0, None, v)[:32]; need = np.repeat(k >= 1, 2)
kn = D.tiers("N84sep", 3.0, 0.05, v)
z = Z("R3_1_DRAM_Hierarchy_Zoom", 1560, 1010)
DB = "#1f3b73"
z.zt(20, 8, "Where a BitSieve fetch lands: DDR3 ×16 → bank → 2 KB row → 256-B plane chunk → coalesced run", 20, w=1500, bold=True)
# (a) engine + chip with 3-D banks
z.zpanel(20, 60, 360, 380, "", color=TEAL)
z.zt(26, 64, "(a) A7-Lite memory system", 14, w=340, color=TEAL, align="left")
E = z.zb(40, 100, 320, 58, "BitSieve engine + MIG\n(plan RAM → AXI reads, 16 B per BL8)", fill=ORANGE, size=13)
z.barrow((200, 160), (200, 205), "", width=22)
z.zt(232, 170, "≤ 4 KB AXI bursts", 12, w=140, align="left")
z.zb(40, 208, 320, 28, "DDR3 4 Gb ×16 chip  (8 banks, 2 KB page)", fill=TEAL, size=12)
for b in range(7, 0, -1):
    z.zb(60 + b * 12, 260 - b * 2, 160, 110, "", fill=TEAL, extra="strokeColor=#ffffff;strokeWidth=1;")
z.zb(60, 260, 160, 110, "Bank 0", fill=TEAL_D, size=14)
z.zb(60, 376, 258, 12, "Row buffer (2 KB)", fill="#0a4f66", size=9)
z.zt(60, 392, "(banks 1–7 stacked behind bank 0)", 11, w=258, color=TEAL_D)
# zoom arrow a->b
z.barrow((322, 320), (430, 230), "", width=30, color=DB, pts=[(380, 320)])
# (b) one bank: rows
z.zpanel(420, 60, 300, 380, "", color=TEAL)
z.zt(426, 64, "(b) One bank: 32 768 rows", 14, w=290, color=TEAL, align="left")
for r_ in range(14):
    z.zb(450, 100 + r_ * 20, 240, 14, "", fill=ORANGE if r_ == 6 else TEAL)
z.zt(450, 386, "row = 2 KB = 8 chunks of 256 B", 12, w=240)
# zoom arrow b->c
z.barrow((692, 227), (790, 160), "", width=30, color=DB, pts=[(740, 227)])
# (c) one row = 8 chunks
z.zpanel(780, 60, 760, 380, "", color=TEAL)
z.zt(786, 64, "(c) One 2 KB row of a row tile (T = 1024 rows → chunk C = T/4 = 256 B per 2-bit plane)", 14, w=740, color=TEAL, align="left")
labs = ["S0₄", "S1₄", "S0₅", "S1₅", "S0₆", "S1₆", "S0₇", "S1₇"]
kk = k[4:8]
for i, L in enumerate(labs):
    f = ORANGE if kk[i // 2] else "#d9d9d9"
    z.zb(800 + i * 90, 110, 84, 64, L + ("\nfetch" if kk[i // 2] else "\nskip"), fill=f, fc="#ffffff" if kk[i // 2] else "#555555", size=14)
z.zt(800, 180, "columns 4–7 of layer-5 attn.c_attn, one real GPT-2 decode token, {4, skip} at B = 2 b/col", 12, w=720, italic=True)
# chunk -> 16 bursts
z.zt(800, 214, "One 256-B chunk = 16 BL8 bursts of 16 B (same open row → row hits)", 13, w=720, align="left")
z.grid(800, 244, 1, 16, cell=26, gap=4, color=lambda r, c: ORANGE)
z.brackets(800, 244, 16 * 30 - 4, 26, pad=5)
z.zt(1290, 244, "= 0.16 µs at DDR3-1600 ×16", 12, w=220, align="left")
z.zt(800, 290, "Need logic per column j (plane p):  need = tier_j ≥ 4-bit  →  S0_j and S1_j both fetched", 13, w=720, align="left")
z.zt(800, 316, "{4, skip} gaps are always ≥ 2 chunks (a whole column), so Θ = 1 never merges; Θ = 2 does.", 13, w=720, align="left", color=CRIMSON)
th = S["tableA"]
dense = [r for r in th if r["label"] == "Dense INT4"][0]; b2 = [r for r in th if r["label"] == "{4,skip} B=2"][0]
z.zb(800, 350, 720, 74, f"Ramulator 2.1 (DDR3-1600 ×16, FR-FCFS, open row):  dense INT4 {dense['eff']*100:.1f} % of peak, row-hit {dense['hit']*100:.1f} %.\n"
     f"{{4, skip}} B = 2: {b2['eff']*100:.1f} % of peak, row-hit {b2['hit']*100:.1f} %, time = {b2['time']:.3f} × dense for {b2['bytes']:.3f} × bytes.",
     fill="#ffffff", fc="#000000", size=13, stroke=CRIMSON, extra="strokeWidth=2;align=left;spacingLeft=8;")
# zoom arrow c -> d
z.barrow((1160, 442), (1160, 492), "", width=30, color=DB)
# (d) tile plan, 32 columns
z.zpanel(20, 500, 1520, 250, "", color=ORANGE)
z.zt(26, 504, "(d) One tile's fetch plan: first 32 columns (64 chunks) of the same real token; coalesced runs at Θ = 0 and Θ = 2", 14, w=1480, color=ORANGE, align="left")
cw, g, x0 = 16, 3, 120
z.zt(20, 546, "chunks", 13, w=90, align="right")
z.grid(x0, 546, 1, 64, cell=cw, gap=g, color=lambda r, c: ORANGE if need[c] else "#d9d9d9")
for j in range(0, 32, 4):
    z.zt(x0 + 2 * j * (cw + g), 566, f"col {j}", 10, w=60, align="left")
for row_i, theta in enumerate((0, 2)):
    y = 600 + row_i * 60
    runs = D.coalesce(need, theta)
    z.zt(20, y, f"Θ = {theta}", 14, w=90, align="right", bold=True)
    for s0, n in runs:
        xa = x0 + s0 * (cw + g); w = n * (cw + g) - g
        z.zb(xa, y, w, 22, "", fill=TEAL_D)
        gaps = [c for c in range(s0, s0 + n) if not need[c]]
        for c in gaps:
            z.zb(x0 + c * (cw + g), y, cw, 22, "", fill=CRIMSON)
    nf = sum(n for _, n in runs); ng = nf - int(need.sum())
    z.zt(x0 + 64 * (cw + g) + 6, y - 4, f"{len(runs)} runs, {nf} chunks\n({ng} promoted)", 12, w=150, align="left")
z.chip(120, 720, ORANGE, "needed chunk", 12); z.chip(260, 720, "#d9d9d9", "skipped", 12)
z.chip(370, 720, TEAL_D, "AXI run (one plan entry)", 12); z.chip(570, 720, CRIMSON, "gap chunk fetched → promoted to 4-bit", 12, w=260)
# (e) N1 placement
z.zpanel(20, 790, 1520, 200, "", color=MAROON)
z.zt(26, 794, "(e) Where the nested-INT8 residual planes N1 live (columns 9–20, real tiers at B = 3, r = 0.05; ★ = 8-bit column)", 14, w=1480, color=MAROON, align="left")
kk2 = kn[9:21]
star = [j for j in range(12) if kk2[j] == 2]
def colr(t, part): return {0: "#d9d9d9", 1: ORANGE if part == 0 else "#d9d9d9", 2: ORANGE if part == 0 else MAROON}[int(t)]
z.zt(20, 836, "intl", 14, w=90, align="right", bold=True)
for j in range(12):
    for p in range(4):
        z.zb(x0 + (4 * j + p) * 20, 836, 17, 22, "", fill=colr(kk2[j], 0 if p < 2 else 1))
z.zt(20, 886, "sep", 14, w=90, align="right", bold=True)
for j in range(12):
    for p in range(2): z.zb(x0 + (2 * j + p) * 20, 886, 17, 22, "", fill=colr(kk2[j], 0))
z.zt(x0, 912, "N0 region of the tile (INT4 pairs)", 12, w=470)
for j in range(12):
    for p in range(2): z.zb(x0 + 520 + (2 * j + p) * 19, 886, 17, 22, "", fill=(MAROON if kk2[j] == 2 else "#d9d9d9"))
z.zt(x0 + 560, 912, "N1 region of the same tile (sparse: only ★ columns)", 12, w=480)
for j in star: z.zt(x0 + 4 * j * 20, 812, "★", 14, w=80, color=CRIMSON)
pl = S["plat"]
si = pl["ddr3_1600|Nested-sep B=3|0"]; ii = pl["ddr3_1600|Nested-intl B=3|0"]
z.zb(1110, 830, 410, 130, f"Ramulator, DDR3-1600 ×16, Θ = 0:\nsep  → speed-up {si['speedup']:.3f}×, {si['eff']*100:.1f} % of peak\nintl → speed-up {ii['speedup']:.3f}×, {ii['eff']*100:.1f} % of peak\n"
     f"Sparse N1 bursts do not hurt DRAM efficiency.", fill="#ffffff", fc="#000000", size=13, stroke=MAROON, extra="strokeWidth=2;align=left;spacingLeft=8;")
z.chip(120, 950, ORANGE, "N0 (INT4) chunk fetched", 12, w=170); z.chip(330, 950, MAROON, "N1 residual chunk fetched", 12, w=180); z.chip(550, 950, "#d9d9d9", "not fetched", 12)
z.save("/home/claude/day1/drawio/R3_1_DRAM_Hierarchy_Zoom.drawio"); print("saved")
