"""Figure R27.1 (format F6, CPU-microarchitecture style, pastel regions): RTL block 9, the LM-head top-K tracker
(rtl/bs_topk.sv, Run 27). Pink = input side (reduce beat, key, 4-wide pre-filter); yellow = insert FIFO + heap engine
(root register, sibling-pair RAM, one level per cycle); blue = phases and the sorted output to the scratchpad / VU pass 2;
orange accent = new in Run 27. Worked example: real Qwen3-0.6B head screen (S2.0, K = 512), prompt 'en' position 37.
Embedded charts R27_3 (inserts per tile) and R27_2 (results) [sim].
usage (repo root): python3 tools/runs/r27_fig1.py -> diagrams/daily/R27_1_TopK_Tracker_RTL_F6.drawio"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-16_run27_topk_rtl")
A = json.load(open(os.path.join(SIM, "analysis.json"))); G = A["real_groups"]; g5 = G["S2.0 K=512 (normal)"]; g1 = G["S2.0 Gumbel K=128"]
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
d = ZR("R27_1_TopK_Tracker_RTL_F6", 1700, 1900)
d.zt(20, 6, "Run 27: RTL block 9 (bs_topk) — LM-head top-K tracker on the reduce output (KV260 PL) — format F6", 20, w=1660, align="left", bold=True)
X, Y = 20, 60
# ---------------- input side
d.region(X, Y, 500, 700, P_FRONT)
d.zt(X + 10, Y + 6, "input: reduce beat → key → pre-filter", 15, w=480, align="left", bold=True)
d.stack3d(X + 20, Y + 50, 460, 70, n=3, dx=6, dy=6, fill="#ffffff", back_dashed=True,
          label="reduce beat (4 rows / cycle): rows 1024τ + y_row + 16k, y_int 36 b each\n(y_valid / y_ready, Run-23 queue)", sans=True, size=11)
d.ob(X + 20, Y + 150, 460, 70, "key = { y_int + 2^35 (sign bit flipped), ~row[17:0] }  (54 b)\nequal y → lower row wins;  rows ≥ n_rows (last-tile padding) ignored", fill=P_ORANGE_L, sans=True, size=11)
d.tl((X + 250, Y + 126), None, (X + 250, Y + 150), None, sw=1.5)
for k in range(4):
    d.trap(X + 20 + k * 116, Y + 250, 104, 50, f"key{k} > thr ?", fill="#ffffff", size=11)
d.tl((X + 250, Y + 220), None, (X + 250, Y + 250), None, sw=1.5)
d.ob(X + 20, Y + 320, 460, 54, "threshold register = heap root (live minimum); compared when the beat\nis accepted — a stale threshold only admits extra candidates", fill="#ffffff", sans=True, size=10)
d.ob(X + 20, Y + 400, 460, 150,
     "worked example [real, S2.0 screen, K = 512]\n\"… many students commute\" → screen top 3:\n"
     "  row 311 ' to'      y = 4 771 728\n  row 504 ' from'    y = 4 575 104\n  row 553 ' by'      y = 4 283 616\n"
     "  rank 512: row 47 482, y = 2 029 312 (final threshold)", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.zt(X + 20, Y + 565, f"real screens [sim]: S2.0 K = 512 {g5['ins'][0]}–{g5['ins'][2]} inserts per token,\n"
     f"Gumbel K = 128 {g1['ins'][0]}–{g1['ins'][2]}; 90 % of them in the first tiles (chart)", 12, w=470, h=50, align="left", color=MAROON, bold=True)
# ---------------- FIFO + heap
HX = X + 520
d.region(HX, Y, 560, 700, P_EXEC)
d.zt(HX + 10, Y + 6, "insert FIFO + min-heap engine (A3 §6.6)", 15, w=540, align="left", bold=True)
for k in range(8):
    d.ob(HX + 20 + k * 52, Y + 50, 46, 40, f"{k}", fill="#ffffff", sans=True, size=11)
d.zt(HX + 440, Y + 50, "FIFO 8\n≤ 4 in / cycle", 11, w=110, h=40, align="left")
d.hollow((X + 480, Y + 275), (HX + 20, Y + 70))
d.ob(HX + 20, Y + 110, 520, 44, "pop: key > live root ?  yes → replace the root and sift down (heapreplace); no → drop", fill="#ffffff", sans=True, size=11)
# heap tree
cx = HX + 280; lv = [(Y + 185, 1), (Y + 245, 2), (Y + 305, 4), (Y + 365, 8)]
for i, (yy, n) in enumerate(lv):
    span = 480 / n
    for j in range(n):
        xx = HX + 40 + span * j + span / 2 - 22
        node = (1 << i) + j
        fill = P_ORANGE_L if node == 1 else ("#ffffff" if node > 1 else "#ffffff")
        d.ob(xx, yy, 44, 34, str(node), fill=fill, sans=True, size=10, stroke=(P_ORANGE if node in (2, 3) else "#000000"), sw=(2 if node in (2, 3) else 1))
        if i < 3:
            for c in (0, 1):
                sp2 = 480 / (2 * n); cxx = HX + 40 + sp2 * (2 * j + c) + sp2 / 2
                d.tl((xx + 22, yy + 34), None, (cxx, yy + 60), None, sw=0.8, arrow=False)
d.zt(HX + 20, Y + 405, "⋮  K = 2^log2K ≤ 512 nodes (9 levels below the root)", 11, w=520, align="center")
d.ob(HX + 20, Y + 440, 250, 80, "node 1 = root register\n(threshold, 54 b)", fill=P_ORANGE_L, sans=True, size=11)
d.stack3d(HX + 290, Y + 440, 250, 80, n=2, dx=5, dy=5, fill=P_MEM, back_dashed=True,
          label="sibling-pair RAM: address p−1 =\nnodes {2p, 2p+1}, 256 × 108 b\nYosys: 2 RAMB36 [est]", sans=True, size=10)
d.ob(HX + 20, Y + 545, 520, 60, "sift-down, one level per cycle: read the children's pair → 3 compares in parallel\n(v>c0, v>c1, c0>c1) → write the parent half-word, read the next pair",
     fill="#ffffff", sans=True, size=11)
d.zt(HX + 20, Y + 620, f"insert = {A['cyc_per_insert_syn_asc128']:.0f} cycles at K = 128, {A['cyc_per_insert_syn_asc512']:.0f} at K = 512 [sim]\n"
     "(A3 Run 12 assumed ≤ 8 at K = 128)", 12, w=520, h=50, align="left", color=MAROON, bold=True)
# ---------------- phases / output
PX = HX + 580
d.region(PX, Y, 560 - 0, 700, P_MEM)
d.zt(PX + 10, Y + 6, "phases → sorted output", 15, w=540, align="left", bold=True)
ph = [("FILL", f"first K rows straight into the heap,\n1 per cycle ({g5['fill'][1]:.0f} cycles at K = 512)"),
      ("HEAPIFY", f"Floyd, nodes K/2 … 1\n({g5['heapify'][1]:.0f} cycles at K = 512)"),
      ("RUN", "pre-filter → FIFO → heapreplace\n(reduce stalls hidden in the tile period)"),
      ("OUTPUT", f"K extract-min steps, written\nmin → o_base+K−1 … max → o_base\n({g5['sort'][1]:.0f} cycles at K = 512, exposed)")]
for k, (a, b) in enumerate(ph):
    d.ob(PX + 20, Y + 50 + k * 110, 130, 80, a, fill=(P_ORANGE_L if k == 3 else "#ffffff"), sans=True, size=13)
    d.ob(PX + 160, Y + 50 + k * 110, 360, 80, b, fill="#ffffff", sans=True, size=11)
    if k < 3: d.tl((PX + 85, Y + 130 + k * 110), None, (PX + 85, Y + 160 + k * 110), None, sw=1.4)
d.ob(PX + 20, Y + 500, 500, 70, "scratchpad words (64 b): [57:40] row, [39:0] ok = y + 2^35\n= the golden topk.hex order (descending) → HEAD_CRC, VU pass 2", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.tl((PX + 270, Y + 460), None, (PX + 270, Y + 500), None, sw=1.5)
d.zt(PX + 20, Y + 590, f"{A['n_pass']} / {A['n_func']} runs bit-exact incl. 20 real-screen runs; 7 / 7 planted faults caught;\n"
     f"last tile not delayed in any real run (period 4 418 / 6 443) [sim]", 12, w=520, h=50, align="left", color=MAROON, bold=True)
d.hollow((HX + 540, Y + 480), (PX + 20, Y + 300))
for k, (f, t) in enumerate([(P_FRONT, "input / pre-filter"), (P_EXEC, "FIFO + heap"), (P_MEM, "phases / output"), (P_ORANGE_L, "Run 27")]):
    d.ob(X + 520 + k * 170, Y + 715, 150, 34, t, fill=f, stroke="none", size=13, sans=True)
d.separator(HX - 10, Y + 10, Y + 700); d.separator(PX - 10, Y + 10, Y + 700)
d.itlabel(X + 150, Y + 760, 200, "per beat"); d.itlabel(HX + 180, Y + 760, 200, "per insert"); d.itlabel(PX + 180, Y + 760, 200, "per token")
d.image(X, Y + 800, 1100, int(1100 * 2.8 / 7.5), os.path.join(SIM, "R27_3_inserts_per_tile.png"))
d.image(X, Y + 1220, 1640, int(1640 * 3.7 / 12), os.path.join(SIM, "R27_2_topk_rtl_results.png"))
d.zt(X + 1120, Y + 820, "Measure → inserts concentrate in the first tiles\n(Qwen3's frequent tokens have low ids), so the\nFIFO + 10-cycle inserts keep up and every stall\nfits inside one tile period.", 13, w=500, h=100, align="left", italic=True)
d.tri((X + 1110, Y + 950), (X + 1500, Y + 950), label="Measure →", size=13)
d.zt(X, Y + 1760, "Figure R27.1 (format F6). RTL block 9: the reduce output (pink) is turned into 54-b keys and pre-filtered against the heap "
     "minimum; candidates go through an 8-entry FIFO into a min-heap (yellow: root register + a sibling-pair RAM, one level per cycle). "
     "After the last tile the heap is emitted in the golden order (blue). Charts: inserts per tile on a real screen; RTL vs golden counters, "
     "time per token and the planted-fault matrix [sim].", 12, w=1660, h=70, align="left")
d.save(os.path.join(OUT, "R27_1_TopK_Tracker_RTL_F6.drawio")); print("ok")
