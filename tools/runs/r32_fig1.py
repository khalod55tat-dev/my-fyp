"""Figure R32.1 (format F6, CPU-microarchitecture style, pastel regions): the whole two-pass LM head in ONE bs_core
descriptor (Run 32). Pink = descriptor / CSRs / scratchpad port A (x snoop); yellow = bs_core datapath: engine (pass 1)
-> bs_gumbel -> bs_topk -> hand-off -> bs_refine (pass 2), HP-port mux; blue = scratchpad result words (tracker words,
refine words, token words) with the real 'en' position-37 worked example. Embedded charts R32_2 (timeline) and R32_3
(verification) [sim].
usage (repo root): python3 tools/runs/r32_fig1.py -> diagrams/daily/R32_1_TwoPass_Head_One_Descriptor_F6.drawio"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-22_run32_refine_core")
A = json.load(open(os.path.join(SIM, "analysis.json")))
RE = {e["name"]: e for e in A["real"]}; CS = A["cases"]
g = RE.get("real_en_p37_S2_K512", {})
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
d = ZR("R32_1_TwoPass_Head_One_Descriptor_F6", 1700, 2150)
d.zt(20, 6, "Run 32: the two-pass LM head in ONE bs_core descriptor — pass 1 → top-K → pass 2 on the same HP ports → token — format F6", 20, w=1660, align="left", bold=True)
X, Y = 20, 60
# ---------------- control / inputs
d.region(X, Y, 430, 740, P_FRONT)
d.zt(X + 10, Y + 6, "descriptor, CSRs, scratchpad port A", 15, w=410, align="left", bold=True)
d.ob(X + 20, Y + 45, 390, 92, "w0: topk_en[25], log2K[29:26], gumbel_en[30]\nrefine_en[6]  (NEW, Run 32)\nw6[31:16] = n_pad (640 for Qwen3)", fill="#ffffff", sans=True, size=10.5)
d.ob(X + 20, Y + 150, 390, 92, "CSRs 0x1100_0000 (bs_soc):\nGSEED, TOK, GSCALE, GSH (Run 30)\n0x18 RQ_BASE  0x1C RSC_BASE  0x20 RSX  0x24 RINVT (NEW)", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(X + 20, Y + 255, 390, 80, "checks in START (rejected → err + irq, nothing read):\nrefine_en without topk_en, d_in ≠ 1024,\nRQ_BASE not 1 KB / RSC_BASE not 16-B aligned", fill="#ffffff", sans=True, size=10)
d.stack3d(X + 30, Y + 365, 360, 110, n=3, dx=6, dy=6, fill="#ffffff", back_dashed=True,
          label="scratchpad port A: x words (4 INT8 each)\nread by the front-end (pass 1)\n→ SNOOPED: 4 words → one 128-b word\nof the refine x buffer (no extra read)", sans=True, size=10.5)
d.zt(X + 20, Y + 500, "pass 2 multiplies exactly the INT8 x of pass 1\n(same s_x); planted fault 10 (snoop one word off) caught", 11.5, w=400, h=44, align="left")
d.zt(X + 20, Y + 570, f"glue + bs_ctrl (Yosys est.): {A['yosys_glue']['run31'][0]} → {A['yosys_glue']['run32'][0]} LUT,\n"
     f"{A['yosys_glue']['run31'][1]} → {A['yosys_glue']['run32'][1]} FF; bs_refine itself ≈ 7.8 k LUT, 71 DSP (Run 31)", 11.5, w=400, h=44, align="left", color=MAROON, bold=True)
# ---------------- bs_core datapath
HX = X + 450
d.region(HX, Y, 700, 740, P_EXEC)
d.zt(HX + 10, Y + 6, "bs_core: one descriptor, two passes", 15, w=680, align="left", bold=True)
d.stack3d(HX + 20, Y + 45, 300, 90, n=4, dx=6, dy=6, fill="#ffffff", back_dashed=True,
          label="pass 1: front-end + planner + 4 replay\nslices (S2.0 screen, 149 tiles)", sans=True, size=10.5)
d.ob(HX + 360, Y + 45, 150, 90, "bs_gumbel\n(+ noise if\ngumbel_en)", fill="#ffffff", sans=True, size=10.5)
d.ob(HX + 530, Y + 45, 150, 90, "bs_topk\nK = 2^log2K\nextract-min", fill="#ffffff", sans=True, size=10.5)
d.tl((HX + 326, Y + 90), None, (HX + 360, Y + 90), None, sw=1.5); d.tl((HX + 510, Y + 90), None, (HX + 530, Y + 90), None, sw=1.5)
d.ob(HX + 360, Y + 170, 320, 100, "hand-off (NEW): each tracker word goes to the\nscratchpad AND to the refine row list in the same\ncycle; the tracker waits while the list is full;\nrows accepted only after the engine is done", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10)
d.tl((HX + 605, Y + 135), None, (HX + 605, Y + 170), None, sw=1.5)
d.ob(HX + 360, Y + 300, 320, 120, "bs_refine (block 11, Run 31): 4 slices × 16 INT8\nMACs, stage A integer combine, stage B fp32\nfinal scale + Gumbel score (same TOK + round\nkeys as pass 1) + pick", fill="#ffffff", sans=True, size=10.5)
d.tl((HX + 520, Y + 270), None, (HX + 520, Y + 300), None, sw=1.5)
d.ob(HX + 20, Y + 300, 300, 120, "HP-port mux (NEW): HP0–HP3 belong to\nthe engine until it is done, then to\nbs_refine (no engine read can be\noutstanding: the tracker emits only\nafter the last tile)", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10)
d.tl((HX + 320, Y + 360), None, (HX + 360, Y + 360), None, both=True, sw=1.5, color=ORANGE)
d.tl((HX + 170, Y + 140), None, (HX + 170, Y + 300), None, both=True, sw=1.5)
for c in range(4):
    d.ob(HX + 30 + c * 72, Y + 450, 62, 36, f"HP{c}", fill="#ffffff", sans=True, size=10.5)
    d.tl((HX + 61 + c * 72, Y + 420), None, (HX + 61 + c * 72, Y + 450), None, both=True, sw=1)
d.zt(HX + 20, Y + 495, "DDR4: S2.0 planes (79 MB) + split row copy (Q 1 024 B + scale 16 B per row)", 10.5, w=330, h=44, align="left")
d.ob(HX + 360, Y + 450, 320, 70, "sk port arbitration (NEW): tracker word >\nrefine word > token words; one 64-b word per cycle", fill="#ffffff", sans=True, size=10.5)
d.tl((HX + 520, Y + 420), None, (HX + 520, Y + 450), None, sw=1.5)
d.zt(HX + 20, Y + 560, f"RUN ends when the tracker, bs_refine and both token words are done.\n"
     f"Real head, greedy K 512 [sim]: {g.get('done', 0):,} cycles = {g.get('ms_per_token', 0)} ms per token; pass 2 adds\n"
     f"{g.get('overhead_vs_pass1', 0):,} cycles over pass 1 alone (Run 29), {g.get('saved_vs_serial', 0):,} fewer than pass 1 + pass 2 in series", 11.5, w=680, h=70, align="left", color=MAROON, bold=True)
d.zt(HX + 20, Y + 650, f"{A['n_pos_pass']} / {A['n_pos']} positive runs bit-exact, {A['bad_rejected']} / {A['n_bad']} bad descriptors rejected,\n"
     f"{A['p2err_pass']} / {A['n_p2err']} pass-2 SLVERR runs clean, {A['faults_caught']} / {A['n_fault']} planted faults caught [sim]", 11.5, w=680, h=50, align="left")
d.tl((X + 395, Y + 440), None, (HX + 360, Y + 400), None, pts=[(HX + 340, Y + 440), (HX + 340, Y + 400)], color=ORANGE, sw=2, label="x words", sans=True, size=10)
# ---------------- results
PX = HX + 720
d.region(PX, Y, 470, 740, P_MEM)
d.zt(PX + 10, Y + 6, "scratchpad result words (y_dst = base)", 15, w=450, align="left", bold=True)
d.hollow((HX + 680, Y + 485), (PX + 20, Y + 485))
d.ob(PX + 20, Y + 45, 430, 50, "y_dst + i: tracker word i {row, key + 2^35}\n(descending key, as Run 29)", fill="#ffffff", sans=True, size=10.5)
d.ob(PX + 20, Y + 105, 430, 50, "y_dst + K + i: refine word of the SAME row\n{[49:32] row, [31:0] z fp32}", fill=P_ORANGE_L, stroke=P_ORANGE, sans=True, size=10.5)
d.ob(PX + 20, Y + 165, 430, 50, "y_dst + 2K: token {row, score};  y_dst + 2K + 1:\n{pass-2 cycles, z of the token}", fill=P_ORANGE_L, stroke=P_ORANGE, sans=True, size=10.5)
d.zt(PX + 20, Y + 235, "worked example, real Qwen3-0.6B head:", 12, w=430, align="left", bold=True)
yy = Y + 265
for nm in ["real_en_p37_S2_K512", "real_en_p37_S2G_K128_T1.0", "real_en_p37_S2G_K128_T0.7", "real_code_p35_S2_K512"]:
    if nm not in CS: continue
    c = CS[nm]; e = RE.get(nm)
    st = (e["verdict"] if e else "pending")
    lab = nm.replace("real_", "").replace("_S2G_", " Gumbel ").replace("_S2_", " greedy ")
    d.ob(PX + 20, yy, 430, 46, f"{lab}: row {c['pick_row']} {c.get('token', '')!r}\n= full INT8 head: {c.get('two_pass_eq_full')}   RTL: {st}",
         fill="#ffffff", sans=True, size=10)
    yy += 54
d.zt(PX + 20, yy + 60, "every refine word and the token words bit-exact with\nthe golden pass 2 (refine_ref, A3 §7.5)", 11, w=430, h=44, align="left")
for k, (f, t) in enumerate([(P_FRONT, "control / x"), (P_EXEC, "bs_core"), (P_MEM, "results"), (P_ORANGE_L, "Run 32")]):
    d.ob(X + 500 + k * 180, Y + 755, 160, 34, t, fill=f, stroke="none", size=13, sans=True)
d.separator(HX - 10, Y + 10, Y + 740); d.separator(PX - 10, Y + 10, Y + 740)
d.itlabel(X + 120, Y + 800, 200, "per descriptor"); d.itlabel(HX + 250, Y + 800, 200, "per token"); d.itlabel(PX + 140, Y + 800, 200, "per token")
d.image(X, Y + 840, 1640, int(1640 * 4.6 / 13), os.path.join(SIM, "R32_2_head_timeline.png"))
d.tri((X + 900, Y + 1425), (X + 1300, Y + 1425), label="Measure →", size=13)
d.image(X + 270, Y + 1440, 1100, int(1100 * 3.6 / 9), os.path.join(SIM, "R32_3_verif.png"))
d.zt(X, Y + 1900, "Figure R32.1 (format F6). The LM head runs as one descriptor: the tracker's extract-min words feed the pass-2 refine unit "
     "directly, the refine unit takes the HP ports once the engine is done and re-reads the K rows from the split row copy, and the token "
     "is written to the scratchpad. Charts: end-of-token timeline vs the serial Run 29 + Run 31 sum, cycles per row, verification [sim].",
     12, w=1660, h=80, align="left")
d.save(os.path.join(OUT, "R32_1_TwoPass_Head_One_Descriptor_F6.drawio")); print("ok")
