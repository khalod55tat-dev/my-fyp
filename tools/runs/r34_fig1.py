"""Figure R34.1 (format F6, CPU-microarchitecture style, pastel regions): the one-descriptor LM head (pass 1 + pass 2,
w0.refine_en) driven by C firmware on the KV260 PL control subsystem rtl/bs_soc.sv (Run 34).
Pink = firmware record steps (x + descriptor, Gumbel CSRs, the four pass-2 CSRs (orange, new in the firmware flow), bs.cfg /
run / wait, read 2K + 2 result words -> mailbox); yellow = bs_soc decode, bs_pcpi, CSR block, bs_core (engine -> bs_gumbel
-> bs_topk -> bs_refine on the same 4 HP ports); blue = scratchpad result layout (y_dst + i / + K + i / + 2K / + 2K + 1)
with the synthetic bounds worked example and the real tokens. Embedded charts R34_2 and R34_3 [sim].
usage (repo root): python3 tools/runs/r34_fig1.py -> diagrams/daily/R34_1_Firmware_OneDescriptor_Head_F6.drawio"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-23_run34_soc_refine")
A = json.load(open(os.path.join(SIM, "analysis.json"))); S = A["runs"]["syn_s1"]["records"]; C = A["control"]
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
from PIL import Image
def hgt(png, w=1640):
    a, b = Image.open(os.path.join(SIM, png)).size; return int(w * b / a)
H2, H3 = hgt("R34_2_soc_refine_timeline.png"), hgt("R34_3_soc_refine_verif.png")
d = ZR("R34_1_Firmware_OneDescriptor_Head_F6", 1700, 860 + H2 + 60 + H3 + 220)
d.zt(20, 6, "Run 34: firmware runs the whole two-pass LM head as ONE descriptor on bs_soc (PicoRV32 → CSRs → bs_core pass 1 + pass 2), KV260 PL — format F6", 20, w=1660, align="left", bold=True)
X, Y = 20, 60
# ---------------- firmware
d.region(X, Y, 500, 760, P_FRONT)
d.zt(X + 10, Y + 6, "firmware: PicoRV32 (RV32I, fw/main_refine.c)", 15, w=480, align="left", bold=True)
steps = [("1 x + descriptor", "copy x (stands in for the VU); 8 words:\ntopk_en, log2K, gumbel_en, refine_en[6],\nn_pad; y_dst from the record", False),
         ("2 Gumbel CSRs", "new seed: GSEED_LO / HI + rk_ok poll;\nper token: TOK, GSCALE, GSH", False),
         ("3 pass-2 CSRs", "RQ_BASE (1 KB aligned), RSC_BASE (16 B),\nRSX = s_x (fp32), RINVT = 1/T (fp32)", True),
         ("4 run", "bs.cfg · bs.run → job id\nbs.wait → {JOBS, irq, err, done}", False),
         ("5 read results", "2K + 2 words at y_dst: check word over\ntracker + refine + token word; row, score, z", True),
         ("6 report", "16-word mailbox record → PS\n(pass-2 cycles, TOPK_INS, CPU timing)", False)]
for k, (a, b, new) in enumerate(steps):
    yy = Y + 45 + k * 95
    d.ob(X + 20, yy, 140, 74, a, fill=(P_ORANGE_L if new else "#ffffff"), stroke=(P_ORANGE if new else "#000000"), sw=(2 if new else 1), sans=True, size=11.5)
    d.ob(X + 170, yy, 310, 74, b, fill="#ffffff", sans=True, size=10)
    if k < 5: d.tl((X + 90, yy + 74), None, (X + 90, yy + 95), None, sw=1.3)
d.zt(X + 20, Y + 625, f"control per head record [sim]: {C['loop_base']} CPU cycles with the four\npass-2 CSRs, {C['seed_and_gcsr']} with a new seed + TOK / GSCALE / GSH\n"
     f"(rk_ok after {C['polls']} poll); bs.cfg + bs.run {C['cfg_run']} cycles", 12, w=470, h=90, align="left", color=MAROON, bold=True)
# ---------------- bs_soc
HX = X + 520
d.region(HX, Y, 600, 760, P_EXEC)
d.zt(HX + 10, Y + 6, "bs_soc → bs_core (REFINE = 1)", 15, w=580, align="left", bold=True)
regs = "0x1100_0000 CSR window (writes wait while busy)\n0x00–0x14 GSEED_LO / HI, TOK, GSCALE, GSH, GSTAT\n0x18 RQ_BASE · 0x1C RSC_BASE · 0x20 RSX · 0x24 RINVT"
d.ob(HX + 20, Y + 45, 380, 84, regs, fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(HX + 420, Y + 45, 160, 84, "bs_pcpi (block 8)\nbs.cfg / run\nwait / stat", fill="#ffffff", sans=True, size=11)
d.ob(HX + 20, Y + 150, 560, 60, "bs_ctrl: checks refine_en ⇒ topk_en, d_in = 1 024, RQ_BASE / RSC_BASE aligned,\ny_dst + 2K + 2 ≤ 8 192 (Run 33 bounds); else err + irq, nothing read or written", fill="#ffffff", sans=True, size=10)
d.stack3d(HX + 20, Y + 235, 360, 66, n=4, dx=5, dy=5, fill="#ffffff", back_dashed=True,
          label="pass 1: front-end + planner → 4 replay slices\n(HP0–HP3) → lanes → reduce", sans=True, size=10.5)
d.ob(HX + 400, Y + 235, 180, 66, "bs_gumbel (10)\nnoise if gumbel_en", fill="#ffffff", sans=True, size=10)
d.ob(HX + 400, Y + 325, 180, 66, "bs_topk (9)\nextract-min words", fill="#ffffff", sans=True, size=10)
d.ob(HX + 20, Y + 325, 360, 66, "bs_refine (11): K rows re-read on the same 4 HP ports\nafter the engine is done; 64 INT8 MACs, fp32 scale, pick", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10)
d.tl((HX + 490, Y + 301), None, (HX + 490, Y + 325), None, sw=1.3)
d.tl((HX + 380, Y + 268), None, (HX + 400, Y + 268), None, sw=1.3)
d.tl((HX + 400, Y + 358), None, (HX + 380, Y + 358), None, sw=1.3)
d.tl((HX + 210, Y + 129), None, (HX + 210, Y + 150), None, color=ORANGE, sw=2)
d.zt(HX + 20, Y + 410, "result words (one sk port, tracker > refine > token):\ny_dst + i tracker word · y_dst + K + i refine {row, z}\ny_dst + 2K {row, score} · y_dst + 2K + 1 {pass-2 cycles, z}", 11, w=560, h=64, align="left")
rp = [x for x in ("real_a", "real_b") if A["runs"].get(x, {}).get("verdict") == "PASS"]
d.zt(HX + 20, Y + 600, f"{A['n_pos_pass']} / {A['n_pos']} positive runs PASS (synthetic program + real heads), "
     f"{A['n_neg_fail']} / {A['n_neg']} planted pass-2 CSR faults caught [sim]; RTL change: FAULT_CSR 5–8 only", 12, w=570, h=80, align="left", color=MAROON, bold=True)
# ---------------- scratchpad
PX = HX + 620
d.region(PX, Y, 520, 760, P_MEM)
d.zt(PX + 10, Y + 6, "scratchpad (8 192 × 64 b) + mailbox", 15, w=500, align="left", bold=True)
d.hollow((HX + 580, Y + 440), (PX + 20, Y + 440))
lay = [("x: 64-b words 6 144–6 271", "#ffffff"), ("descriptor: 6 400–6 403", "#ffffff"), ("record 3 (K 256): results 7 678–8 191\n= exactly the last word → accepted", P_ORANGE_L),
       ("record 4: y_dst 7 679 → one word past the end\n→ rejected, 0 reads, 0 writes", P_ORANGE_L)]
for k, (t, f) in enumerate(lay):
    d.ob(PX + 20, Y + 45 + k * 62, 480, 52, t, fill=f, stroke=(P_ORANGE if f != "#ffffff" else "#000000"), sw=(2 if f != "#ffffff" else 1), sans=True, size=10.5)
syn = S
d.zt(PX + 20, Y + 300, "synthetic program (seed 1), tokens = golden:", 12, w=480, align="left", bold=True)
txt = "\n".join(f"r{x['record']}: " + (f"row {x['row']}, check {x['check']}, {x['run_wait']:,} cyc" if x["status"] == "00010005" else "rejected (status 0x7, JOBS 0)") for x in syn)
d.ob(PX + 20, Y + 330, 480, 150, txt, fill="#ffffff", sans=True, size=10)
RR = []
for t, nm in (("real_a", "greedy K 512"), ("real_b", "Gumbel K 128, T 0.7")):
    rr = [x for x in A["runs"].get(t, {}).get("records", []) if x["status"] == "00010005"]
    if rr: RR.append(f"{nm}: row {rr[-1]['row']} (' to'), {rr[-1]['run_wait']:,} cycles, pass 2 {rr[-1]['p2cyc']:,}")
d.ob(PX + 20, Y + 500, 480, 90, "real Qwen3-0.6B head, 'en' position 37, from firmware:\n" + ("\n".join(RR) if RR else "(running)"),
     fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(PX + 20, Y + 610, 480, 70, "r6 = r1 with RINVT and the Gumbel CSRs left set:\ngreedy ignores them (same 2K + 2 words, same check word)", fill="#ffffff", sans=True, size=10.5)
for k, (f, t) in enumerate([(P_FRONT, "firmware"), (P_EXEC, "bs_soc / bs_core"), (P_MEM, "scratchpad / mailbox"), (P_ORANGE_L, "Run 34 focus")]):
    d.ob(X + 500 + k * 180, Y + 775, 160, 34, t, fill=f, stroke="none", size=13, sans=True)
d.separator(HX - 10, Y + 10, Y + 760); d.separator(PX - 10, Y + 10, Y + 760)
d.itlabel(X + 150, Y + 820, 200, "per record"); d.itlabel(HX + 200, Y + 820, 200, "per descriptor"); d.itlabel(PX + 160, Y + 820, 200, "per token")
d.image(X, Y + 860, 1640, H2, os.path.join(SIM, "R34_2_soc_refine_timeline.png"))
d.tri((X + 900, Y + 875 + H2), (X + 1300, Y + 875 + H2), label="Measure →", size=13)
d.image(X, Y + 900 + H2, 1640, H3, os.path.join(SIM, "R34_3_soc_refine_verif.png"))
d.zt(X, Y + 920 + H2 + H3, "Figure R34.1 (format F6). C firmware now drives the complete LM head (screen of every row, top-K, INT8 refine, token) as one "
     "bs_core descriptor: it writes the Gumbel and pass-2 CSRs (orange), issues one refine_en descriptor and reads 2K + 2 result words. "
     "Charts: cycles per record and control cost, real head vs the Run-32 bs_core testbench, verification matrix and planted CSR faults [sim].",
     12, w=1660, h=80, align="left")
d.save(os.path.join(OUT, "R34_1_Firmware_OneDescriptor_Head_F6.drawio")); print("ok")
