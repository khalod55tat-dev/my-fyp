"""Figure R30.1 (format F6, CPU-microarchitecture style, pastel regions): the KV260 PL control subsystem rtl/bs_soc.sv with
the Gumbel CSRs mapped at 0x1100_0000 and the firmware LM-head program (Run 30).
Pink = firmware on the PicoRV32 (record steps: x + descriptor, GSEED -> rk_ok poll, TOK / GSCALE / GSH, bs.cfg / run / wait,
bs.stat 12-15, check word -> mailbox); yellow = bs_soc address decode, bs_pcpi, the new CSR block (orange) and bs_core
(ctrl, engine, bs_gumbel, bs_topk); blue = scratchpad / mailbox with the synthetic TOK t vs t+1 worked example.
Embedded charts R30_2 (firmware timeline + control cost) and R30_3 (verification matrix + faults) [sim].
usage (repo root): python3 tools/runs/r30_fig1.py -> diagrams/daily/R30_1_SoC_Gumbel_CSRs_Firmware_Head_F6.drawio"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-18_run30_soc_head")
A = json.load(open(os.path.join(SIM, "analysis.json"))); S = A["runs"]["syn_s3"]["records"]
RR = A["runs"].get("real_s2", {}).get("records", [])
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
d = ZR("R30_1_SoC_Gumbel_CSRs_Firmware_Head_F6", 1700, 2080)
d.zt(20, 6, "Run 30: Gumbel CSRs CPU-mapped in bs_soc + firmware LM-head pass 1 (greedy / Gumbel / rejected), KV260 PL — format F6", 20, w=1660, align="left", bold=True)
X, Y = 20, 60
# ---------------- firmware
d.region(X, Y, 500, 740, P_FRONT)
d.zt(X + 10, Y + 6, "firmware: PicoRV32 (RV32I, fw/main_head.c)", 15, w=480, align="left", bold=True)
steps = [("1 x + descriptor", "copy x (stands in for the VU), 8 words:\ntopk_en, log2K, gumbel_en, n_pad in w6[31:16]", False),
         ("2 new seed?", "GSEED_LO, then GSEED_HI (starts the\n21-cycle key schedule); poll GSTAT.rk_ok", True),
         ("3 per token", "TOK, GSCALE, GSH  (3 stores ≈ 60 cycles)", True),
         ("4 run", "bs.cfg (descriptor address) · bs.run → job id\nbs.wait → {JOBS, irq, err, done}", False),
         ("5 monitor", "bs.stat 2 / 5 / 11 and 12–15\n(TOPK_CAND, INS, STALL, CYC)", False),
         ("6 report", "check word over the K result words\n+ top row → 16-word mailbox record", False)]
for k, (a, b, new) in enumerate(steps):
    yy = Y + 45 + k * 92
    d.ob(X + 20, yy, 140, 70, a, fill=(P_ORANGE_L if new else "#ffffff"), stroke=(P_ORANGE if new else "#000000"), sw=(2 if new else 1), sans=True, size=11.5)
    d.ob(X + 170, yy, 310, 70, b, fill="#ffffff", sans=True, size=10)
    if k < 5: d.tl((X + 90, yy + 70), None, (X + 90, yy + 92), None, sw=1.3)
d.zt(X + 20, Y + 610, f"control per head record [sim]: {S[1]['csr']} cycles loop baseline,\n+{S[3]['csr'] - S[1]['csr']} for TOK / GSCALE / GSH, +{S[2]['csr'] - S[3]['csr']} for a new seed\n"
     f"(rk_ok after {S[2]['polls']} poll); bs.cfg + bs.run {S[1]['cfg_run']} cycles", 12, w=470, h=90, align="left", color=MAROON, bold=True)
# ---------------- bs_soc
HX = X + 520
d.region(HX, Y, 600, 740, P_EXEC)
d.zt(HX + 10, Y + 6, "bs_soc: address decode → blocks", 15, w=580, align="left", bold=True)
amap = [("0x0000_0000", "firmware BRAM 64 KB", "#ffffff"), ("0x1000_0000", "mailbox → PS", "#ffffff"),
        ("0x1100_0000", "Gumbel CSRs (new)", P_ORANGE_L), ("0x1200_0000", "scratchpad 64 KB, 4 banks", "#ffffff")]
for k, (a, b, f) in enumerate(amap):
    d.ob(HX + 20, Y + 45 + k * 40, 130, 34, a, fill="#ffffff", sans=True, size=10.5)
    d.ob(HX + 155, Y + 45 + k * 40, 225, 34, b, fill=f, stroke=(P_ORANGE if f != "#ffffff" else "#000000"), sw=(2 if f != "#ffffff" else 1), sans=True, size=10.5)
d.ob(HX + 400, Y + 45, 180, 154, "bs_pcpi (block 8)\ncustom-0:\nbs.cfg / bs.run\nbs.wait / bs.stat", fill="#ffffff", sans=True, size=11)
regs = "0x00 GSEED_LO   0x04 GSEED_HI → seed_load pulse\n0x08 TOK[13:0]   0x0C GSCALE[17:0]   0x10 GSH[4:0]\n0x14 GSTAT {busy, err, seeded, rk_ok} (read only)\nwrites wait while busy (CSRs static during a head)"
d.ob(HX + 20, Y + 220, 560, 92, regs, fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.stack3d(HX + 200, Y + 335, 360, 70, n=4, dx=5, dy=5, fill="#ffffff", back_dashed=True,
          label="bs_core: bs_ctrl → front-end + planner →\n4 replay slices (HP0–HP3) → lanes → reduce", sans=True, size=10.5)
d.ob(HX + 20, Y + 430, 270, 70, "bs_gumbel (block 10)\nkey schedule on seed_load → rk_ok\nnoise from TOK, GSCALE, GSH", fill="#ffffff", sans=True, size=10)
d.ob(HX + 310, Y + 430, 270, 70, "bs_topk (block 9)\nK result words at y_dst + i\nregisters 12–15", fill="#ffffff", sans=True, size=10)
d.tl((HX + 290, Y + 465), None, (HX + 310, Y + 465), None, sw=1.3)
d.tl((HX + 110, Y + 312), None, (HX + 110, Y + 430), None, color=ORANGE, sw=2)
d.tl((HX + 50, Y + 430), None, (HX + 50, Y + 312), None, color=ORANGE, sw=2)
d.zt(HX + 115, Y + 360, "g_seed, g_tok,\ng_scale, g_sh", 9.5, w=60, h=40, align="left", color=ORANGE)
d.zt(HX + 54, Y + 375, "rk_ok", 9.5, w=50, align="left", color=ORANGE)
d.tl((HX + 380, Y + 410), None, (HX + 365, Y + 430), None, sw=1.3)
d.zt(HX + 20, Y + 520, "bs_ctrl rejects a Gumbel descriptor until GSEED_HI has been\nwritten (seeded) and waits in START for rk_ok (Run 29)", 11.5, w=560, h=44, align="left")
d.zt(HX + 20, Y + 580, f"CSR block + decode ≈ +{A.get('synth_dlut', 203)} LUT / +{A.get('synth_dff', 136)} FF [est, Yosys, not Vivado];\n"
     f"{A['n_pos_pass']} / {A['n_pos']} positive runs PASS, {A['n_neg_fail']} / {A['n_neg']} planted faults caught [sim]", 12, w=570, h=60, align="left", color=MAROON, bold=True)
# ---------------- scratchpad / mailbox
PX = HX + 620
d.region(PX, Y, 520, 740, P_MEM)
d.zt(PX + 10, Y + 6, "scratchpad + mailbox", 15, w=500, align="left", bold=True)
d.hollow((HX + 580, Y + 465), (PX + 20, Y + 455))
syn = A["syn_case"]["records"]
d.zt(PX + 20, Y + 45, "worked example (synthetic S2.0 head, Gumbel, K 16):", 12, w=480, align="left", bold=True)
for k, r in enumerate([syn[2], syn[3]]):
    yy = Y + 80 + k * 70
    d.ob(PX + 20, yy, 480, 60, f"record {r['record']}: TOK {r['tok']}, GSCALE {r['gscale']}, GSH {r['gsh']}\n"
         f"top row {r['top_row']}, check word {r['check']}  (= golden)", fill="#ffffff", sans=True, size=10.5)
d.zt(PX + 20, Y + 225, f"one TOK step re-draws the noise: the two top-16 sets share\n{A['syn_case']['tok_change_top16_overlap']} row (noise stressed vs the y spread on purpose)", 11, w=480, h=44, align="left")
if RR:
    g = [r for r in RR if r["status"] == "00010005"]
    d.ob(PX + 20, Y + 285, 480, 96, f"real Qwen3-0.6B head, 'en' position 37 (S2.0):\nK 512 greedy: top row {g[0]['top']}, {g[0]['run_wait']:,} cycles\n"
         f"Gumbel T = 1, TOK 37, K 128: top row {g[1]['top']}, {g[1]['run_wait']:,} cycles\nall result words = golden (set and order)", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(PX + 20, Y + 400, 480, 110, "mailbox record (16 words): header, job id, status, BEATS,\nAXI reads, JOBS, check word, top row, TOPK_CAND / INS /\nSTALL / CYC, CSR cycles, rk_ok polls, cfg+run, run→wait\n→ the PS compares it with expect.hex",
     fill="#ffffff", sans=True, size=10.5)
d.ob(PX + 20, Y + 530, 480, 70, "record 0: Gumbel descriptor before any GSEED write\n→ status err + irq, 0 beats, JOBS 0 (as designed)", fill="#ffffff", sans=True, size=10.5)
for k, (f, t) in enumerate([(P_FRONT, "firmware"), (P_EXEC, "bs_soc / bs_core"), (P_MEM, "scratchpad / mailbox"), (P_ORANGE_L, "Run 30")]):
    d.ob(X + 500 + k * 180, Y + 755, 160, 34, t, fill=f, stroke="none", size=13, sans=True)
d.separator(HX - 10, Y + 10, Y + 740); d.separator(PX - 10, Y + 10, Y + 740)
d.itlabel(X + 150, Y + 800, 200, "per record"); d.itlabel(HX + 200, Y + 800, 200, "per descriptor"); d.itlabel(PX + 160, Y + 800, 200, "per token")
d.image(X, Y + 840, 1640, int(1640 * 4.6 / 13), os.path.join(SIM, "R30_2_soc_head_timeline.png"))
d.tri((X + 900, Y + 1425), (X + 1300, Y + 1425), label="Measure →", size=13)
d.image(X, Y + 1440, 1640, int(1640 * 3.8 / 13), os.path.join(SIM, "R30_3_soc_head_verif.png"))
d.zt(X, Y + 1925, "Figure R30.1 (format F6). The firmware now drives the whole LM-head pass 1: it writes the Gumbel CSRs through the new "
     "0x1100_0000 window (orange), starts the head descriptor with the PCPI instructions and reads the tracker registers; the CSR wires "
     "feed bs_gumbel inside bs_core. Charts: firmware timeline and control cost per record, verification matrix and planted faults [sim].",
     12, w=1660, h=80, align="left")
d.save(os.path.join(OUT, "R30_1_SoC_Gumbel_CSRs_Firmware_Head_F6.drawio")); print("ok")
