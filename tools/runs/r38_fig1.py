"""R38.1 (Run 38, format F1 storyboard): where the BitSieve engine sits. (a) host side: the planned weight planes and the
KV cache cross the host link (the memory wall); (b) memory side: the engine sits next to the DDR, only x, y, q and the
attention output cross. Numbers from sim/2026-12-25_run38_nm_placement (token model + RTL); embedded R38.2.
usage (repo root): python3 tools/runs/r38_fig1.py"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); SIM = os.path.join(ROOT, "sim", "2026-12-25_run38_nm_placement")
from zref import *
A = json.load(open(os.path.join(SIM, "analysis.json"))); S = A["token"]["summary"]; LM = A["token"]["link_MB"]
RT = json.load(open(os.path.join(SIM, "token_place.json")))["rates_GBps"]
def at(key, pl, r): return S[key][pl][RT.index(r)]
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
d = ZR("R38_1_Placement_Storyboard_F1", 1720, 1240)
d.zt(20, 6, "Run 38 · Same engine, two places: host side vs memory side (Qwen3-0.6B decode token, N3.0 layers + S2.0/K512 head)", 20, w=1650, align="left", bold=True)


def wall(x, y, h, label):
    d.ob(x, y, 46, h, "", fill="#eeeeee", stroke="#666666", dashed=True)
    for k in range(int(h / 26)): d.ob(x + 4 + (k % 2) * 8, y + 6 + k * 26, 30, 18, "", fill="#d9d9d9", stroke="#888888", sw=0.6)
    d.zt(x - 30, y + h + 4, label, 11, w=106, color="#444444")


def story(Y, title, col, host_side):
    d.zpanel(20, Y, 1060, 300, title, color=col, tsize=13)
    # operands
    d.tensor(50, Y + 175, 62, 3, "#6b1030", "#c8174e", label="x (INT8)")
    d.zt(125, Y + 165, "∗", 30, w=30)
    for k, (c0, c1, t) in enumerate((("#0d6f8c", "#1b8db6", "N0 planes"), ("#0d6f8c", "#1b8db6", "N1 planes"), ("#a0526e", "#d08aa4", "KV cache"))):
        d.box(170, Y + 90 + k * 34, 24, 24, "", f"rounded=0;html=1;fillColor={c0};gradientColor={c1};strokeColor=none;")
        d.zt(198, Y + 92 + k * 34, t, 11, w=80, align="left")
    d.zt(160, Y + 58, "in DDR4 (KV260)", 11, w=120, color=GREY)
    d.zt(275, Y + 165, "=", 30, w=30)
    d.tensor(315, Y + 175, 62, 3, "#1d8c2a", "#7ed37f", label="y, token")
    if host_side:
        wall(400, Y + 50, 210, "host link =\nmemory wall")
        d.zchassis(470, Y + 40, 220, 240, cpu="Host CPU", engine="BitSieve + VU", engine_n=5, bus="host link")
        d.ob(720, Y + 45, 340, 170, "", fill="#ffffff", stroke=ORANGE, sw=1.6)
        d.zt(730, Y + 50, "crosses the link per token [sim]", 12, w=320, color=ORANGE, bold=True)
        d.zt(730, Y + 72, f"• every planned weight plane + head screen\n• K 512 pass-2 rows, the whole KV cache\n• {LM['N3.0|512|HOST']:.0f} MB at ctx 512, {LM['N3.0|4096|HOST']:.0f} MB at 4096\n• link 4 GB/s: {at('N3.0|512|0', 'HOST', 4):.1f} tok/s\n• link 16 GB/s, RTT 1 µs: {at('N3.0|512|1000', 'HOST', 16):.1f} tok/s\n  (16 reads × 4 ports cannot hide 1.3 µs)", 11, w=320, align="left", h=135)
        cx = 660
    else:
        d.ob(395, Y + 45, 260, 240, "", fill="#ffffff", stroke=TEAL_D, sw=1.6)
        d.zt(400, Y + 50, "memory-side unit (next to DDR)", 12, w=250, color=TEAL_D, bold=True)
        for k in range(5): d.ob(410 + k * 46, Y + 76, 38, 26, "", fill=ORANGE, stroke="#000000", sw=0.8)
        d.zt(405, Y + 104, "BitSieve slices + head + KV stream", 10, w=245, align="left", color=GREY)
        d.zt(405, Y + 122, f"link: x, y, q, attn out = {LM['N3.0|512|MEM-B']:.1f} MB/token\n({LM['N3.0|512|HOST'] / LM['N3.0|512|MEM-B']:.0f}× less than host side, ctx 512)\nlink 4 GB/s: {at('N3.0|512|0', 'MEM-B', 4):.1f} tok/s; 1 GB/s: {at('N3.0|512|0', 'MEM-B', 1):.1f}\nlink ≥ 16 GB/s: no gain (one channel)", 10, w=245, align="left", h=70)
        wall(690, Y + 50, 210, "host link")
        d.zchassis(770, Y + 40, 220, 240, cpu="Host CPU\n(norms, softmax,\nsampling)", engine="", engine_n=0, bus="host link")
        cx = 560
    Nc = d.circ(cx, Y + 240, 56, "Σ sel(x)·w", fill=YELLOW_N, fc="#000000", size=10)
    d.tl((80, Y + 200), None, Nc, "b", pts=[(80, Y + 292), (cx + 28, Y + 292)], color="#c8174e", sw=1.4)
    d.tl((182, Y + 182), None, Nc, "l", pts=[(182, Y + 268)], color=GREEN, sw=1.4)
    if host_side: d.barrow((cx + 58, Y + 268), (cx + 120, Y + 268), width=14, color=NAVY)
    else: d.barrow((cx + 58, Y + 250), (cx + 220, Y + 250), width=14, color=NAVY)


story(50, "(a) host side: the engine reads every planned byte across the link", ORANGE, True)
story(370, "(b) memory side (NM placement): the engine reads the DDR directly; only small vectors cross", TEAL_D, False)
# right column: verdict + RTL check
d.ob(1100, 50, 600, 620, "", fill="#ffffff", stroke=GREY)
d.zt(1110, 56, "What the study says (one DDR channel)", 14, w=580, bold=True, align="left")
cs = A["cases"]["real_L0_qkv_N30"]
txt = (f"1. Crossover = the DDR's sustained rate: host side catches up only when the link ≥ ≈ 16 GB/s "
       f"(token model) / ≥ 56 B/cycle = 14 GB/s (RTL bench, DDR model 13.5 GB/s).\n\n"
       f"2. Below it, memory side wins by link/DDR: at 4 GB/s {at('N3.0|512|0', 'MEM-B', 4):.1f} vs {at('N3.0|512|0', 'HOST', 4):.1f} tok/s "
       f"(ctx 512), {at('N3.0|4096|0', 'MEM-B', 4):.1f} vs {at('N3.0|4096|0', 'HOST', 4):.1f} (ctx 4096).\n\n"
       f"3. Link latency hurts only the host side: RTT 1 µs caps it at {at('N3.0|512|1000', 'HOST', 64):.1f} tok/s for any rate.\n\n"
       f"4. Attention must move with the engine: MEM-A (KV over the link) loses at ctx 4096 "
       f"({at('N3.0|4096|0', 'MEM-A', 4):.1f} tok/s at 4 GB/s).\n\n"
       f"5. RTL check (Verilator, bs_core, {A['pass_']} / {A['jobs']} jobs bit-exact): L0 qkv at 8 B/cycle host side "
       f"{cs['host']['8|0'] / cs['local_cyc']:.2f}× the cycles, memory side {cs['mem']['8|0'] / cs['local_cyc']:.2f}×.\n\n"
       f"→ With one channel the gain is only a link effect. A real near-memory speed-up needs several units, one per rank / DIMM (NM2).")
d.zt(1110, 86, txt, 12, w=580, align="left", h=360)
d.ob(20, 690, 1680, 530, "", fill="#ffffff", stroke=GREY)
d.image(60, 700, 1600, 509, os.path.join(SIM, "R38_2_token_placement.png"))
d.zt(20, 1218, "F1 rules: gradient tensor stacks with ∗ and =, teal chassis with orange engine cells, memory-wall column, red/green routing to the yellow lane circle, navy fat arrows; embedded R38.2 [sim].", 10, w=1680, align="left", color=GREY)
d.save(os.path.join(OUT, "R38_1_Placement_Storyboard_F1.drawio")); print("ok")
