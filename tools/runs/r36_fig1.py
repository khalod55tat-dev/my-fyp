"""Figure R36.1 (format F6, CPU-microarchitecture style, pastel regions): bs_refine (block 11, LM-head pass 2) stage B
before (Runs 31-35: FSM with single-cycle behavioural fp32 functions, 41 LUT levels [est]) and after (Run 36: free-running
18-cycle pipeline of registered fp32 operators + 8-entry result FIFO with credits). Pink = before, yellow = after,
blue = results. Embedded charts R36_2 and R36_3. usage (repo root): python3 tools/runs/r36_fig1.py"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-24_run36_refine_pipe")
A = json.load(open(os.path.join(SIM, "analysis.json"))); S = A["synth"]
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
from PIL import Image
def hgt(png, w=1640):
    a, b = Image.open(os.path.join(SIM, png)).size; return int(w * b / a)
H2, H3 = hgt("R36_2_refine_pipe_results.png"), hgt("R36_3_refine_pipe_synth.png")
d = ZR("R36_1_Refine_StageB_Pipeline_F6", 1700, 860 + H2 + 60 + H3 + 200)
d.zt(20, 6, "Run 36: bs_refine stage B (fp32 final scale, Gumbel score, pick) as a free-running pipeline, KV260 PL — format F6", 20, w=1660, align="left", bold=True)
X, Y = 20, 60
o = S.get("run35", {}).get("bs_refine", {}); n = S.get("run36", {}).get("bs_refine", {})
# ---------------- before
d.region(X, Y, 540, 760, P_FRONT)
d.zt(X + 10, Y + 6, "before (Runs 31–35)", 15, w=520, align="left", bold=True)
d.stack3d(X + 20, Y + 50, 230, 70, n=4, dx=5, dy=5, fill="#ffffff", back_dashed=True, label="4 port slices\n16 INT8 MACs / beat", sans=True, size=10.5)
d.ob(X + 290, Y + 50, 230, 70, "stage A (row order)\ny2 = Σg s8_g · P_g\n9 cycles per row", fill="#ffffff", sans=True, size=10.5)
d.tl((X + 255, Y + 85), None, (X + 290, Y + 85), None, sw=1.3)
d.ob(X + 20, Y + 160, 500, 200, "stage B = FSM, one fp32 operation per state (1 cycle each):\n"
     "0: fa = i2f(y2), fc = fmul(sxq, h2f(S_i)), fg = i2f(g)·2⁻¹¹\n1: fz = fmul(fa, fc)\n2: ft = fmul(fz, 1/T)\n3: fs = fadd(ft, fg)   (Gumbel only)\n4: compare / pick\n5: wait z_ready",
     fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.ob(X + 20, Y + 380, 500, 60, f"each operation = behavioural function (24×24 multiply, align, LZC,\nnormalise, round) in one cycle: {o.get('levels', 41)} LUT levels [est]",
     fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.ob(X + 20, Y + 460, 500, 50, "sxq = fmul(s_x, 2⁻⁴) combinational from the CSR at start", fill="#ffffff", sans=True, size=11)
d.tl((X + 405, Y + 120), None, (X + 405, Y + 160), None, sw=1.3)
d.zt(X + 20, Y + 530, "The Run-31 RTL note: 'Vivado: replace by pipelined Floating-\nPoint operators in the same mode'. The review (22 Dec) listed\nthe 41-level stage B as the worst 250 MHz risk of the LM head.", 11.5, w=500, h=80, align="left")
# ---------------- after
HX = X + 560
d.region(HX, Y, 560, 760, P_EXEC)
d.zt(HX + 10, Y + 6, "after (Run 36)", 15, w=540, align="left", bold=True)
d.ob(HX + 20, Y + 45, 520, 40, "row enters at t0 only with a credit (rows in B + FIFO < 8); no stall enable", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
cols = [(HX + 20, "t0+1  hS = h2f(S_i)"), (HX + 20, "t0+4  fa = i2f(y2)  [4 stages]"), (HX + 20, "t0+4  fg = i2f(g)·2⁻¹¹  [4]"),
        (HX + 20, "t0+4  fc = fmul(sxq, hS)  [3]"), (HX + 20, "t0+7  fz = fmul(fa, fc)  [3]"), (HX + 20, "t0+10 ft = fmul(fz, 1/T)  [3]"),
        (HX + 20, "t0+17 fs = fadd(ft, fg)  [7]  or fz (greedy)"), (HX + 20, "t0+18 key, compare / pick, word → FIFO")]
for k, (x0, t) in enumerate(cols):
    d.ob(x0 + (k % 2) * 0, Y + 100 + k * 44, 330, 36, t, fill="#ffffff" if k not in (4, 5, 6) else P_ORANGE_L,
         stroke=None if k not in (4, 5, 6) else P_ORANGE, sans=True, size=10.5)
d.stack3d(HX + 375, Y + 100, 150, 120, n=3, dx=5, dy=5, fill="#ffffff", back_dashed=True, label="delay lines\nfg 6, fz 10,\nrow 17 cycles\n(SRL16E)", sans=True, size=10)
d.ob(HX + 375, Y + 290, 160, 110, "result FIFO\n8 × 50 b {row, z}\n+ credit counter", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.tl((HX + 350, Y + 425), None, (HX + 455, Y + 400), None, sw=1.3)
lev = [S["run36"][k]["levels"] for k in ("bs_fp_mul(no-product)", "bs_fp_i2f", "bs_fp_add") if k in S.get("run36", {})]
d.ob(HX + 20, Y + 470, 520, 70, "operators bs_fp_mul / bs_fp_i2f / bs_fp_add (end of bs_refine.sv):\n" +
     (f"{lev[0]} / {lev[1]} / {lev[2]} LUT levels [est] (fmul without its 24×24 DSP product)" if len(lev) == 3 else ""),
     fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.zt(HX + 20, Y + 560, "Worked example: a row taken at t0 = 100 has fa, fc, fg at 104,\nfz at 107, ft at 110, fs at 117, updates the pick at 118 and is in the\nFIFO at 119. The next row cannot arrive before 109 (stage A).", 11.5, w=530, h=80, align="left")
# ---------------- results
PX = HX + 580
d.region(PX, Y, 520, 760, P_MEM)
d.zt(PX + 10, Y + 6, "results", 15, w=500, align="left", bold=True)
bg = A["by_group"]
L = [f"{k}: {v['pass_new']} / {v['n']} PASS (Run 35 RTL {v['pass_old']} / {v['n']})" + (f", Δ {v['min']} … {v['max']}" if v["min"] is not None else "")
     for k, v in bg.items() if k != "refine_faults"]
fb = bg.get("refine_faults", {})
L.append(f"faults F1–F9: {fb.get('fail_new', 0)} / {fb.get('n', 0)} runs FAIL (Run 35 {fb.get('fail_old', 0)})")
d.ob(PX + 20, Y + 45, 480, 200, "same runs, Run-36 vs Run-35 RTL [sim]:\n" + "\n".join(L), fill="#ffffff", sans=True, size=10)
RR = [f"{'greedy K 512' if 'K512' in r['case'] else 'Gumbel K 128 T 0.7'}: {r['verdict']}, row {r['pick']},\n   {r['cycles']:,} cycles (Run 35 {r.get('run35_cycles', 0):,}, Δ {r.get('delta_vs_run35', 0):+d})" for r in A["real"] if r.get("cycles")]
d.ob(PX + 20, Y + 265, 480, 110, "real Qwen3-0.6B head, 'en' p37 [sim, real]:\n" + ("\n".join(RR) if RR else "(running)"), fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(PX + 20, Y + 395, 480, 70, f"fp32 operators vs the Run-31 functions [sim]:\n{A['equiv_vectors']:,} random operand sets, 0 mismatches" if A["equiv_vectors"] else "equivalence: (running)",
     fill="#ffffff", sans=True, size=10.5)
if o and n:
    d.ob(PX + 20, Y + 485, 480, 90, f"Yosys [est]: LUT levels {o['levels']} → {n['levels']};\nLUT {o['LUT']:,} → {n['LUT']:,}, FF {o['FF']:,} → {n['FF']:,}, DSP {o['DSP48E2']} → {n['DSP48E2']}",
         fill="#ffffff", sans=True, size=10.5)
d.zt(PX + 20, Y + 600, "Vivado must confirm 250 MHz; FloPoCo-style\nfrequency-directed pipelining (de Dinechin)\nis the method used here by hand.", 12, w=480, h=70, align="left", color=MAROON, bold=True)
for k, (f, t) in enumerate([(P_FRONT, "before"), (P_EXEC, "after"), (P_MEM, "results"), (P_ORANGE_L, "Run 36 change")]):
    d.ob(X + 500 + k * 180, Y + 775, 160, 34, t, fill=f, stroke="none", size=13, sans=True)
d.separator(HX - 10, Y + 10, Y + 760); d.separator(PX - 10, Y + 10, Y + 760)
d.itlabel(X + 170, Y + 820, 200, "per row"); d.itlabel(HX + 180, Y + 820, 200, "per cycle"); d.itlabel(PX + 160, Y + 820, 200, "per token")
d.image(X, Y + 860, 1640, H2, os.path.join(SIM, "R36_2_refine_pipe_results.png"))
d.tri((X + 900, Y + 875 + H2), (X + 1300, Y + 875 + H2), label="Measure →", size=13)
d.image(X, Y + 900 + H2, 1640, H3, os.path.join(SIM, "R36_3_refine_pipe_synth.png"))
d.zt(X, Y + 920 + H2 + H3, "Figure R36.1 (format F6). LM-head pass 2, stage B before and after Run 36: the single-cycle fp32 functions are replaced by "
     "registered operators (multiply 3, int→fp32 4, add 7 stages) in a free-running pipeline with a credit-checked result FIFO. Results bit-exact; "
     "charts: cycle change, real heads, planted faults [sim]; stage-B schedule, LUT levels and resources [est].", 12, w=1660, h=80, align="left")
d.save(os.path.join(OUT, "R36_1_Refine_StageB_Pipeline_F6.drawio")); print("ok")
