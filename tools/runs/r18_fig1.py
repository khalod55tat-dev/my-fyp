"""Figure R18.1 (format F5, decision + system composite, Zafri Fig 3.3): Gumbel mode on the S2.0 screen + the trace log (Run 18).
Left dotted panel: bracketed x × W_head (S2.0: half the columns) = y_int, ⊕ Gumbel noise (Speck32/64 + segmented ROM), top-K.
White diamond with maroon outline: "which sampler?" -> normal mode (greedy / top-k / min-p, K = 512) or Gumbel mode (T only).
Teal chassis with orange engine squares; DRAM box with the head planes the screen reads (P0/P1), the R0/R1 planes no head
pass reads any more, and the row-major INT8 copy. Orange dotted side panel: VU pass 2 adder tree, argmax(z/T + g), and the
new CRC-32 trace unit -> 30-word log per token. Embedded measured charts R18_2 (rank CCDF) and R18_3 (P(differ) vs K).
usage (repo root): python3 tools/runs/r18_fig1.py -> diagrams/daily/R18_1_Gumbel_S2_Trace_F5.drawio"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-11_run18_gumbel_s2")
G = json.load(open(os.path.join(SIM, "gumbel_s2.json"))); TR = json.load(open(os.path.join(SIM, "tracker_gumbel.json")))
TH = json.load(open(os.path.join(SIM, "trace_hash.json")))
r = lambda s, T: G["res"][f"{s}|{T}"]; ND = r("S2.0", 1.0)["n"]
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
d = ZR("R18_1_Gumbel_S2_Trace_F5", 1700, 1250)
d.zt(20, 6, "Run 18: Gumbel sampling on the cheaper S2.0 screen, and a CRC trace log for the board demo — format F5", 20, w=1650, align="left", bold=True)
X, Y = 20, 60
d.ob(X, Y, 320, 560, "", fill="none", dashed="2 3", sw=1.5)
d.zt(X + 10, Y + 8, "pass 1 (engine): S2.0 screen", 12, w=300, bold=True)
d.zt(X + 10, Y + 36, "x (INT8)", 11, w=110); d.bmatrix(X + 50, Y + 60, 6, 1, cell=9, gap=2, color="#c8174e", hi={(1, 0), (4, 0), (5, 0)})
d.zt(X + 88, Y + 100, "×", 18, w=40)
d.zt(X + 130, Y + 36, "W_head, half the columns (P0 P1)", 11, w=185)
d.bmatrix(X + 150, Y + 60, 10, 8, cell=9, gap=2, color="#1b8db6", hi={(rr, c) for rr in range(10) for c in (1, 4, 5)})
d.zt(X + 125, Y + 185, "=", 18, w=40)
d.zt(X + 20, Y + 210, "y_int (36 b) per row", 11, w=150, align="left")
d.bmatrix(X + 150, Y + 210, 10, 1, cell=9, gap=2, color="#9fc9df", hi={(2, 0), (7, 0)})
d.zt(X + 185, Y + 250, "⊕", 26, w=40, color=ORANGE)
d.ob(X + 222, Y + 240, 92, 62, "Gumbel n_i\nSpeck32/64 +\nseg. ROM (Run 14)", size=9, fill=P_ORANGE_L, dashed=True)
d.zt(X + 10, Y + 330, "top-K tracker on sat36(y_int + n_i)\nnormal mode K = 512, Gumbel K = 128\nonly K rows reach pass 2", 11, w=200, h=60, align="left")
d.tl((X + 260, Y + 330), None, (X + 260, Y + 400), None, sw=1.2)
d.ob(X + 60, Y + 405, 220, 60, "K row ids (+ keys)", fill="#ffffff", size=12)
d.zt(X + 10, Y + 480, f"Gumbel winner's rank in the perturbed S2.0 order: max {max(r('S2.0', T)['rank_max'] for T in G['T'])} over {len(G['T'])} × {ND:,} draws [meas]", 11, w=300, h=40, color=MAROON)
DI = d.odiamond(X + 380, Y + 170, 210, 190, "which\nsampler?", size=16)
d.tl((X + 280, Y + 435), None, DI, "l", pts=[(X + 350, Y + 435), (X + 350, Y + 265)], sw=1.2)
NO = d.ob(X + 375, Y + 420, 220, 90, "greedy · top-k ≤ K · min-p\n→ normal mode, S2.0 + K = 512\n(Run 17)", fill="#ffffff", size=11)
d.tl(DI, "b", NO, "t", sw=1.2, label="normal", size=11)
m = d.zchassis(X + 650, Y + 40, 290, 400, cpu="PicoRV32 + VU", engine="BitSieve", engine_n=6)
d.tl(DI, "t", m["ME"], "l", pts=[(X + 485, Y + 120), (X + 630, Y + 120), (X + 630, Y + 360)], sw=1.5, color="#c8174e")
d.zt(X + 340, Y + 80, "T only → Gumbel mode\nnow also on S2.0, K = 128", 11, w=150, h=52, color="#c8174e", align="left")
d.ob(X + 620, Y + 470, 350, 140, "", fill="#ffffff")
d.zt(X + 630, Y + 474, "LM head in DDR4 (KV260)", 12, w=330, align="left", bold=True)
d.ob(X + 632, Y + 500, 105, 70, "N0: P0 P1\n79 MB\n(screen)", size=10, fill=ORANGE, fc="#ffffff")
d.ob(X + 745, Y + 500, 105, 70, "N1: R0 R1\n79 MB\nno longer read", size=10, fill="#ffffff", dashed=True, stroke=GREY)
d.ob(X + 858, Y + 500, 105, 70, "row-major\nINT8 copy\n157 MB (pass 2)", size=10, fill=P_ORANGE_L)
d.zt(X + 630, Y + 576, "both modes read only N0 + scales in pass 1 → the R planes can leave the image", 10, w=330, h=30, italic=True, color=GREY)
SX = X + 1010
d.ob(SX, Y, 320, 610, "", fill="none", stroke=ORANGE, dashed="2 3", sw=1.5)
d.zt(SX + 10, Y + 8, "pass 2 + sampler + trace (VU)", 12, w=300, bold=True, color=ORANGE)
d.adder_tree(SX + 40, Y + 46, levels=3, d=18, dx=28)
d.zt(SX + 10, Y + 205, "K rows × 1024 INT8 MAC → z_i", 12, w=300, h=24)
d.ob(SX + 20, Y + 240, 280, 66, "Gumbel: token = argmax_i (z_i / T + g_i)\nnormal: greedy / top-k / min-p over K", size=11)
d.barrow((SX + 160, Y + 312), (SX + 160, Y + 360), width=24)
d.ob(SX + 20, Y + 368, 280, 120, "", fill=P_MEM)
d.zt(SX + 28, Y + 372, "CRC-32 trace unit (new, A3 §7.3)", 12, w=270, bold=True, align="left")
d.zt(SX + 28, Y + 398, "per layer: crc32(h2, 1 024 fp32 words)\nhead: crc32(row ids ‖ z)\nlog per token: L0 … L27, HEAD, token\n(30 words; PS compares with golden)", 11, w=270, h=86, align="left")
d.grid(SX + 30, Y + 500, 1, 30, cell=8, gap=1, color=lambda rr, c: (ORANGE if c in (28, 29) else "#9fc9df"))
d.zt(SX + 10, Y + 515, "one trace log row per token", 10, w=300, italic=True, color=GREY)
d.zt(SX + 10, Y + 540, "4 planted faults: 16 tokens unchanged in 4 / 4;\ntrace names the layer in 2 / 2 that change an\noutput (2 absorbed by q8: bit-identical) [meas]", 11, w=300, h=58, color=MAROON)
d.tl((X + 972, Y + 540), None, (SX, Y + 540), None, color=ORANGE, sw=2)
d.image(X, Y + 640, 1080, 349, os.path.join(SIM, "R18_2_rank_ccdf.png"))
d.image(X + 1090, Y + 640, 570, 240, os.path.join(SIM, "R18_3_rank_vs_K.png"))
d.zt(X + 1090, Y + 890, f"Measured on real Qwen3-0.6B weights, every block at spec, 1 980 positions × 24 draws × T 0.7 / 1.0 / 1.5. "
     f"S2.0, K = 32: {r('S2.0', 1.0)['miss_32']} of {ND:,} draws differ at T = 1 (N3.0: {r('N3.0', 1.0)['miss_32']}). "
     f"Gumbel mode on S2.0: 57.9 → 62.3 tok/s at ctx 512 [sim].", 12, w=570, h=90, align="left")
d.zt(X, Y + 1000, "Figure R18.1 (format F5). Sampler decision after the S2.0 screen: normal mode for greedy / top-k / min-p, Gumbel mode for temperature-only sampling, both on the same half-column screen; "
     "the VU adds a CRC-32 trace of every layer output so the KV260 run can be compared with the golden model per token.", 12, w=1650, h=50, align="left")
d.save(os.path.join(OUT, "R18_1_Gumbel_S2_Trace_F5.drawio")); print("ok")
