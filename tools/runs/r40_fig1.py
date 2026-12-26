"""Figure R40.1 (format F6, CPU-microarchitecture style, pastel regions): BitSieve A4 draft (NM3), host side vs memory
side. Left: host (residual stream, norms, INT8 quantiser, top-K merge + sampling, sequencer). Middle: the host link with
the A4 packets and one decoder layer as 4 round trips (placement P3, real byte counts for Qwen3-0.6B, N = 8). Right: one
of N rank units (stacked) with the A3 engine plus the memory-side steps moved by A4. Embedded charts R40_2 and R40_3.
usage (repo root): python3 tools/runs/r40_fig1.py"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-26_run40_nm3_a4"); A = json.load(open(os.path.join(SIM, "analysis.json")))
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
from PIL import Image
def hgt(png, w=1640):
    a, b = Image.open(os.path.join(SIM, png)).size; return int(w * b / a)
H2, H3 = hgt("R40_2_a4_packets.png"), hgt("R40_3_a4_quality.png")
M = A["main"]["Qwen3-0.6B|512|8"]; M8 = A["main"]["Qwen3-8B|512|8"]; Yn = A["ynarrow"]; C = A["colsplit"]
H, F, QD, N = 1024, 3072, 2048, 8

d = ZR("R40_1_A4_Host_Memory_Split_F6", 1700, 900 + H2 + 60 + H3 + 200)
d.zt(20, 6, "Run 40: BitSieve A4 draft (NM3) — what sits at the host and what sits in each rank unit, and the packets between them — format F6", 20, w=1660, align="left", bold=True)
X, Y = 20, 60
# ---------------- host
d.region(X, Y, 470, 800, P_FRONT)
d.zt(X + 10, Y + 6, "host side (KV260 PS + small VU, or any SoC)", 15, w=450, align="left", bold=True)
d.ob(X + 20, Y + 45, 430, 60, "residual stream h (fp32, 1 × H)\nembedding lookup, final RMSNorm", fill="#ffffff", sans=True, size=10.5)
d.ob(X + 20, Y + 120, 430, 80, "per layer: RMSNorm (input, post-attention),\nresidual add of o / down outputs (fp16 in),\nINT8 quantiser q8 of every broadcast x (§7.5)", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(X + 20, Y + 215, 430, 60, "LM head: merge N·K refined logits {row, z} (exact),\ngreedy / Gumbel pick, token out", fill="#ffffff", sans=True, size=10.5)
d.ob(X + 20, Y + 290, 430, 60, "sequencer: CMD packets per round trip, tags,\ncompletion counts per unit, error / retry", fill="#ffffff", sans=True, size=10.5)
d.stack3d(X + 20, Y + 370, 200, 90, n=2, dx=5, dy=5, fill="#ffffff", back_dashed=True, label="host VU\n16 fp32 lanes\n(bs_vu_norm)", sans=True, size=10.5)
d.ob(X + 240, Y + 370, 210, 90, "no weights,\nno KV cache,\nno plans at the host", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=11)
d.zt(X + 20, Y + 480, "The host never reads a weight byte. What it sends per\ntoken is x (INT8) four times per layer; what it gets back\nis fp16 vectors after the memory-side final scale.", 11.5, w=430, h=70, align="left")
d.ob(X + 20, Y + 565, 430, 120, "decisions [A4 draft]\n• plan made in every unit from the broadcast x\n• y leaves a unit as fp16 (final scale in the unit)\n• qkv rows head-aligned, gate / up rows paired\n• o / down stay row slices (column split rejected)",
     fill="#ffffff", sans=True, size=10.5)
# ---------------- link
LX = X + 490
d.region(LX, Y, 560, 800, P_EXEC)
d.zt(LX + 10, Y + 6, "host link: A4 packets (one shared DDR4 channel)", 15, w=540, align="left", bold=True)
pk = [("CMD  32 B / unit", "A3 descriptor (§7.1) + unit id, row base, tile height h"),
      ("X    d + 4 B, broadcast", "INT8 x + fp32 s_x + tag; one rank-broadcast write"),
      ("Y    2 B / row", "fp16 y after the unit's final scale; tag, unit, row base"),
      ("ATT  2 B / value", "fp16 attention output of the unit's heads"),
      ("HEAD 8 B / row", "K refine words {row u32, z fp32} per unit")]
for k, (a, b) in enumerate(pk):
    d.ob(LX + 20, Y + 45 + k * 46, 170, 38, a, fill=P_ORANGE_L if k in (2, 3) else "#ffffff", stroke=P_ORANGE if k in (2, 3) else None, sans=True, size=10)
    d.ob(LX + 195, Y + 45 + k * 46, 345, 38, b, fill="#ffffff", sans=True, size=10)
d.zt(LX + 20, Y + 285, "one decoder layer, placement P3, Qwen3-0.6B, N = 8 (bytes per unit-set):", 11.5, w=520, align="left", bold=True)
rt = [(f"1  X {H + 4} B → qkv, q/k norm, RoPE, KV append, attention", f"← ATT {2 * QD} B"),
      (f"2  X {QD + 4} B → o (row slice)", f"← Y {2 * H} B"),
      (f"3  X {H + 4} B → gate;up, SiLU(g)·u in the unit", f"← Y {2 * F} B"),
      (f"4  X {F + 4} B → down (row slice)", f"← Y {2 * H} B")]
for k, (a, b) in enumerate(rt):
    d.ob(LX + 20, Y + 315 + k * 44, 390, 36, a, fill="#ffffff", sans=True, size=10)
    d.ob(LX + 415, Y + 315 + k * 44, 125, 36, b, fill=P_ORANGE_L, stroke=P_ORANGE, sans=True, size=10)
d.ob(LX + 20, Y + 500, 520, 115, "per token [sim, 16.2 GB/s, RTT 100 ns, N = 8]\n"
     f"P0 (Run 39): {M['P0']['MB']:.2f} MB, {M['P0']['rtts']} round trips → {M['P0']['tok_s']:.0f} tok/s\n"
     f"P3 (A4):      {M['P3']['MB']:.2f} MB, {M['P3']['rtts']} round trips → {M['P3']['tok_s']:.0f} tok/s  (no link {M['P0']['nolink']:.0f})\n"
     f"Qwen3-8B: {M8['P0']['MB']:.1f} → {M8['P3']['MB']:.1f} MB, {M8['P0']['tok_s']:.1f} → {M8['P3']['tok_s']:.1f} tok/s",
     fill="#ffffff", sans=True, size=10.5)
d.zt(LX + 20, Y + 625, "y as fp16 costs nothing measurable; INT8 y per unit slice\n"
     f"raises KL vs FP by {100 * (Yn['all-int8u']['wiki']['kl'] / Yn['A8']['wiki']['kl'] - 1):.0f} % (wiki); "
     f"o / down by columns: {100 * (C['P4-fp32']['code']['kl'] / C['N3.0']['code']['kl'] - 1):+.0f} … {100 * (C['P4-fp32']['wiki']['kl'] / C['N3.0']['wiki']['kl'] - 1):+.0f} %\n(no gain; within the A8 run-to-run spread) and slower at N = 8.", 11.5, w=530, h=80, align="left", color=MAROON, bold=True)
d.tl((LX - 15, Y + 335), None, (LX + 20, Y + 335), None, sw=1.3, both=True)
# ---------------- unit
UX = LX + 580
d.region(UX, Y, 610, 800, P_MEM)
d.zt(UX + 10, Y + 6, "memory side: rank unit u (of N), on its rank's 64-b data path", 15, w=590, align="left", bold=True)
d.stack3d(UX + 20, Y + 45, 270, 120, n=4, dx=6, dy=6, fill="#ffffff", back_dashed=True,
          label="A3 engine (4 slices)\nfront-end + planner on the\nbroadcast x (plan made here),\nreplay, lanes, reduce", sans=True, size=10.5)
d.ob(UX + 320, Y + 45, 270, 120, "row slice of every matrix:\nd_out / N rows, tiles of h ≤ 1 024\n(A4 descriptor field h; drain /\nreduce h/4 cycles)", fill="#ffffff", sans=True, size=10.5)
d.ob(UX + 20, Y + 190, 570, 50, "final scale (§7.5) → fp16 out   [A4: moved from the host; bs_vu_norm lanes reused]", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(UX + 20, Y + 255, 570, 75, "head-aligned qkv: q heads 2g, 2g+1, k head g, v head g of its kv groups g\n→ q/k RMSNorm, RoPE, q8, KV append, attention over its own KV cache\n(KV of kv head g lives in this rank: no KV byte on the link)",
     fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(UX + 20, Y + 345, 570, 50, "paired gate / up rows → SiLU(g)·u in the unit (F/N values out instead of 2F/N)", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10.5)
d.ob(UX + 20, Y + 410, 570, 60, "LM head: its tiles of the S2.0 screen, top-K tracker + Gumbel noise,\npass 2 of its own K rows (local top-K; host merge exact)", fill="#ffffff", sans=True, size=10.5)
d.stack3d(UX + 20, Y + 495, 260, 110, n=3, dx=6, dy=6, fill="#ffffff", back_dashed=True, label="rank DRAM (own)\nweight planes, row copy,\nKV cache of its heads,\ncos/sin rows", sans=True, size=10.5)
d.ob(UX + 310, Y + 495, 280, 110, "link port (NM4 on the KV260):\nCMD / X in, Y / ATT / HEAD out,\nrate limit + byte counters", fill="#ffffff", sans=True, size=10.5)
d.zt(UX + 20, Y + 625, "Orange = moved from the host to the unit by A4. Element-\nwise work per unit is 1/N of the token's; the host keeps\nonly what needs the whole vector (norms, residual, q8).", 11.5, w=570, h=70, align="left")
d.tl((UX + 10, Y + 550), None, (UX + 18, Y + 105), None, pts=[(UX + 10, Y + 105)], sw=1.6, color=NAVY)
for k, (fc, tx) in enumerate([(P_FRONT, "host"), (P_EXEC, "link / packets"), (P_MEM, "rank unit"), (P_ORANGE_L, "A4 change")]):
    d.ob(X + 500 + k * 180, Y + 815, 160, 34, tx, fill=fc, stroke="none", size=13, sans=True)
d.separator(LX - 10, Y + 10, Y + 800); d.separator(UX - 10, Y + 10, Y + 800)
d.itlabel(X + 140, Y + 860, 200, "per token"); d.itlabel(LX + 180, Y + 860, 200, "per round trip"); d.itlabel(UX + 200, Y + 860, 200, "per unit")
d.image(X, Y + 900, 1640, H2, os.path.join(SIM, "R40_2_a4_packets.png"))
d.tri((X + 900, Y + 915 + H2), (X + 1300, Y + 915 + H2), label="Measure →", size=13)
d.image(X, Y + 940 + H2, 1640, H3, os.path.join(SIM, "R40_3_a4_quality.png"))
d.zt(X, Y + 960 + H2 + H3, "Figure R40.1 (format F6). BitSieve A4 draft: the host keeps the residual stream, norms, the INT8 quantiser and the token pick; "
     "every rank unit keeps its weights, plans, KV cache and attention, applies the final scale and sends fp16. Charts: link bytes per token and "
     "tok/s against link rate for placements P0–P4 [sim]; quality of the link formats and of a column split of o / down on real Qwen3-0.6B [meas].",
     12, w=1660, h=80, align="left")
d.save(os.path.join(OUT, "R40_1_A4_Host_Memory_Split_F6.drawio")); print("ok")
