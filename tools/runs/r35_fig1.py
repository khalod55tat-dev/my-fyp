"""Figure R35.1 (format F6, CPU-microarchitecture style, pastel regions): the LM-head pass-1 stream of bs_core
(bs_reduce -> bs_gumbel -> bs_topk) before (Run 28-34) and after (Run 35) the review left-overs (a) + (b).
Pink = before: 4-way 36-b sum straight after the partial-y read; global stall adv = !vld[29] || k_ready that enables every
lane flip-flop and is the reduce's y_ready (combinational ready chain tracker -> noise unit -> reduce, orange dashed).
Yellow = after: R2 pair-sum register + R3 add (queue reservation used + a1 + a2 < 4); free-running 30-stage pipeline +
32-entry output FIFO + credit counter, y_ready = !cnt[5] (a register bit). Blue = numbers (lifetime, fanout, cycles).
Embedded charts R35_2 and R35_3. usage (repo root): python3 tools/runs/r35_fig1.py"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-23_run35_ready_chain")
A = json.load(open(os.path.join(SIM, "analysis.json"))); S = A["synth"]
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
from PIL import Image
def hgt(png, w=1640):
    a, b = Image.open(os.path.join(SIM, png)).size; return int(w * b / a)
H2, H3 = hgt("R35_2_ready_chain_results.png"), hgt("R35_3_ready_chain_synth.png")
d = ZR("R35_1_LMHead_Ready_Chain_F6", 1700, 860 + H2 + 60 + H3 + 200)
d.zt(20, 6, "Run 35: the LM-head pass-1 stream without a combinational ready chain (bs_reduce → bs_gumbel → bs_topk), KV260 PL — format F6", 20, w=1660, align="left", bold=True)
X, Y = 20, 60
f34 = S["run34"]["fanout"] or {}; f35 = S["run35"]["fanout"] or {}
# ---------------- before
d.region(X, Y, 540, 760, P_FRONT)
d.zt(X + 10, Y + 6, "before (Runs 21–34)", 15, w=520, align="left", bold=True)
d.stack3d(X + 20, Y + 50, 150, 60, n=4, dx=5, dy=5, fill="#ffffff", back_dashed=True, label="partial y\n4 slices (BRAM)", sans=True, size=10.5)
d.ob(X + 200, Y + 50, 140, 60, "4-way 36-b sum\n(2 adder levels)\nsame cycle as read", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10)
d.ob(X + 370, Y + 50, 150, 60, "4-entry queue\nused + a1 < 4", fill="#ffffff", sans=True, size=10.5)
d.tl((X + 175, Y + 80), None, (X + 200, Y + 80), None, sw=1.3); d.tl((X + 340, Y + 80), None, (X + 370, Y + 80), None, sw=1.3)
d.zt(X + 20, Y + 132, "bs_reduce (block 6)", 12, w=200, align="left", bold=True)
d.stack3d(X + 20, Y + 175, 400, 110, n=4, dx=6, dy=6, fill="#ffffff", back_dashed=True,
          label="bs_gumbel: 4 lanes × 30 stages\n(Speck rounds, lead-1, ROM, DSP, round, sat36)\nevery stage has clock enable = adv", sans=True, size=11)
d.ob(X + 20, Y + 310, 500, 50, "adv = !vld[29] || k_ready   →   y_ready of the reduce\n" + f"enable net load: {f34.get('max_enable_fanout', 0):,} FF bits [est, Yosys generic]",
     fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.ob(X + 20, Y + 390, 500, 60, "bs_topk (block 9): y_ready = f(heap phase, beat register, FIFO 8 count)", fill="#ffffff", sans=True, size=11)
d.tl((X + 270, Y + 110), None, (X + 270, Y + 175), None, sw=1.3); d.tl((X + 270, Y + 360), None, (X + 270, Y + 390), None, sw=1.3)
d.tl((X + 500, Y + 420), None, (X + 500, Y + 80), None, pts=[(X + 530, Y + 420), (X + 530, Y + 95)], color=ORANGE, dashed=True, sw=2)
d.zt(X + 452, Y + 245, "ready\nchain\n(1 cycle)", 11, w=80, h=56, color=ORANGE, bold=True)
d.zt(X + 20, Y + 470, "One clock cycle: tracker FSM → k_ready → adv (fan-out to every lane\nflip-flop and shift register) → reduce pop. The review (22 Dec) flagged\nthis path and the sum after the BRAM read as 250 MHz risks.", 11.5, w=500, h=80, align="left")
# ---------------- after
HX = X + 560
d.region(HX, Y, 560, 760, P_EXEC)
d.zt(HX + 10, Y + 6, "after (Run 35)", 15, w=540, align="left", bold=True)
d.stack3d(HX + 20, Y + 50, 120, 60, n=4, dx=5, dy=5, fill="#ffffff", back_dashed=True, label="partial y\n(R1)", sans=True, size=10.5)
d.ob(HX + 160, Y + 50, 120, 60, "R2: v0+v1, v2+v3\nregistered", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10)
d.ob(HX + 300, Y + 50, 90, 60, "R3: add", fill="#ffffff", sans=True, size=10.5)
d.ob(HX + 410, Y + 50, 130, 60, "queue (4)\nused+a1+a2 < 4", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10)
for a, b in ((140, 160), (280, 300), (390, 410)): d.tl((HX + a, Y + 80), None, (HX + b, Y + 80), None, sw=1.3)
d.zt(HX + 20, Y + 560, "bs_reduce: +1 cycle per tile; a queue slot lives 3 cycles → 1 beat / cycle", 11.5, w=520, align="left", bold=True)
d.stack3d(HX + 20, Y + 175, 330, 110, n=4, dx=6, dy=6, fill="#ffffff", back_dashed=True,
          label="4 lanes × 30 stages, free-running\n(en = 1: no enable net,\nplain shift-register LUTs)", sans=True, size=11)
d.ob(HX + 375, Y + 175, 165, 110, "output FIFO\n32 × 170 b\n(13 RAM32M16 [est])", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.tl((HX + 355, Y + 230), None, (HX + 375, Y + 230), None, sw=1.3)
d.ob(HX + 20, Y + 310, 480, 50, "credit counter cnt = admitted − popped (0 … 32);  y_ready = !cnt[5]\n" +
     f"largest enable net: {f35.get('max_enable_fanout', 0)} FF bits (key schedule, static) [est]", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(HX + 20, Y + 390, 520, 60, "bs_topk (block 9) unchanged: its y_ready only pops the FIFO", fill="#ffffff", sans=True, size=11)
d.tl((HX + 475, Y + 110), None, (HX + 300, Y + 175), None, sw=1.3); d.tl((HX + 522, Y + 285), None, (HX + 522, Y + 390), None, sw=1.3)
d.zt(HX + 20, Y + 470, "Worked example: a row admitted in cycle t leaves stage 29 at t + 30, is\nwritten to the FIFO, popped at t + 31 → counted for 31 cycles ≤ 32 credits,\nso an always-ready tracker sees one beat per cycle (latency +1).", 11.5, w=530, h=80, align="left")
# ---------------- results
PX = HX + 580
d.region(PX, Y, 520, 760, P_MEM)
d.zt(PX + 10, Y + 6, "results", 15, w=500, align="left", bold=True)
bt = A["by_tb"]
L = [f"{k}: {v['pass_new']} / {v['n']} PASS (Run 34 RTL {v['pass_old']} / {v['n']}),\n   Δ cycles {v['min']} … {v['max']} (mean {v['mean']})" for k, v in bt.items() if v["mean"] is not None]
L.append("chain tb (reduce stream → gumbel → topk): 12 / 12 PASS,\n   Δ −144 … +1 (FIFO absorbs bursty input)")
d.ob(PX + 20, Y + 45, 480, 210, "same runs, Run-35 vs Run-34 RTL [sim]:\n" + "\n".join(L), fill="#ffffff", sans=True, size=10)
RR = [f"{'greedy K 512' if 'K512' in r['case'] else 'Gumbel K 128 T 0.7'}: {r['verdict']}, row {r['pick']},\n   {r['cycles']:,} cycles (Run 32: {r.get('run32_cycles', 0):,}, Δ {r.get('delta_vs_run32', 0):+d})" for r in A["real"] if r.get("cycles")]
d.ob(PX + 20, Y + 275, 480, 110, "real Qwen3-0.6B head, 'en' p37 [sim, real]:\n" + ("\n".join(RR) if RR else "(running)"), fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
nf = sum(f["verdict"] == "FAIL" for f in A["faults"] if "YBP 0" not in f["case"])
d.ob(PX + 20, Y + 405, 480, 80, f"planted faults [sim]: reduce F15 (R2 read not reserved) and\ngumbel F7 (credit check off): {nf} / {sum('YBP 0' not in f['case'] for f in A['faults'])} runs with back-pressure FAIL;\nF15 without back-pressure passes (needs a stalled consumer)", fill="#ffffff", sans=True, size=10.5)
d.ob(PX + 20, Y + 505, 480, 90, f"Yosys [est]: bs_reduce {S['run34']['bs_reduce']['LUT']} → {S['run35']['bs_reduce']['LUT']} LUT, {S['run34']['bs_reduce']['FF']} → {S['run35']['bs_reduce']['FF']} FF;\n"
     f"bs_gumbel {S['run34']['bs_gumbel']['LUT']:,} → {S['run35']['bs_gumbel']['LUT']:,} LUT, +{S['run35']['bs_gumbel']['RAM32M16']} RAM32M16;\nLUT levels unchanged (16): fanout is a routing effect Yosys does not see",
     fill="#ffffff", sans=True, size=10.5)
d.zt(PX + 20, Y + 615, "Vivado must confirm the timing gain;\nthe same fix gave 1.5–2× Fmax in HLS\npipelines (Guo et al., DAC 2020).", 12, w=480, h=70, align="left", color=MAROON, bold=True)
for k, (f, t) in enumerate([(P_FRONT, "before"), (P_EXEC, "after"), (P_MEM, "results"), (P_ORANGE_L, "Run 35 change")]):
    d.ob(X + 500 + k * 180, Y + 775, 160, 34, t, fill=f, stroke="none", size=13, sans=True)
d.separator(HX - 10, Y + 10, Y + 760); d.separator(PX - 10, Y + 10, Y + 760)
d.itlabel(X + 170, Y + 820, 200, "per beat"); d.itlabel(HX + 180, Y + 820, 200, "per row"); d.itlabel(PX + 160, Y + 820, 200, "per token")
d.image(X, Y + 860, 1640, H2, os.path.join(SIM, "R35_2_ready_chain_results.png"))
d.tri((X + 900, Y + 875 + H2), (X + 1300, Y + 875 + H2), label="Measure →", size=13)
d.image(X, Y + 900 + H2, 1640, H3, os.path.join(SIM, "R35_3_ready_chain_synth.png"))
d.zt(X, Y + 920 + H2 + H3, "Figure R35.1 (format F6). The LM-head stream before and after Run 35: the reduce's 4-way sum gets its own pipeline stage, "
     "and the Gumbel noise unit runs free with a 32-entry output FIFO and a credit counter, so the tracker's ready no longer reaches the reduce "
     "or enables thousands of flip-flops in one cycle. Outputs bit-exact; charts: cycle change, chain stalls, real heads [sim], Yosys [est].",
     12, w=1660, h=80, align="left")
d.save(os.path.join(OUT, "R35_1_LMHead_Ready_Chain_F6.drawio")); print("ok")
