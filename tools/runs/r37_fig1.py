"""Figure R37.1 (format F6, CPU-microarchitecture style, pastel regions): the first vector-unit RTL block, bs_vu_norm
(RMSNorm on 16 fp32 lanes, A3 §7.5). Left: job fields, vector memory and the SQ phase (lane sums with 8 issue slots).
Middle: TREE and the scalar rsqrt pipeline with a worked example from the real Qwen3-0.6B layer-13 input norm.
Right: OUT phase and results. Embedded charts R37_2 and R37_3. usage (repo root): python3 tools/runs/r37_fig1.py"""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-24_run37_vu_rmsnorm"); sys.path.insert(0, SIM)
import gen_vectors as gv
vu = gv.vu; F32 = np.float32
A = json.load(open(os.path.join(SIM, "analysis.json"))); S = json.load(open(os.path.join(SIM, "synth_parsed.json")))
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
from PIL import Image
def hgt(png, w=1640):
    a, b = Image.open(os.path.join(SIM, png)).size; return int(w * b / a)
H2, H3 = hgt("R37_2_vu_norm_cycles.png"), hgt("R37_3_vu_norm_verif.png")

# worked example: real layer-13 input norm (Run-15 vectors), every intermediate from the golden VU
D = os.path.join(gv.V15, "token_L13_p299"); h = gv.rd32(f"{D}/h_in.hex"); g = gv.rd32(f"{D}/g_in.hex")
ss = vu.vsum(vu.fmul(h, h)); t = vu.fmul(ss, F32(1 / 1024)); a = vu.fadd(t, vu.EPS)
e, f = vu._ef(a); odd = int(e % 2); idx = odd * 128 + int(f >> 16); r0 = vu.ldexp(vu.ROM_RSQRT[idx], -((int(e) - odd) // 2))
r = vu.rsqrt(a); y = vu.rmsnorm(h, g); j = int(np.argmax(np.abs(h)))
hx = lambda v: f"{int(np.asarray(v, F32).view(np.uint32)):08x}"

d = ZR("R37_1_VU_RMSNorm_Lanes_F6", 1700, 860 + H2 + 60 + H3 + 200)
d.zt(20, 6, "Run 37: first vector-unit RTL block, bs_vu_norm — RMSNorm on 16 fp32 lanes (A3 §7.5), KV260 PL — format F6", 20, w=1660, align="left", bold=True)
X, Y = 20, 60
# ---------------- left: job + SQ
d.region(X, Y, 540, 760, P_FRONT)
d.zt(X + 10, Y + 6, "job, memory, SQ phase", 15, w=520, align="left", bold=True)
d.ob(X + 20, Y + 45, 500, 60, "job: n_vec 1..8 vectors × d = 16·nbeat (≤ 1 024), one gain g,\nh / y base + stride, inv_d, eps (fp32)", fill="#ffffff", sans=True, size=10.5)
d.stack3d(X + 20, Y + 130, 200, 80, n=3, dx=5, dy=5, fill="#ffffff", back_dashed=True, label="vector memory\n512-b beats\n2 read + 1 write", sans=True, size=10.5)
d.stack3d(X + 280, Y + 130, 220, 160, n=4, dx=6, dy=6, fill=P_ORANGE_L, back_dashed=True,
          label="16 lanes, each:\nfmul A (3)\nfmul B (3)\nfadd (7)\nacc RAM 8 × 32 b", sans=True, size=10.5)
d.tl((X + 225, Y + 170), None, (X + 280, Y + 170), None, sw=1.3)
d.ob(X + 20, Y + 320, 500, 120, "SQ: lane l, vector s: acc[s][l] = acc[s][l] + h·h for elements\nl, l+16, l+32, … in order (A3 lane order).\n"
     "read t → fmul t+1 → fadd t+4 → write back t+11; the same vector\nmay issue again at t+8 → 8 issue slots, one per vector.",
     fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(X + 20, Y + 460, 500, 70, "8 vectors (q / k heads): one beat per cycle = bus rate\n1 vector (d = 1 024): one beat per 8 cycles (512 cycles)", fill="#ffffff", sans=True, size=10.5)
d.zt(X + 20, Y + 550, "The A3 sum order is fixed bit for bit (Run 15). A 7-cycle\nfp32 adder cannot add one beat per cycle into the same\nlane sum, so a single long vector is latency-bound.", 11.5, w=500, h=80, align="left")
# ---------------- middle: TREE + scalar
HX = X + 560
d.region(HX, Y, 560, 760, P_EXEC)
d.zt(HX + 10, Y + 6, "TREE and scalar rsqrt", 15, w=540, align="left", bold=True)
d.ob(HX + 20, Y + 45, 520, 50, "TREE: lanes i < h add acc[i] + acc[i+h], h = 8, 4, 2, 1\n(4 levels × (n_vec + 8) cycles)", fill="#ffffff", sans=True, size=10.5)
steps = ["0  t = ss · inv_d            fmul (3)", "1  a = t + eps                 fadd (7)", "2  r0 = ROM[odd·128 + frac[22:16]] · 2^-(e-odd)/2",
         "3  u = r0·r0,  w = a·0.5       2 fmul (3)", "4  v = w·u                     fmul (3)", "5  z = 1.5 − v                fadd (7)", "6  r = r0·z                     fmul (3)"]
for k, s in enumerate(steps):
    d.ob(HX + 20, Y + 110 + k * 40, 330, 34, s, fill=P_ORANGE_L if k in (2, 5, 6) else "#ffffff", stroke=P_ORANGE if k in (2, 5, 6) else None, sans=True, size=10)
d.stack3d(HX + 375, Y + 110, 150, 110, n=3, dx=5, dy=5, fill="#ffffff", back_dashed=True, label="scalar unit\n2 fmul + 1 fadd\nall vectors\nof the job per step", sans=True, size=10)
d.ob(HX + 375, Y + 250, 150, 70, "rsqrt ROM\n256 × 32 b\n(LUT ROM)", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(HX + 20, Y + 400, 520, 180, "worked example, real layer 13 input norm (pos 299) [golden = RTL]:\n"
     f"ss = {float(ss):.6g}  ({hx(ss)})\n"
     f"a = ss/1024 + 1e-6 = {float(a):.6g}\n"
     f"e = {int(e)}, odd = {odd}, ROM index {idx} → r0 = {float(r0):.7g}\n"
     f"r = r0·(1.5 − (0.5a)(r0²)) = {float(r):.7g}  ({hx(r)})\n"
     f"largest |h| at j = {j}: h = {float(h[j]):.5g}, g = {float(g[j]):.4g} → y = {float(y[j]):.6g}",
     fill="#ffffff", sans=True, size=10.5)
d.zt(HX + 20, Y + 600, f"One vector: SQ 525 + TREE 36 + SCAL {A['real_job_cycles']['d1024_one_vector'] - 634} + OUT 73 cycles;\nthe scalar steps are short because each step waits only\nfor its own operator.", 11.5, w=530, h=80, align="left")
# ---------------- right: OUT + results
PX = HX + 580
d.region(PX, Y, 520, 760, P_MEM)
d.zt(PX + 10, Y + 6, "OUT phase and results", 15, w=500, align="left", bold=True)
d.ob(PX + 20, Y + 45, 480, 70, "OUT: y = (h·r_s)·g, one beat per cycle: h read at t, fmul A t+1,\ng read at t+3, fmul B t+4, y written at t+7", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
rj = A["real_job_cycles"]; T = A["token"]
d.ob(PX + 20, Y + 135, 480, 130, "verification [sim]: 65 jobs in 4 cases (edge, 2 random, real),\n"
     f"Icarus and Verilator, every y beat bit-exact, written once;\nplanted faults F1–F5 caught in every case ({S['verdict_ok']} / 24 verdicts as expected).\n"
     "Real: golden = Run-15 x, x2, qn, kn of layers 0 / 13 / 27.", fill="#ffffff", sans=True, size=10.5)
d.ob(PX + 20, Y + 285, 480, 110, f"cycles [sim]: 1 × 1 024 → {rj['d1024_one_vector']}, 8 × 128 → {rj['d128_eight_heads']}\n"
     f"formula 8·nbeat + n_vec·nbeat + 89 + 11·n_vec (all jobs, error {A['formula_err_max']})\n"
     f"per token: {T['rtl_standalone']['per_token']:,} cycles vs Run-11 model {T['model_run11']['per_token']:,}\n"
     f"→ {T['rtl_standalone']['tok_s']:.2f} tok/s instead of 62.2 [est]", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(PX + 20, Y + 415, 480, 70, f"fix without a spec change: add h·h while the residual add\nwrites h (SQ fused) → {T['rtl_fused_sq']['per_token']:,} cycles, {T['rtl_fused_sq']['tok_s']:.2f} tok/s [est]", fill="#ffffff", sans=True, size=10.5)
d.ob(PX + 20, Y + 505, 480, 70, f"Yosys [est]: {S['lut']:,} LUT, {S['ff']:,} FF, {S['dsp']} DSP48E2,\n{S['ram32m16']} RAM32M16, {S['levels']} LUT levels (products as DSP)", fill="#ffffff", sans=True, size=10.5)
d.zt(PX + 20, Y + 600, "The 16 lanes (32 fmul + 16 fadd) are the VU's\nelement datapath: RoPE, SiLU·mul, residual add\nand final scale will reuse them.", 12, w=480, h=70, align="left", color=MAROON, bold=True)
for k, (fc, tx) in enumerate([(P_FRONT, "issue / SQ"), (P_EXEC, "tree / scalar"), (P_MEM, "output / results"), (P_ORANGE_L, "Run 37 RTL")]):
    d.ob(X + 500 + k * 180, Y + 775, 160, 34, tx, fill=fc, stroke="none", size=13, sans=True)
d.separator(HX - 10, Y + 10, Y + 760); d.separator(PX - 10, Y + 10, Y + 760)
d.itlabel(X + 170, Y + 820, 200, "per beat"); d.itlabel(HX + 180, Y + 820, 200, "per vector"); d.itlabel(PX + 160, Y + 820, 200, "per token")
d.image(X, Y + 860, 1640, H2, os.path.join(SIM, "R37_2_vu_norm_cycles.png"))
d.tri((X + 900, Y + 875 + H2), (X + 1300, Y + 875 + H2), label="Measure →", size=13)
d.image(X, Y + 900 + H2, 1640, H3, os.path.join(SIM, "R37_3_vu_norm_verif.png"))
d.zt(X, Y + 920 + H2 + H3, "Figure R37.1 (format F6). bs_vu_norm, the first vector-unit block: 16 fp32 lanes (2 multipliers and 1 adder each) with per-lane "
     "accumulator RAMs, a scalar rsqrt pipeline with a 256-word ROM, and the SQ / TREE / SCAL / OUT phases. Charts: job cycles by phase and RMSNorm "
     "cycles per token [sim, est]; verification matrix, sum-order numerics [meas] and Yosys resources [est].", 12, w=1660, h=80, align="left")
d.save(os.path.join(OUT, "R37_1_VU_RMSNorm_Lanes_F6.drawio")); print("ok")
