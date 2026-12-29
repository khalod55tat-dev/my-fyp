"""Figure R46.1 (format F6, CPU-microarchitecture style, pastel regions): the fp16 Y writer (block 13, rtl/bs_ywr.sv) in a
near-memory unit (Run 46). Left: the unit's DRAM image with the new SS region (4 bank sub-regions). Middle: bs_core with
bs_ctrl (9th descriptor word = s_x), the HP-port mux (SS loader -> engine -> refine), the reduce and the Y-writer pipeline
Y0..Y9. Right: the scratchpad Y words = the A4 Y packet, with the real worked example (layer-2 down, position 0, the
massive-activation row) and the embedded R46_2 chart.
usage (repo root): python3 tools/runs/r46_fig1.py"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-29_run46_y16_writer")
A = json.load(open(os.path.join(SIM, "analysis.json"))); W = json.load(open(os.path.join(SIM, "worked_example.json")))
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
from PIL import Image
a, b = Image.open(os.path.join(SIM, "R46_2_y16_writer.png")).size; H2 = int(1640 * b / a)
d = ZR("R46_1_fp16_Y_Writer_F6", 1700, 990 + H2 + 120)
d.zt(20, 6, "Run 46: fp16 Y writer at the reduce output — the unit returns finished fp16 rows (A4 Y packet), y_int never leaves it — format F6", 20, w=1660, align="left", bold=True)
X, Y = 20, 60
# ---------------- DRAM
d.region(X, Y, 430, 800, P_MEM)
d.zt(X + 10, Y + 6, "unit DRAM image (its rank)", 15, w=410, align="left", bold=True)
for k, (t, f) in enumerate([("N0 planes (P0 / P1)", "#ffffff"), ("N1 planes (R0 / R1)", "#ffffff"), ("SC: s8 per (row, group)", "#ffffff")]):
    d.ob(X + 20, Y + 45 + k * 48, 390, 40, t, fill=f, sans=True, size=11)
d.ob(X + 20, Y + 195, 390, 50, "SS (new): fp16 S_i per row, 2 B\nSS_base = SC_base + n_tiles · (d_in/128) · h", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.stack3d(X + 20, Y + 265, 390, 120, n=4, dx=6, dy=6, fill="#ffffff", back_dashed=True,
          label="4 bank sub-regions, d_out/2 B each\nsub-region k: rows with row[5:4] = k\n(16k … 16k+15, 64+16k …), row order\nport k reads sub-region k → bank k", sans=True, size=10.5)
d.ob(X + 20, Y + 405, 390, 130, f"worked example (real, {W['case']}):\nrow {W['row']} → row[5:4] = {W['bank']} → sub-region {W['bank']}\nbyte SS_base + {W['bank']}·512 + 2·(16·{W['row'] >> 6} + {W['row'] & 15})\n= {W['ss_byte']:#x}: S_i = 0x{W['S_bits']} = {W['S_i']:.6g}\n({W['n_sub']} of the 1 024 S_i are fp16 subnormals: kept)", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(X + 20, Y + 555, 390, 110, "no new descriptor word: SS follows SC, and\ns_x travels with x (scratchpad word x_src + d_in/4,\nthe A4 X packet \"INT8 x + fp32 s_x\")\nw0[7] = y16_en", fill="#ffffff", sans=True, size=10.5)
d.ob(X + 20, Y + 685, 390, 95, "SS bytes per job = 2 · d_out: +0.17 … 0.51 % of\nthe bytes the engine reads (8 real matrices);\nreads ≤ 16 beats, never across 256 B", fill="#ffffff", sans=True, size=10.5)
# ---------------- core
LX = X + 450
d.region(LX, Y, 650, 800, P_EXEC)
d.zt(LX + 10, Y + 6, "bs_core (unit engine) + bs_ywr (block 13)", 15, w=630, align="left", bold=True)
d.ob(LX + 20, Y + 45, 300, 70, "bs_ctrl: DESC reads w0..w7, then\n(y16_en) a 9th word: s_x; checks:\nno topk / STREAM, d_out ≤ 8 192", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(LX + 330, Y + 45, 300, 70, "front-end + planner (unchanged)\nfirst engine read at d/4 + 69 cycles\n→ the SS load hides behind it", fill="#ffffff", sans=True, size=10.5)
d.ob(LX + 20, Y + 130, 610, 60, "HP-port mux (A3 §6.3 ports): SS loader while ld_busy → engine (sees ARREADY = 0 meanwhile) → refine (head)\nBEATS_TOTAL = planned + d_out/8; BEATS_PLANNED unchanged", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.stack3d(LX + 20, Y + 205, 270, 95, n=4, dx=6, dy=6, fill="#ffffff", back_dashed=True, label="4 replay slices + lanes\n+ drain (unchanged)", sans=True, size=10.5)
d.ob(LX + 330, Y + 205, 300, 95, "reduce: 4 rows / cycle\nbeat {τ, r, 4 × 36 b}, rows r + 16k\ny_ready ← Y writer credits", fill="#ffffff", sans=True, size=10.5)
stg = [("Y0", "accept\nSS addr"), ("Y1", "S_i fp16\n→ fp32"), ("Y1–3", "c = q4·S_i\nfmul"), ("Y0–3", "fp32(y_int)\ni2f"), ("Y4–6", "z = y·c\nfmul"), ("Y7–8", "fp32 → fp16\nRNE, sat."), ("Y9", "FIFO 16\ncredits")]
for k, (n, t) in enumerate(stg):
    hi = n in ("Y7–8", "Y0")
    d.ob(LX + 20 + k * 87, Y + 325, 80, 70, f"{n}\n{t}", fill=P_ORANGE_L if hi else "#ffffff", stroke=P_ORANGE if hi else "#000000", sw=2 if hi else 1, sans=True, size=9.5)
d.zt(LX + 20, Y + 400, "× 4 lanes (rows r, r+16, r+32, r+48); free running, no clock enable; q4 = s_x·2⁻⁴ exact (bs_refine f_q4)", 10.5, w=610, align="left")
d.stack3d(LX + 20, Y + 430, 280, 95, n=4, dx=6, dy=6, fill="#ffffff", back_dashed=True, label="SS banks 0..3\n256 × 128 b (8 rows / word)\nlane k reads bank k", sans=True, size=10.5)
d.ob(LX + 330, Y + 430, 300, 95, "fp16 rule: round to nearest even,\nsubnormals kept, |z| > 65 504 →\n±65 504 (no inf on the link), −0 kept", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
syn = A["synth"].get("bs_ywr", "")
d.ob(LX + 20, Y + 545, 610, 75, "Yosys [est, not Vivado]: " + syn.replace(" | Longest topological path in bs_ywr", ";  LUT levels").replace("(length=", "").replace("):", "") +
     "\nbs_ctrl " + A["synth"].get("bs_ctrl_run45", "").split("|")[0].strip() + " → " + A["synth"].get("bs_ctrl_run46", "").split("|")[0].strip(), fill="#ffffff", sans=True, size=10)
S = A["sets"]; tot = sum(v["n"] for v in S.values()); ps = sum(v["pas"] for v in S.values())
d.ob(LX + 20, Y + 640, 610, 140, f"tb_core46 [sim, Icarus, Run-12 BFM]: {ps} / {tot} runs bit-exact (every fp16 word once)\n"
     f"synthetic M0 / M1 / M3 × hs 0..3, moved regions, saturation / subnormal / flush / S_i-subnormal edge cases,\n"
     f"scratchpad ready 70 / 30 %, harsh BFM; real Qwen3-0.6B: {S.get('real', {}).get('pas', 0)} / {S.get('real', {}).get('n', 0)} (incl. L0 qkv h 128, L2 down pos. 0)\n"
     f"planted faults FAULT_YW 1–6: " + ", ".join(f.split(":")[0].split("=")[1] + (" ✓" if "DETECTED" in f else " ?") for f in A["faults"]) +
     ("\n" + A["yint"][0] if A["yint"] else ""), fill="#ffffff", sans=True, size=10)
# ---------------- out
UX = LX + 670
d.region(UX, Y, 550, 800, P_FRONT)
d.zt(UX + 10, Y + 6, "scratchpad Y region = A4 Y packet → host", 15, w=530, align="left", bold=True)
d.ob(UX + 20, Y + 45, 510, 75, "one 64-b word per reduce beat:\n{y16(r+48), y16(r+32), y16(r+16), y16(r)}\nat y_dst + τ·h/4 + r[9:6]·16 + r[3:0]  →  n_tiles·h/4 words", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.bmatrix(UX + 30, Y + 140, 4, 16, cell=14, gap=3, hi=[(W["bank"], W["y_word"])])
d.zt(UX + 330, Y + 140, "16 words = 64 rows\nrow = lane·16 + word\n(orange: row 35)", 10.5, w=200, align="left")
d.ob(UX + 20, Y + 230, 510, 190, f"worked example (real Qwen3-0.6B, layer 2 down, position 0)\n"
     f"y_int = {W['y_int']:,}  (25 b; ≤ 29 b over every matrix)\n"
     f"s_x = {W['s_x']:.6g},  q4 = s_x·2⁻⁴,  S_i = {W['S_i']:.6g}\n"
     f"c = q4·S_i = {W['c']:.6g}\n"
     f"z = fp32(y_int)·c = {W['z']:.2f}\n"
     f"y16 = 0x{W['y16']} = {W['y16_value']:g}  (11 b mantissa: step 4)\n"
     f"→ word {W['y_word']}, lane {W['lane_in_word']} of the Y region", fill="#ffffff", sans=True, size=10.5)
r = A["real"]
d.ob(UX + 20, Y + 440, 510, 130, f"real outputs of all 112 matrices, 132 positions [meas]:\nmax |z| = {r['max_abs_z']:.0f} (layer 2 down, pos. 0) → 11× below 65 504\n"
     f"0 saturated, {r['sub']} fp16-subnormal, {r['flushed']} flushed of {r['rows']/1e6:.1f} M rows\nrel. error ≤ {r['rel_max_normal']:.1e} (= 2⁻¹¹)", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
P = A["prompts"]
d.ob(UX + 20, Y + 590, 510, 95, "KL to the fp32 run (en / code) [meas]: fp16 " + " / ".join(f"{P[p]['kl_A_B_mean']:.3f}" for p in P) +
     "\n1-ulp control " + " / ".join(f"{P[p]['kl_A_C_mean']:.3f}" for p in P) + "  → same size: the quantised model is\nchaotic in its inputs; vs FP: fp32 " +
     " / ".join(f"{P[p]['kl_FP_A_mean']:.3f}" for p in P) + ", fp16 " + " / ".join(f"{P[p]['kl_FP_B_mean']:.3f}" for p in P), fill="#ffffff", sans=True, size=10)
Lk = A["link"]
d.ob(UX + 20, Y + 705, 510, 75, f"link per token (Qwen3-0.6B, all matrix rows):\n{Lk['yint_MB']:.2f} MB of y_int words → {Lk['y16_MB']:.2f} MB of fp16 (4×);\nhost final-scale pass removed", fill="#ffffff", sans=True, size=10.5)
for k, (fc, tx) in enumerate([(P_MEM, "DRAM"), (P_EXEC, "unit engine"), (P_FRONT, "output / link"), (P_ORANGE_L, "Run-46 change / result")]):
    d.ob(X + 470 + k * 200, Y + 815, 180, 34, tx, fill=fc, stroke="none", size=13, sans=True)
d.separator(LX - 10, Y + 10, Y + 800); d.separator(UX - 10, Y + 10, Y + 800)
d.itlabel(X + 120, Y + 860, 200, "per matrix"); d.itlabel(LX + 220, Y + 860, 200, "per beat"); d.itlabel(UX + 170, Y + 860, 200, "per token")
d.tri((X + 700, Y + 905), (X + 1100, Y + 905), label="Measure →", size=13)
d.image(X, Y + 925, 1640, H2, os.path.join(SIM, "R46_2_y16_writer.png"))
d.zt(X, Y + 940 + H2, "Figure R46.1 (format F6). The fp16 Y writer: S_i comes from a new SS region after SC (loaded into 4 banks before the engine's first read), "
     "s_x from the word after x; each reduce beat is scaled (A3 §7.5) and rounded to fp16 in a 9-cycle pipeline and leaves as one 64-b word. Chart: (a) max |z| "
     "per matrix on real Qwen3-0.6B vs the fp16 range [meas]; (b) KL of the fp16 path vs a 1-ulp control [meas]; (c) cycles added by the SS load [sim]; (d) link bytes per token.", 12, w=1660, h=70, align="left")
d.save(os.path.join(OUT, "R46_1_fp16_Y_Writer_F6.drawio")); print("ok")
