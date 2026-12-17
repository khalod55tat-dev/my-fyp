"""Figure R29.1 (format F6, CPU-microarchitecture style, pastel regions): the LM-head pass 1 inside rtl/bs_core.sv (Run 29).
Pink = control (bs_ctrl: descriptor fields topk_en / log2K / gumbel_en / n_pad, checks, START wait for rk_ok, RUN waits for
the tracker); yellow = datapath (front-end + planner + 4 replay slices + lanes + reduce, y stream switch, bs_gumbel,
bs_topk); blue = scratchpad / monitor (K result words at y_dst + i, registers 12-15). Orange accent = new in Run 29.
Worked example: real Qwen3-0.6B head, prompt 'en' position 37, S2.0 screen, K = 512 (bit-exact). Embedded charts R29_2
(timeline of the four real full-head runs) and R29_3 (verification matrix) [sim].
usage (repo root): python3 tools/runs/r29_fig1.py -> diagrams/daily/R29_1_Head_Pass1_in_bs_core_F6.drawio"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-17_run29_head_core")
A = json.load(open(os.path.join(SIM, "analysis.json"))); WX = json.load(open(os.path.join(SIM, "worked_example.json")))
R = {r["case"]: r for r in A["real"]}; r0 = R["real_en_p37_S2_K512"]
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
d = ZR("R29_1_Head_Pass1_in_bs_core_F6", 1700, 2040)
d.zt(20, 6, "Run 29: LM-head pass 1 as one descriptor through bs_core (engine → bs_gumbel → bs_topk → scratchpad), KV260 PL — format F6", 20, w=1660, align="left", bold=True)
X, Y = 20, 60
# ---------------- control
d.region(X, Y, 500, 720, P_FRONT)
d.zt(X + 10, Y + 6, "control: bs_ctrl (block 7)", 15, w=480, align="left", bold=True)
d.ob(X + 20, Y + 45, 460, 120, "head descriptor (32 B)\nw0: mode = M0 S2.0, topk_en[25], log2K[29:26] = 9, gumbel_en[30]\n"
     "w1: d_in 1 024, n_tiles 149     w5: x_src, y_dst\nw6: [31:16] n_pad = 640   [15:0] next\nw7: N_any 512, N_hi 0", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
st = [("IDLE → DESC", "8 words from the scratchpad (port A)"),
      ("START", "checks: blk_en, topk + STREAM, log2K ∉ 1..9,\nn_pad > 1 023, n_tiles > 256, K > n_rows,\ngumbel w/o topk or w/o GSEED → err + irq"),
      ("wait rk_ok", "Gumbel only: ≤ 21 cycles after a GSEED write"),
      ("RUN", "until engine done ∧ front-end / planner idle\n∧ tracker done (incl. sorted output)"),
      ("FLUSH → DONE", "JOBS + 1, irq; chain if w6[15:0] ≠ 0")]
for k, (a, b) in enumerate(st):
    yy = Y + 185 + k * 84
    d.ob(X + 20, yy, 130, 64, a, fill=(P_ORANGE_L if k in (1, 2, 3) else "#ffffff"), sans=True, size=11)
    d.ob(X + 160, yy, 320, 64, b, fill="#ffffff", sans=True, size=9.5)
    if k < 4: d.tl((X + 85, yy + 64), None, (X + 85, yy + 84), None, sw=1.3)
d.zt(X + 20, Y + 615, f"9 / 9 invalid head descriptors rejected (no read,\nno write, err + irq) [sim]; bs_ctrl ≈ "
     f"{A['synth']['bs_ctrl']['LUT']:,} LUT [est]\n(Run 28: {A['synth']['bs_ctrl_r28']['LUT']:,})", 12, w=470, h=80, align="left", color=MAROON, bold=True)
# ---------------- datapath
HX = X + 520
d.region(HX, Y, 600, 720, P_EXEC)
d.zt(HX + 10, Y + 6, "datapath: blocks 1–6 → 10 → 9", 15, w=580, align="left", bold=True)
d.ob(HX + 20, Y + 45, 560, 50, "front-end + planner: S2.0 tier map of x (512 of 1 024 columns), Plan RAM", fill="#ffffff", sans=True, size=11)
d.stack3d(HX + 20, Y + 120, 540, 64, n=4, dx=5, dy=5, fill="#ffffff", back_dashed=True,
          label="4 replay slices on HP0–HP3 → lanes → drain: 149 tiles × 1 024 rows\n2 517 504 beats (40.3 MB of P0/P1 planes)", sans=True, size=10.5)
d.ob(HX + 20, Y + 215, 560, 46, "reduce: y_int, 4 rows per beat (row = 1024τ + y_row + 16k)", fill="#ffffff", sans=True, size=11)
d.tl((HX + 300, Y + 95), None, (HX + 300, Y + 115), None, sw=1.3); d.tl((HX + 300, Y + 189), None, (HX + 300, Y + 215), None, sw=1.3)
d.odiamond(HX + 220, Y + 280, 160, 70, "topk_en ?", size=13)
d.tl((HX + 300, Y + 261), None, (HX + 300, Y + 280), None, sw=1.3)
d.ob(HX + 20, Y + 290, 170, 50, "0: y → port B\n(y_dst + 1024τ + r)", fill="#ffffff", sans=True, size=10)
d.tl((HX + 220, Y + 315), None, (HX + 190, Y + 315), None, sw=1.3)
d.ob(HX + 20, Y + 375, 560, 70, "bs_gumbel (block 10): +n = Gumbel noise in y LSBs when gumbel_en, else y unchanged;\n"
     "30-cycle pipeline, adv = !k_valid ∨ k_ready  — CSRs GSEED / TOK / GSCALE / GSH", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.tl((HX + 300, Y + 350), None, (HX + 300, Y + 375), None, label="1", sw=1.3)
d.ob(HX + 20, Y + 470, 560, 70, "bs_topk (block 9): pre-filter → FIFO 8 → heap of K; rows ≥ n_rows ignored\n"
     "(n_rows = 1024 n_tiles − n_pad = 151 936); K extract-min steps after the last tile", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.tl((HX + 300, Y + 445), None, (HX + 300, Y + 470), None, sw=1.3)
d.zt(HX + 20, Y + 560, f"real head [sim]: last y at {r0['last_y']:,} cycles, last key +{r0['noise_latency']}, done at {r0['done']:,}\n"
     f"= {r0['pass1_ms']:.2f} ms per token at 250 MHz; sorted output {r0['exposed_after_last_y'] - r0['noise_latency']:,} cycles exposed;\n"
     f"inserts {r0['tk_ins']:,} (Run 27 / 28: 1 595); reduce held {r0['tk_stall']:,} cycles,\nnever the last tile; port utilisation {r0['util']} %",
     12, w=570, h=110, align="left", color=MAROON, bold=True)
# ---------------- scratchpad / monitor
PX = HX + 620
d.region(PX, Y, 520, 720, P_MEM)
d.zt(PX + 10, Y + 6, "scratchpad + monitor", 15, w=500, align="left", bold=True)
d.hollow((HX + 580, Y + 505), (PX + 20, Y + 90))
d.ob(PX + 20, Y + 45, 480, 60, "new port sk_*: one 64-b word per cycle (same ready as port B)\nword y_dst + i = {[57:40] row, [39:0] key + 2^35}, i = 0 largest", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10)
rows = WX["real_en_p37_S2_K512"]
d.zt(PX + 20, Y + 120, "worked example (real, 'en' position 37, S2.0, K 512):", 12, w=480, align="left", bold=True)
for k, (row, tok, y) in enumerate(rows):
    d.ob(PX + 20, Y + 150 + k * 40, 90, 34, f"y_dst + {k}", fill="#ffffff", sans=True, size=10)
    d.ob(PX + 115, Y + 150 + k * 40, 385, 34, f"row {row:>5}  '{tok.strip()}'   y_int {y:,}", fill="#ffffff", sans=True, size=10)
d.ob(PX + 20, Y + 355, 480, 34, f"⋮   … y_dst + 511   (all 512 words = golden, set and order)", fill="#ffffff", sans=True, size=10)
g = WX["real_en_p37_S2G_K128"]
d.zt(PX + 20, Y + 405, "Gumbel mode (T = 1, TOK 37, K 128): "
     + ", ".join(f"'{t.strip()}'" for _, t, _ in g[:4]) + " …\n= golden keys of Run 14 / 28, bit-exact", 11, w=480, h=50, align="left")
d.ob(PX + 20, Y + 470, 480, 80, "monitor registers (bs.stat): 12 TOPK_CAND, 13 TOPK_INS,\n14 TOPK_STALL (reduce cycles held), 15 TOPK_CYC\n→ the firmware sees the tracker load per token",
     fill="#ffffff", sans=True, size=10.5)
d.zt(PX + 20, Y + 570, f"{len(A['real'])} real full-head runs + {A['n_pos']-len(A['real'])} synthetic runs bit-exact;\n"
     f"{A['words_checked']:,} result words checked; faults F4, F5, F6, F8 caught;\nF7 (no rk_ok wait) masked by design [sim]", 12, w=490, h=90, align="left", color=MAROON, bold=True)
for k, (f, t) in enumerate([(P_FRONT, "control"), (P_EXEC, "datapath"), (P_MEM, "scratchpad / monitor"), (P_ORANGE_L, "Run 29")]):
    d.ob(X + 500 + k * 180, Y + 735, 160, 34, t, fill=f, stroke="none", size=13, sans=True)
d.separator(HX - 10, Y + 10, Y + 720); d.separator(PX - 10, Y + 10, Y + 720)
d.itlabel(X + 150, Y + 780, 200, "per descriptor"); d.itlabel(HX + 200, Y + 780, 200, "per beat"); d.itlabel(PX + 160, Y + 780, 200, "per token")
d.image(X, Y + 820, 1640, int(1640 * 4.4 / 13), os.path.join(SIM, "R29_2_head_core_timeline.png"))
d.tri((X + 900, Y + 1385), (X + 1300, Y + 1385), label="Measure →", size=13)
d.image(X, Y + 1400, 1640, int(1640 * 3.6 / 13), os.path.join(SIM, "R29_3_head_core_verif.png"))
d.zt(X, Y + 1870, "Figure R29.1 (format F6). The LM-head pass 1 now runs as one descriptor in RTL: the controller decodes topk_en / log2K / "
     "gumbel_en / n_pad and checks them (pink); the reduce stream is switched from port B to the Gumbel noise unit and the top-K tracker "
     "(yellow); the K result words land in the scratchpad in the golden order and the tracker counters are readable as monitor registers "
     "(blue). Charts: three real 149-tile head runs (timeline, time vs the Run-17 model) and the verification matrix [sim].", 12, w=1660, h=80, align="left")
d.save(os.path.join(OUT, "R29_1_Head_Pass1_in_bs_core_F6.drawio")); print("ok")
