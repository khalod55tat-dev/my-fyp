"""R14.2 (Run 14): block refine (A7-Lite LM-head pass 2 without a row copy), reference format F2 (hierarchy zoom, Zafri Fig 2.9).
Levels: DDR region of the LM head (N0 / N1 / SC) -> row tile tau -> column j (P0 / P1 chunks of 256 B) -> beat bb (16 B) ->
64 rows = 64 lanes; block id b = 16*tau + bb. One highlighted element per level, curved navy zoom arrows.
Bottom: the REAL block map of one token (Qwen3-0.6B, position 384, Gumbel-mode top-32 rows -> 23 blocks; vectors/blk_real)
on the 149 x 16 grid of all 2 384 head blocks, and the Run-14 read list per block. Numbers: vectors_summary.json [meas / sim]."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-09_run14_gumbel_blkagu"); S = json.load(open(os.path.join(SIM, "vectors_summary.json")))
lst = [int(l, 16) for l in open(os.path.join(SIM, "vectors", "blk_real", "list.hex")).read().split()][1:]
B = S["blk_real"]
d = ZR("R14_2_Block_Refine_Zoom_F2", 1600, 1000)
d.zt(20, 8, "Block refine: where the 64-row blocks of the LM head sit, and what the AGU reads (Run 14, A7-Lite head) — format F2", 20, w=1560, align="left", bold=True)
# level 1: DDR region
MC = d.ob(30, 80, 110, 60, "AGU\n(blk_en = 1)", size=13)
d.tl(MC, "b", (190, 190), None, pts=[(85, 190)], sw=3); d.zt(70, 160, "16-B reads", 11, w=100)
d.stack3d(190, 120, 280, 160, n=3, dx=8, dy=-8, fill="#e6e6e6", stroke="#666666", label="")
d.zt(195, 290, "LM head in DDR (column-major planes)", 13, w=280, align="left")
for k, (t, hl) in enumerate((("N0\nP0 · P1\n149 tiles", True), ("N1\nR0 · R1\n149 tiles", False), ("SC\ns8 bytes", False))):
    d.ob(205 + k * 88, 140, 80, 120, t, size=12, sw=(2.5 if hl else 1), stroke=(NAVY if hl else "#000000"))
d.curved((420, 112), (560, 100), (480, 60))
# level 2: tile
d.ob(560, 70, 330, 240, "", rounded=1, stroke=NAVY, sw=1.5)
d.zt(570, 76, "row tile τ = b ≫ 4 (1 024 rows)", 13, w=310, align="left")
d.stack3d(590, 130, 200, 130, n=4, dx=10, dy=-8, fill="#ffffff", stroke="#555555")
d.grid(598, 140, 1, 24, cell=6, gap=2, color=lambda r, c: ORANGE if c == 9 else "#ffffff", stroke="#888888")
d.zt(590, 160, "1 024 columns j, each\n512 B = P0 chunk + P1 chunk\n(256 B each) · τ·d_in·512", 12, w=200, h=60)
d.zt(570, 270, "column j: base + τ·524 288 + j·512", 12, w=310, align="left")
d.curved((800, 118), (980, 110), (890, 50))
# level 3: chunk
d.ob(980, 80, 300, 220, "", rounded=1, stroke=NAVY, sw=1.5)
d.zt(990, 86, "P0 chunk of column j: 16 beats × 16 B", 13, w=280, align="left")
for k in range(16):
    d.ob(995 + k * 17, 130, 15, 60, "", fill=(ORANGE if k == 5 else "#ffffff"))
d.zt(990, 196, "beat bb = b & 15 (orange: bb = 5)\n+0 P0 · +256 P1 · same offsets in N1\naddress + 16·bb", 12, w=280, h=60, align="left")
d.curved((1285, 250), (1420, 330), (1380, 260))
# level 4: beat -> 64 rows -> lanes
d.ob(1300, 330, 280, 200, "", rounded=1, stroke=NAVY, sw=1.5)
d.zt(1310, 336, "one beat = 64 rows × 2-bit code", 13, w=260, align="left")
d.grid(1315, 370, 2, 32, cell=6, gap=2, color=lambda r, c: ORANGE if (r, c) == (0, 3) else "#ffffff", stroke="#888888")
d.zt(1310, 395, "row 64·bb + l ↔ bits [2l+1 : 2l]\n→ lane l (the ordinary M1 lanes,\nall columns hi) · 64 rows at INT8\nper block: y = Σ_g s8·((acc0≪4)+acc1)", 12, w=265, h=90, align="left")
d.circ(1520, 475, 44, "lane\nl", fill=YELLOW_N, fc="#000000", size=11)
# read list
d.ob(30, 330, 560, 200, "", fill="#ffffff")
d.zt(40, 336, "Read list per block (Run 14 [spec]; golden blk_agu)", 14, w=540, align="left", bold=True)
d.zt(42, 366, "for g = 0 … 7 (scale groups):\n   1 read, 4 beats: s8 of the 64 rows  @ SC + τ·8 192 + g·1 024 + 64·bb\n   for j in group g (128 columns):\n      P0 @ N0 + τ·524 288 + j·512 + 16·bb      P1 = P0 + 256\n      R0 @ N1 + τ·524 288 + j·512 + 16·bb      R1 = R0 + 256\n"
     "= 8 + 4 096 reads, 66 048 B per block (16-B aligned, never crosses 4 KB)", 12, w=540, h=150, align="left")
d.ob(620, 360, 640, 170, "", fill=P_ORANGE_L)
d.zt(630, 366, "Real token (Qwen3-0.6B, position 384, Gumbel mode, K = 32)", 14, w=620, align="left", bold=True)
d.zt(632, 396, f"top-32 rows → {B['blocks']} distinct blocks → {B['reads']:,} reads, {B['bytes'] / 1e6:.2f} MB [meas]\n"
     f"A7-Lite DDR3 ×16: one BL8 (16 B) per read → ≈ 1.4 ms per token at K = 32 [est, Run 13]\n"
     f"Icarus tb_blkagu: all {B['reads']:,} read addresses + 256 rows of y (4 blocks, real\nweights) bit-exact; wrong beat index / swapped P0-P1 / flipped s8 bit /\nwrong R0 sign all FAIL [sim]", 12, w=620, h=130, align="left")
# real block map
d.zt(30, 560, "All 2 384 block slots of the LM head (149 tiles × 16 beats; 2 374 hold rows); orange = blocks hit by this token's top-32 rows (real list.hex)", 14, w=1500, align="left", bold=True)
hit = set(lst)
d.grid(40, 595, 16, 149, cell=8, gap=2, color=lambda r, c: ORANGE if (c * 16 + r) in hit else "#ffffff", stroke="#bbbbbb")
d.zt(40, 760, "tile τ = 0 → 148 (left to right) · beat bb = 0 → 15 (top to bottom) · the hits sit in the low token ids (Run 12: Qwen3's likely tokens are in the low ids)", 12, w=1500, align="left")
d.ob(30, 800, 1550, 110, "", fill="#ffffff")
d.zt(40, 806, "Why: the A7-Lite (512 MB) cannot hold the 157 MB row-major head copy used on the KV260. A beat of a column chunk already holds 64 complete rows, so "
     "re-reading one beat per column per plane gives those rows at INT8 with no extra storage; the VU de-duplicates the K row ids into block ids (row ≫ 6) "
     "and writes the list (word 0 = n_blocks) at descriptor w6. On the KV260 a 16-B read wastes ¾ of each 64-B DDR4 burst, so the KV260 keeps the row copy (Run 13).", 12.5, w=1530, h=95, align="left")
d.zt(30, 925, "Figure R14.2 (format F2, hierarchy zoom). LM-head region → row tile → column chunk → beat → 64 lanes; one highlighted element per level. Bottom: the real block map of one token and the exact "
     "read list the block-refine AGU issues (golden blk_agu, vectors blk_syn / blk_real).", 12, w=1550, align="left", h=50)
d.save(os.path.join(ROOT, "diagrams", "daily", "R14_2_Block_Refine_Zoom_F2.drawio")); print("ok")
