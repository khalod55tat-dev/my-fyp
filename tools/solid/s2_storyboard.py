"""S2 - data movement storyboard (Zafri Fig 2.3 type): dense INT4 streaming vs BitSieve, one input group of one token."""
from s_common import *
import numpy as np
d = Z("S2_Data_Movement_Storyboard", 1600, 940)
rng = np.random.default_rng(5)
need = np.zeros(16, int); need[rng.choice(16, 8, replace=False)] = 1; hi = np.zeros(16, int); hi[np.where(need)[0][:2]] = 1
def num(x, y, k, fill=BLACK):
    d.circ(x, y, 30, str(k), fill=fill, size=14)
def row(y, bitsieve):
    # DRAM with weight planes: 16 columns x 8 plane-rows (4 tiles x {N0 pair, N1 pair})
    d.zb(40, y + 20, 330, 250, "", fill="#f4ecef", stroke=MAROON, extra="strokeWidth=2;")
    d.zt(50, y + 26, "DDR3 · weight planes of one input group", 12, w=310, color=MAROON, bold=True)
    for t in range(4):
        for j in range(16):
            for p in range(2):
                yy = y + 56 + t * 52 + p * 22
                if not bitsieve:
                    f = MAROON if p == 0 else "#efe3e8"
                else:
                    f = (MAROON if need[j] else "#efe3e8") if p == 0 else ("#a0526e" if hi[j] else "#efe3e8")
                d.zb(52 + j * 19, yy, 16, 19, "", fill=f)
        d.zt(355, y + 60 + t * 52, f"τ{t}", 10, w=22, color=GREY)
    # bus
    d.zb(390, y + 120, 300, 50, "", fill="#f2f2f2")
    w = 30 if not bitsieve else 16
    d.barrow((395, y + 145), (685, y + 145), width=w)
    d.zt(395, y + 172, ("all N0 planes: 100 % of INT4 bytes" if not bitsieve else "only planned planes: B/4 of INT4 bytes"), 12, w=300, bold=True,
         color=(BLACK if not bitsieve else ORANGE))
    d.zt(450, y + 92, "DDR3 ×16 · 1.6 GB/s", 12, w=240, color=GREY)
    # engine
    eng = d.zb(705, y + 40, 330, 210, "", fill=("#e8f3f8" if not bitsieve else "#fde7e1"), stroke=(TEAL if not bitsieve else ORANGE), extra="strokeWidth=2;")
    d.zt(715, y + 46, ("Dense INT4 GEMV engine (baseline)" if not bitsieve else "BitSieve engine"), 13, w=310, bold=True, color=(TEAL_D if not bitsieve else ORANGE))
    if bitsieve:
        d.zb(720, y + 78, 140, 64, "front-end\ntiers + plan", fill=ORANGE, size=12)
        d.zb(880, y + 78, 140, 64, "Plan RAM\nreplay × tiles", fill=TEAL_D, size=12)
        d.zb(720, y + 160, 300, 70, "64 lanes · select-shift-add\n→ 4-DSP scale", fill=CRIMSON, size=12)
    else:
        d.zb(720, y + 78, 300, 64, "dequantise every weight\n(or bit-serial / LUT PE)", fill=TEAL, size=12)
        d.zb(720, y + 160, 300, 70, "MAC array → y", fill=TEAL_D, size=12)
    # scratchpad + VU
    d.zb(1060, y + 40, 160, 90, "Scratchpad\nx · y", fill=TEAL_D, size=13)
    d.zb(1060, y + 160, 160, 90, "VU / CPU\nnorm · attention", fill=TEAL, size=13)
    d.zline((1060, y + 70), None, (1037, y + 70), None, sw=2.5)
    d.zline((1037, y + 110), None, (1060, y + 110), None, sw=2.5, color=TEAL_D)
    d.zline((1140, y + 160), None, (1140, y + 132), None, sw=2.5)
    # steps
    if not bitsieve:
        st = ["VU writes x to the scratchpad", "engine streams every weight plane of every tile", "MACs on all columns, even when x_j ≈ 0", "y back to the scratchpad; VU continues"]
        pos = [(1205, y + 25), (405, y + 88), (690, y + 160), (1035, y + 90)]
    else:
        st = ["VU writes x to the scratchpad", "front-end reads x once: |x| histogram → exact budget → tier per column",
              "planner writes the burst list once (Plan RAM)", "AGU replays the same list for every tile τ", "only planned plane chunks cross the bus",
              "lanes select-shift-add; DSPs apply group scales", "y back to the scratchpad; VU continues"]
        pos = [(1205, y + 25), (705, y + 60), (1022, y + 62), (1022, y + 122), (405, y + 88), (690, y + 200), (1205, y + 125)]
    for k, (p, s) in enumerate(zip(pos, st)):
        num(p[0], p[1], k + 1, fill=(BLACK if not bitsieve else ORANGE))
        d.zt(1245, y + 30 + k * 32, f"{k + 1}  {s}", 12, w=340, align="left", h=30)
d.zpanel(20, 60, 1560, 300, "(a) Dense INT4 streaming: every byte crosses the memory wall", tsize=15)
row(60, False)
d.zpanel(20, 410, 1560, 300, "(b) BitSieve: the activation decides, once per token, which bit-planes cross", tsize=15, color=ORANGE)
row(410, True)
# (c) bytes per token
d.zpanel(20, 760, 1560, 160, "(c) Weight bytes per token, Qwen3-0.6B transformer layers (scales included; LM head excluded)  [est]", tsize=15)
bars = [("dense INT4 (4.0 b/w)", 223.6, TEAL), ("BitSieve B = 3", 168.6, ORANGE_L), ("BitSieve B = 2", 113.5, ORANGE)]
for k, (lab, mb, f) in enumerate(bars):
    d.zt(30, 785 + k * 42, lab, 13, w=200, align="right")
    d.zb(245, 785 + k * 42, mb * 5.0, 32, f"{mb:.1f} MB", fill=f, size=12, fc=("#ffffff" if f != ORANGE_L else "#000000"))
d.zt(1390, 790, "time ∝ bytes on DDR3 ×16\n(Run 3, [sim]): B = 2 → 2.00×", 12, w=180, h=60)
d.save(OUT + "S2_Data_Movement_Storyboard.drawio"); print("ok")
