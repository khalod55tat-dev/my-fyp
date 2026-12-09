"""R14.1 (Run 14): the Gumbel noise unit between the tile-end reduce and the top-K tracker, reference format F6
(CPU-microarchitecture: pastel regions, rotated labels, stacked dashed copies, orange queue trapezoid, hollow arrows, Calibri).
Pink = per-token set-up by the firmware (seed -> Speck round keys, T and c -> GSCALE / GSH CSRs); yellow = per-row datapath
at the reduce rate (4 rows/cycle -> 4 noise units): counter {tok, row} -> Speck32/64 (22 ARX stages) -> v32 -> leading-one
detector + shifter -> segmented Gumbel ROM (2 048 x 17 b) -> 1 DSP (x GSCALE, >>> GSH) -> sat36 add -> 4-wide pre-filter ->
insert FIFO -> heap; blue = VU pass 2 (regenerates g for the K rows; argmax(z/T + g)). Embedded: the real R14_3 chart.
Numbers: tv_full_T*.json, vectors_summary.json, sv/sv_results.txt [meas / sim]; resource figures [est]."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-09_run14_gumbel_blkagu")
T1 = json.load(open(os.path.join(SIM, "tv_full_T1.0.json"))); VS = json.load(open(os.path.join(SIM, "vectors_summary.json")))
L = open(os.path.join(SIM, "sv", "sv_results.txt")).read().split("\n")
npass = sum(1 for l in L if l.startswith("tb_") and l.endswith("PASS")); nfail = sum(1 for l in L if l.startswith("tb_") and l.endswith("FAIL"))
d = ZR("R14_1_Gumbel_Noise_Unit_F6", 1600, 1120)
def zs(*a, **k):
    r = d.zt(*a, **k); c = list(d.cells[-1]); c[7] = c[7].replace(F, SANS); d.cells[-1] = tuple(c); return r
zs(20, 8, "Gumbel noise unit (A3 §6.6 Gumbel mode, bit-exact since Run 14): reduce → noise → top-K tracker → VU pick", 20, w=1560, align="left", bold=True)
# pink: firmware / CSRs
d.region(20, 60, 300, 620, P_FRONT); zs(30, 66, "Per token (firmware, CSRs)", 15, w=280, bold=True)
d.ob(40, 105, 260, 80, "GSEED (64 b) → Speck32/64 key\nschedule → 22 round keys\n(once per seed; 21 steps)", fill="#ffffff", sans=True, size=12)
d.ob(40, 200, 260, 95, "c = s_x·S/16 (logit per y LSB),\nT → GSCALE (18 b) and GSH (5 b):\nGSCALE/2^GSH ≈ (T/c)/2^11\nreal: GSCALE 1.3–2.6·10^5, GSH 9–12", fill="#ffffff", sans=True, size=12)
d.ob(40, 310, 260, 60, "TOK (14 b) = token counter\n(same v on engine and VU)", fill="#ffffff", sans=True, size=12)
d.ob(40, 385, 260, 70, "gumbel_en = w0[30], log2K = 5\n(K = 32 default in Gumbel mode)", fill=P_ORANGE_L, sans=True, size=12)
d.ob(40, 470, 260, 190, "Why segmented (Run 14 finding):\na flat u16 ROM has coarse top\nlevels (g = 11.8, 10.7, 10.2 …);\nwith 151 936 competing rows the\nexact sampler error reaches\n"
     f"TV {T1['u16 T1.0']['tv_max']:.3f} (u16) / {T1['u12 T1.0']['tv_max']:.2f} (u12) at\nhigh-entropy positions [meas]" if "u16 T1.0" in T1 else "Why segmented: see R14.3", fill="#ffffff", sans=True, size=12, align="left", extra="spacingLeft=6;")
# yellow: datapath
d.region(350, 60, 820, 620, P_EXEC); zs(360, 66, "Per row, at the reduce rate (4 rows/cycle → 4 noise units)", 15, w=800, align="left", bold=True)
d.vbox(370, 110, 50, 240, "tile-end reduce\ny_int (36 b)", fill="#ffffff")
d.ob(440, 110, 150, 60, "counter block\n{TOK[13:0], row[17:0]}", fill="#ffffff", sans=True, size=12)
d.stack3d(440, 200, 150, 110, n=4, dx=6, dy=6, fill="#ffffff", back_dashed=True, label="Speck32/64\n22 pipelined ARX\nstages (16-b add,\nrotate, xor)", sans=True)
d.ob(620, 110, 160, 70, "v = {x, y} (32 b)\nleading-one count s\n+ next 6 bits m", fill="#ffffff", sans=True, size=12)
d.ob(620, 200, 160, 110, "segmented\nGumbel ROM\n32 × 2^6 entries\nQ5.11, 17 b\ng ∈ [−1.7, 21.8]", fill=P_ORANGE_L, sans=True, size=12)
d.ob(810, 110, 150, 70, "1 DSP48E2\np = g × GSCALE\nn = (p + rnd) ≫ GSH", fill="#ffffff", sans=True, size=12)
d.ob(810, 200, 150, 70, "sat36 add\nkey = y_int + n", fill="#ffffff", sans=True, size=12)
d.ob(810, 290, 150, 60, "4-wide pre-filter\nkey > heap min", fill="#ffffff", sans=True, size=12)
d.trap(990, 120, 160, 60, "insert FIFO (8)", fill=P_ORANGE, size=13)
d.vbox(1030, 200, 80, 150, "BRAM min-heap\nK = 32 · ≤ 8 cycles", fill="#ffffff")
d.dellipse(370, 380, 780, 70, "one noise unit per reduce lane (× 4), fully pipelined: no stall added to the Run-12 tracker", dashed="4 3", size=13)
d.ob(370, 470, 380, 190, "Golden functions (model/golden/bitsieve_a3.py):\nspeck_round_keys · speck32 · gn_v32 ·\ngn_seg_index · gn_lut_seg · gn_scale_csr ·\ngn_noise · gn_key · gumbel_unit_seg ·\nvu_gumbel_pick\n\nSpeck = the published test vector\n(1918 1110 0908 0100 / 6574 694c → a868 42f2)", fill="#ffffff", sans=True, size=12, align="left", extra="spacingLeft=6;")
d.ob(770, 470, 380, 190, f"Vectors + Icarus (run_sv.sh): {npass} PASS, {nfail} FAIL\n(every FAIL a planted fault)\n• gnu_speck 1 024 · gnu_real {VS['gnu_real']['n']:,} real rows ·\n  gnu_edge {VS['gnu_edge']['n']:,} rows ({VS['gnu_edge']['saturated']} saturated keys)\n"
     f"• topk_gumbel_real: whole real screen,\n  {VS['topk_gumbel_real']['tracker']['inserts']} inserts, stalls hidden [sim]\n• faults: ROR 8, no rounding, no sat,\n  swapped words → all FAIL", fill=P_ORANGE_L, sans=True, size=12, align="left", extra="spacingLeft=6;")
for a, b in (((420, 140), (437, 140)), ((515, 172), (515, 197)), ((593, 250), (617, 145)), ((700, 182), (700, 197)), ((783, 250), (807, 145)),
             ((885, 182), (885, 197)), ((885, 272), (885, 287)), ((963, 320), (990, 150)), ((1070, 182), (1070, 197))):
    d.hollow(a, b, width=12)
# blue: VU
d.region(1200, 60, 380, 620, P_MEM); zs(1210, 66, "VU pass 2 (per token)", 15, w=360, bold=True)
d.ob(1220, 110, 340, 90, "K = 32 rows from the tracker →\nrefined INT8 logits z_i (row copy on\nthe KV260; block refine on the A7-Lite)", fill="#ffffff", sans=True, size=12)
d.ob(1220, 215, 340, 75, "regenerate g_i for the 32 rows\n(same Speck + ROM: 1 unit, 32 cycles)", fill="#ffffff", sans=True, size=12)
d.ob(1220, 305, 340, 90, "score_i = fp32(z_i · 1/T) + g_i·2^−11\ntoken = argmax, ties → lower row\n(fp32, exact order fixed in Run 14)", fill=P_ORANGE_L, sans=True, size=12)
d.ob(1220, 410, 340, 110, f"real check: VU token = full-INT8-head\nGumbel sample with the same g: "
     f"{'yes' if VS['topk_gumbel_real']['equals_full_head_sample'] else 'no'}\n(position 384; Run 13: 4 096 / 4 096 draws)", fill="#ffffff", sans=True, size=12)
d.ob(1220, 535, 340, 125, "Cost [est]: Speck ≈ 1.1 k LUT + 0.7 k FF\nper unit; ROM 2 048 × 17 b = 1 BRAM36\nper 2 units (dual port) → 2 BRAM36,\n4 DSP for 4 units (KV260: 144 BRAM36,\n1 248 DSP; fits the A7-Lite too)", fill="#ffffff", sans=True, size=12, align="left", extra="spacingLeft=6;")
d.hollow((1155, 270), (1215, 160), fill="#bcd6ee", width=14)
d.separator(335, 60, 700); d.separator(1185, 60, 700)
d.itlabel(60, 690, 220, "per token"); d.itlabel(640, 690, 260, "per row (4 / cycle)"); d.itlabel(1290, 690, 220, "per token, K rows")
d.image(20, 730, 980, 330, os.path.join(SIM, "R14_3_tv_designs.png"))
d.legend6(1030, 740, [(P_FRONT, "firmware / CSRs"), (P_EXEC, "engine datapath"), (P_MEM, "VU"), (P_ORANGE, "new in Run 14")], w=250, h=46, gap=10, size=14)
d.ob(1300, 740, 280, 210, "Run 14 decisions:\n• Speck32/64 counter mode\n  (no state, any row order)\n• segmented ROM, b = 6\n  (exact TV ≤ 3·10⁻⁴)\n• 17-b g, 1 DSP per unit\n• VU pick order fixed", fill="#ffffff", sans=True, size=12, align="left", extra="spacingLeft=6;")
d.zt(20, 1068, "Figure R14.1 (format F6, CPU-microarchitecture). The Gumbel noise unit made RTL-ready: a counter-mode Speck32/64 PRNG, a leading-one segmented Gumbel ROM and one DSP per lane "
     "add noise to y_int before the Run-12 tracker; the VU regenerates the same noise for the K rows. Chart: exact full-vocabulary TV of each ROM design on real Qwen3-0.6B logits.", 12, w=1560, align="left", h=46)
d.save(os.path.join(ROOT, "diagrams", "daily", "R14_1_Gumbel_Noise_Unit_F6.drawio")); print("ok")
