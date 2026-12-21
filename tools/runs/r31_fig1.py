"""Figure R31.1 (format F6, CPU-microarchitecture style, pastel regions): RTL block 11 rtl/bs_refine.sv, the LM-head
pass 2 (Run 31). Pink = inputs (top-K row list from bs_topk, x, CSRs) and the new split row-major copy layout in DDR4;
yellow = bs_refine (list intake + Gumbel lane, 4 slices on HP0-HP3 with 16 INT8 MACs each, stage A integer combine,
stage B fp32 final scale / Gumbel score / pick); blue = result words and token with the real 'en' position-37 worked
example. Embedded charts R31_2 (time) and R31_3 (verification) [sim, meas].
usage (repo root): python3 tools/runs/r31_fig1.py -> diagrams/daily/R31_1_LMHead_Pass2_Refine_F6.drawio"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-21_run31_vu_pass2")
A = json.load(open(os.path.join(SIM, "analysis.json"))); P5 = A["perf"]["syn_k512"]; P1 = A["perf"]["syn_g128"]
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
d = ZR("R31_1_LMHead_Pass2_Refine_F6", 1700, 2150)
d.zt(20, 6, "Run 31: LM-head pass 2 in RTL (block 11, rtl/bs_refine.sv) — top-K rows → INT8 refine on HP0–HP3 → fp32 logits → token — format F6", 20, w=1660, align="left", bold=True)
X, Y = 20, 60
# ---------------- inputs + DDR layout
d.region(X, Y, 500, 740, P_FRONT)
d.zt(X + 10, Y + 6, "inputs + row-major copy in DDR4", 15, w=480, align="left", bold=True)
d.ob(X + 20, Y + 45, 460, 60, "bs_topk (block 9): K row ids in tracker order\n(K 512 greedy / K 128 Gumbel), one per extract step", fill="#ffffff", sans=True, size=10.5)
d.ob(X + 20, Y + 115, 220, 50, "x: 1 024 INT8 (q8 of h)\n64 words × 16 B", fill="#ffffff", sans=True, size=10)
d.ob(X + 250, Y + 115, 230, 50, "CSRs: s_x, 1/T, gumbel_en,\nTOK, round keys (bs_gumbel)", fill="#ffffff", sans=True, size=10)
d.zt(X + 20, Y + 180, "split layout (new, A3 §5):", 12.5, w=460, align="left", bold=True)
d.stack3d(X + 30, Y + 215, 300, 130, n=4, dx=6, dy=6, fill="#ffffff", back_dashed=True,
          label="Q region: row r at q_base + 1 024 r\n1 024 INT8 q = 16 t + r\n= 4 chunks of 256 B\nchunk c → HP port c", sans=True, size=10.5)
for c in range(4):
    d.ob(X + 350 + (c % 2) * 65, Y + 220 + (c // 2) * 50, 58, 40, f"chunk {c}\n→ HP{c}", fill=P_ORANGE_L, stroke=P_ORANGE, sans=True, size=9.5)
d.ob(X + 30, Y + 375, 450, 60, "scale region: row r at sc_base + 16 r\n{S_i fp16 [79:64], s8 groups 7 … 0 [63:0]} — one 16-B beat", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.zt(X + 30, Y + 450, "1 040 B per row (A3.1: 1 034 B in one record); every read 16-B aligned,\nQ reads 256-B aligned, never across 4 KB; K 512 → 532 KB per token", 11, w=460, h=44, align="left")
d.ob(X + 30, Y + 510, 450, 80, f"read schedule, list entry k (row r):\nport c reads Q chunk c (16 beats); port k mod 4 first reads\nthe scale beat → {A['real']['real_en_p37_greedy_K512']['K'] * 5 // 4} reads per port at K 512, ≤ 16 outstanding",
     fill="#ffffff", sans=True, size=10.5)
d.zt(X + 20, Y + 615, f"S_i are fp16 SUBNORMALS for 71 % of the head rows and\n38–87 % of layer rows [meas]: the fp16 → fp32 step must\nbe exact (no flush-to-zero; planted fault F9 caught)", 12, w=470, h=70, align="left", color=MAROON, bold=True)
# ---------------- bs_refine
HX = X + 520
d.region(HX, Y, 600, 740, P_EXEC)
d.zt(HX + 10, Y + 6, "bs_refine (block 11)", 15, w=580, align="left", bold=True)
d.ob(HX + 20, Y + 45, 270, 70, "list intake: ≤ 24 rows in flight\nrow FIFO + 4 request FIFOs", fill="#ffffff", sans=True, size=10.5)
d.ob(HX + 310, Y + 45, 270, 70, "Gumbel lane (bs_gnu_lane):\ng = ROM(Speck(TOK, row)), 30 cycles", fill="#ffffff", sans=True, size=10.5)
d.stack3d(HX + 20, Y + 145, 560, 120, n=4, dx=6, dy=6, fill="#ffffff", back_dashed=True,
          label="slice c (× 4, one per HP port): AR issue (scale beat | Q chunk), ≤ 16 outstanding\nR beat → 16 INT8 × INT8 products → adder tree → group sums\nP(2c), P(2c+1) per row (22 b) → FIFO 4", sans=True, size=10.5)
d.tl((HX + 155, Y + 115), None, (HX + 155, Y + 145), None, sw=1.3)
d.ob(HX + 20, Y + 300, 560, 66, "stage A (row order): y2 = Σ_g s8_g · P_g   (one 9 × 22-b multiply per cycle, 8 cycles;\n|y2| < 2^33: 34-b signed, real head ≤ 26 b)", fill="#ffffff", sans=True, size=10.5)
d.tl((HX + 300, Y + 271), None, (HX + 300, Y + 300), None, sw=1.3)
d.ob(HX + 20, Y + 395, 560, 120, "stage B (fp32, RNE, flush-to-zero results; A3 §7.5):\nc = (s_x · 2^-4) · fp32(S_i)          z = fp32(y2) · c\nGumbel: score = fp32(z · 1/T) + g · 2^-11     greedy: score = z\npick: max score, ties → lower row (−0 = +0)   — 5 cycles per row",
     fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.tl((HX + 300, Y + 366), None, (HX + 300, Y + 395), None, sw=1.3)
d.tl((HX + 445, Y + 115), None, (HX + 445, Y + 300), None, color=ORANGE, sw=2)
d.zt(HX + 450, Y + 275, "g", 11, w=20, align="left", color=ORANGE)
d.zt(HX + 20, Y + 540, f"port-bound: {P5['cyc_per_row_ideal']:.2f} cycles per row with ideal ports (bound 16.25),\n"
     f"{P5['cyc_per_row_nominal']:.1f} with the randomised BFM; list periods ≤ 20 cycles cost nothing,\nso pass 2 can consume the tracker's 10-cycle extracts directly", 11.5, w=570, h=66, align="left")
d.zt(HX + 20, Y + 620, f"{A['n_pos_pass']} / {A['n_pos']} positive runs PASS, {A['faults_caught']} / {A['n_faults']} planted faults caught,\nRRESP error flagged on 2 / 2 [sim]", 12, w=570, h=50, align="left", color=MAROON, bold=True)
d.hollow((X + 480, Y + 250), (HX + 20, Y + 205))
# ---------------- results
PX = HX + 620
d.region(PX, Y, 520, 740, P_MEM)
d.zt(PX + 10, Y + 6, "results → scratchpad / VU sampler", 15, w=500, align="left", bold=True)
d.hollow((HX + 580, Y + 430), (PX + 20, Y + 85))
d.ob(PX + 20, Y + 45, 480, 60, "one word per row, list order: {[49:32] row, [31:0] z}\n(for HEAD_CRC and top-k / min-p sampling) + token row", fill="#ffffff", sans=True, size=10.5)
d.zt(PX + 20, Y + 125, "worked example: real Qwen3-0.6B head, 'en' position 37:", 12, w=480, align="left", bold=True)
ex = [(311, "' to'", 20.124514), (504, "' from'", 19.419859), (553, "' by'", 18.248348), (1119, "' into'", 15.886549)]
for k, (r, t, z) in enumerate(ex):
    d.ob(PX + 20, Y + 160 + k * 42, 480, 36, f"k = {k}: row {r} {t}   z = {z:.6f}" + ("   ← pick" if k == 0 else ""), fill=(P_ORANGE_L if k == 0 else "#ffffff"),
         stroke=(P_ORANGE if k == 0 else "#000000"), sans=True, size=10.5)
d.zt(PX + 20, Y + 335, "… 512 words, all bit-exact with the golden headspec pass 2", 11, w=480, align="left")
d.ob(PX + 20, Y + 375, 480, 110, f"real set [sim]: 14 cases (2 prompts, 5 positions;\ngreedy K 512, Gumbel K 128 at T 0.7 / 1.0 / 1.5),\nnominal + harsh BFM: 28 / 28 PASS. Pick = the full INT8\nhead's pick (same noise) in {A['real_eq_full']} / {A['n_real']} cases [meas, golden]",
     fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(PX + 20, Y + 505, 480, 90, f"time per token at 250 MHz [sim]: K 512 {P5['us_nominal']:.1f} µs (harsh {P5['us_harsh']:.0f}),\nK 128 {P1['us_nominal']:.1f} µs (A3 estimate ≈ 13 µs); pass 1 = 3.17 ms\n→ pass 2 = {100*A['context']['pass2_K512_share_of_head']:.1f} % of the head at K 512",
     fill="#ffffff", sans=True, size=10.5)
for k, (f, t) in enumerate([(P_FRONT, "inputs / DDR layout"), (P_EXEC, "bs_refine"), (P_MEM, "results"), (P_ORANGE_L, "Run 31")]):
    d.ob(X + 500 + k * 180, Y + 755, 160, 34, t, fill=f, stroke="none", size=13, sans=True)
d.separator(HX - 10, Y + 10, Y + 740); d.separator(PX - 10, Y + 10, Y + 740)
d.itlabel(X + 150, Y + 800, 200, "per token"); d.itlabel(HX + 200, Y + 800, 200, "per row"); d.itlabel(PX + 160, Y + 800, 200, "per token")
d.image(X, Y + 840, 1640, int(1640 * 4.6 / 13), os.path.join(SIM, "R31_2_refine_time.png"))
d.tri((X + 900, Y + 1425), (X + 1300, Y + 1425), label="Measure →", size=13)
d.image(X, Y + 1440, 1640, int(1640 * 4.4 / 13), os.path.join(SIM, "R31_3_refine_verif.png"))
d.zt(X, Y + 2005, "Figure R31.1 (format F6). The LM-head pass 2 is RTL: the tracker's rows are re-read from a split row-major copy "
     "(Q chunks one per HP port, one scale beat per row), refined at INT8 with 64 MACs, scaled in fp32 exactly as A3 §7.5 and picked "
     "(greedy or Gumbel). Charts: time per row vs list period and per token; verification, planted faults and the fp16-subnormal S_i share [sim, meas].",
     12, w=1660, h=80, align="left")
d.save(os.path.join(OUT, "R31_1_LMHead_Pass2_Refine_F6.drawio")); print("ok")
