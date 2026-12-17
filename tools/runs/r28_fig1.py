"""Figure R28.1 (format F6, CPU-microarchitecture style, pastel regions): RTL block 10, the Gumbel noise unit
(rtl/bs_gumbel.sv, Run 28) between the reduce output and the top-K tracker (bs_topk, block 9). Pink = row id + Speck32/64
counter-mode pipeline (22 stages, 4 lanes as stacked copies); yellow = segmented ROM, DSP scale, round, sat36;
blue = key stream into bs_topk and the VU pick; orange accent = new in Run 28. Worked example: real Qwen3-0.6B S2.0
screen, prompt 'en' position 37, T = 1. Embedded charts R28_3 (noise values vs Gumbel law) and R28_2 (results) [sim].
usage (repo root): python3 tools/runs/r28_fig1.py -> diagrams/daily/R28_1_Gumbel_Noise_Unit_RTL_F6.drawio"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-17_run28_gumbel_rtl")
A = json.load(open(os.path.join(SIM, "analysis.json"))); S = A["synth"]; WX = json.load(open(os.path.join(SIM, "worked_example.json")))
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
d = ZR("R28_1_Gumbel_Noise_Unit_RTL_F6", 1700, 1960)
d.zt(20, 6, "Run 28: RTL block 10 (bs_gumbel) — Gumbel noise unit in front of the top-K tracker (KV260 PL, LM-head pass 1) — format F6", 20, w=1660, align="left", bold=True)
X, Y = 20, 60
# ---------------- PRNG side
d.region(X, Y, 520, 720, P_FRONT)
d.zt(X + 10, Y + 6, "row id → Speck32/64 counter mode (s0 … s22)", 15, w=500, align="left", bold=True)
d.stack3d(X + 20, Y + 50, 480, 64, n=3, dx=6, dy=6, fill="#ffffff", back_dashed=True,
          label="reduce beat: 4 rows / cycle, row = 1024τ + y_row + 16k (18 b), y_int 36 b", sans=True, size=11)
d.ob(X + 20, Y + 140, 480, 50, "block = { TOK[13:0], row[17:0] }  (32 b, x = upper word)   — TOK = token counter CSR", fill=P_ORANGE_L, sans=True, size=11)
d.tl((X + 260, Y + 120), None, (X + 260, Y + 140), None, sw=1.5)
for k in range(5):
    yy = Y + 215 + k * 56
    lab = ["round 0:  x = ((x ⋙ 7) + y) ⊕ k0 ;  y = (y ⋘ 2) ⊕ x", "round 1  (k1)", "⋮   one ARX round per pipeline stage", "round 20  (k20)", "round 21  (k21)  →  v = {x, y}"][k]
    d.stack3d(X + 40, yy, 430, 40, n=4 if k != 2 else 1, dx=4, dy=4, fill="#ffffff", back_dashed=True, label=lab, sans=True, size=10)
d.ob(X + 20, Y + 505, 210, 70, "key schedule (bs_gnu_ks)\nseed_load → 21 cycles\n22 round keys, shift reg.", fill=P_MEM, sans=True, size=10)
d.hollow((X + 230, Y + 540), (X + 300, Y + 470))
d.ob(X + 250, Y + 505, 250, 70, "GSEED (64 b) CSR\nper seed, not per token\n(Beaulieu test vector passes)", fill="#ffffff", sans=True, size=10)
d.zt(X + 20, Y + 600, f"4 lanes = 4 stacked copies (one per reduce row);\nno state: any order, the VU regenerates the same v.\n"
     f"Yosys [est]: ≈ {S['bs_gnu_lane_carry0']['LUT']:,} LUT per lane, mostly the 22 × 16-b ARX rounds", 12, w=490, h=80, align="left", color=MAROON, bold=True)
# ---------------- ROM / scale
HX = X + 540
d.region(HX, Y, 540, 720, P_EXEC)
d.zt(HX + 10, Y + 6, "segmented Gumbel ROM → scale → sat36 (s23 … s29)", 15, w=520, align="left", bold=True)
d.ob(HX + 20, Y + 50, 500, 60, "s23: s = leading ones of v (≤ 31)      s24: m = 6 bits after the first zero\nindex = (s ≪ 6) | m   (11 b)", fill="#ffffff", sans=True, size=11)
d.hollow((X + 470, Y + 450), (HX + 20, Y + 80))
d.stack3d(HX + 20, Y + 135, 500, 80, n=2, dx=5, dy=5, fill=P_MEM, back_dashed=True,
          label="s25: ROM 2 048 × 17 b (Q5.11), g = −ln(−ln u_mid)\nrange −1.71 … 21.78  — 1 RAMB36 per lane [est]\n(dual-port sharing → 2 per unit)", sans=True, size=10)
d.ob(HX + 20, Y + 240, 240, 64, "s26: p = g × GSCALE\n17 × 18 b → 1 DSP48E2", fill="#ffffff", sans=True, size=11)
d.ob(HX + 280, Y + 240, 240, 64, "s27: q = p ⋙ (GSH − 1)\ns28: n = (q + 1) ⋙ 1", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.tl((HX + 260, Y + 272), None, (HX + 280, Y + 272), None, sw=1.4)
d.ob(HX + 20, Y + 330, 500, 64, "s29: key = sat36(y_int + n)   (overflow = top 4 bits of the 39-b sum differ)\ngumbel_en = 0 → key = y_int (same 30-cycle latency)", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.tl((HX + 270, Y + 304), None, (HX + 270, Y + 330), None, sw=1.4)
d.ob(HX + 20, Y + 420, 500, 160, WX["text"], fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.zt(HX + 20, Y + 600, f"(p + 2^(GSH−1)) ⋙ GSH = ((p ⋙ (GSH−1)) + 1) ⋙ 1: same bits, one adder\nless per stage. Unit: {S['bs_gumbel']['LUT']:,} LUT, {S['bs_gumbel']['FF']:,} FF, "
     f"{S['bs_gumbel']['SRL']} SRL,\n{S['bs_gumbel']['DSP']} DSP, {S['bs_gumbel']['RAMB36']} RAMB36, {S['bs_gumbel']['levels']} LUT levels (39-b add) [est]", 12, w=510, h=80, align="left", color=MAROON, bold=True)
# ---------------- tracker / VU
PX = HX + 560
d.region(PX, Y, 540, 720, P_MEM)
d.zt(PX + 10, Y + 6, "key stream → bs_topk (block 9) → VU", 15, w=520, align="left", bold=True)
d.hollow((HX + 520, Y + 362), (PX + 20, Y + 90))
st = [("valid shift reg.", "30 stages, one stall enable:\nadv = !k_valid ∨ k_ready  (= y_ready)"),
      ("bs_topk", "keys {key + 2^35, ~row} → pre-filter →\nFIFO 8 → heap, K = 128 in Gumbel mode"),
      ("output", "top-K rows in the golden order →\nscratchpad → VU pass 2 (INT8 rows)"),
      ("VU pick", "regenerates g for the K rows (same\nSpeck + ROM), argmax(z/T + g), ties → lower row")]
for k, (a, b) in enumerate(st):
    d.ob(PX + 20, Y + 50 + k * 110, 140, 80, a, fill=(P_ORANGE_L if k == 0 else "#ffffff"), sans=True, size=12)
    d.ob(PX + 170, Y + 50 + k * 110, 350, 80, b, fill="#ffffff", sans=True, size=10.5)
    if k < 3: d.tl((PX + 90, Y + 130 + k * 110), None, (PX + 90, Y + 160 + k * 110), None, sw=1.4)
R1 = [e for e in A["real"] if e["tag"].endswith("_T1.0")]
d.zt(PX + 20, Y + 500, f"{A['n_chain_pass']} / {A['n_chain_func']} chain runs + {A['n_lane_pass']} / {A['n_lane']} lane runs bit-exact;\n"
     f"{A['keys_checked']:,} keys checked; 7 / 7 planted faults caught [sim]\n"
     f"real T = 1: inserts {min(e['ins'] for e in R1)}–{max(e['ins'] for e in R1)} per token = Run 27 exactly;\n"
     f"latency {A['latency_cycles'][0]} cycles, i.e. done +{A['real_T1_done_minus_run27'][0]} cycles per token", 12, w=510, h=110, align="left", color=MAROON, bold=True)
for k, (f, t) in enumerate([(P_FRONT, "PRNG (Speck)"), (P_EXEC, "ROM / scale / sat"), (P_MEM, "tracker / VU"), (P_ORANGE_L, "Run 28")]):
    d.ob(X + 540 + k * 170, Y + 735, 150, 34, t, fill=f, stroke="none", size=13, sans=True)
d.separator(HX - 10, Y + 10, Y + 720); d.separator(PX - 10, Y + 10, Y + 720)
d.itlabel(X + 160, Y + 780, 200, "per row"); d.itlabel(HX + 170, Y + 780, 200, "per row"); d.itlabel(PX + 170, Y + 780, 200, "per token")
d.image(X, Y + 820, 1120, int(1120 * 3.8 / 12), os.path.join(SIM, "R28_3_noise_hist.png"))
d.image(X, Y + 1210, 1640, int(1640 * 3.9 / 13), os.path.join(SIM, "R28_2_gumbel_rtl_results.png"))
d.zt(X + 1150, Y + 840, "Measure → the ROM values the RTL produced follow\nthe Gumbel law out to g ≈ 15 on 759 680 real rows;\n"
     "the far tail (to 21.8) is what a flat 16-bit LUT\ncannot express (Run 14: TV 0.017 vs 5·10⁻⁵).", 13, w=490, h=100, align="left", italic=True)
d.tri((X + 1140, Y + 970), (X + 1560, Y + 970), label="Measure →", size=13)
d.zt(X, Y + 1720, "Figure R28.1 (format F6). RTL block 10: each reduce row's id and the token counter are encrypted by a 22-stage Speck32/64 "
     "pipeline (pink, 4 lanes); the leading-one count and 6 more bits index the segmented Gumbel ROM, one DSP scales g to y LSBs, and a "
     "saturating add forms the key (yellow). The key stream feeds bs_topk unchanged in format (blue). Charts: noise values vs the exact "
     "Gumbel law; inserts / resources / planted faults [sim, est].", 12, w=1660, h=70, align="left")
d.save(os.path.join(OUT, "R28_1_Gumbel_Noise_Unit_RTL_F6.drawio")); print("ok")
