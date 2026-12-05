"""S8 - RISC-V control and programming model: (a) custom-0 encoding, (b) PCPI handshake, (c) descriptor, (d) firmware per layer, (e) counters."""
from s_common import *
d = Z("S8_RISCV_Programming_Model", 1600, 1040)
# ---------------- (a) encoding ----------------
d.zpanel(20, 60, 760, 300, "(a) Custom-0 instructions (R-type, opcode 0001011)", tsize=15)
fields = [("funct7\n0000000", 7, BLACK), ("rs2", 5, TEAL_D), ("rs1", 5, TEAL_D), ("funct3", 3, ORANGE), ("rd", 5, TEAL_D), ("opcode\n0001011", 7, BLACK)]
x = 40
for lab, n, f in fields:
    w = n * 22; d.zb(x, 95, w - 3, 50, lab, fill=f, size=12); x += w
for pos, t in ((40, "31"), (40 + 7 * 22, "24"), (40 + 12 * 22, "19"), (40 + 17 * 22, "14"), (40 + 20 * 22, "11"), (40 + 25 * 22, "6"), (40 + 32 * 22 - 18, "0")):
    d.zt(pos, 147, t, 10, w=20, color=GREY)
ins = [("000", "bs.cfg rs1", "load descriptor @ rs1 (engine fetches 32 B)"), ("001", "bs.run rd", "start front-end + replay; rd = job id"),
       ("010", "bs.wait rd", "hold CPU (pcpi_wait) until DONE; rd = status"), ("011", "bs.stat rd, rs1", "rd = counter[rs1] (low 32 b; rs1+8 = high)")]
for i, (f3, mn, sem) in enumerate(ins):
    d.zb(40, 180 + i * 42, 70, 36, f3, fill=ORANGE, size=12)
    d.zb(115, 180 + i * 42, 160, 36, mn, fill=BLACK, size=12)
    d.zb(280, 180 + i * 42, 480, 36, sem, fill="#f2f2f2", fc="#000000", size=12)
# ---------------- (b) handshake ----------------
d.zpanel(820, 60, 760, 300, "(b) PCPI handshake: bs.run returns at once, bs.wait blocks", tsize=15)
sig = ["pcpi_valid", "pcpi_insn", "pcpi_wait", "pcpi_ready", "engine busy"]
x0, y0, u = 950, 95, 24
for i, s in enumerate(sig):
    d.zt(830, y0 + i * 44 + 4, s, 12, w=115, align="right")
def hi(r, t0, t1, f=TEAL, lab=""):
    d.zb(x0 + t0 * u, y0 + r * 44, (t1 - t0) * u, 26, lab, fill=f, size=10)
def lo(r, t0, t1):
    d.zb(x0 + t0 * u, y0 + r * 44 + 22, (t1 - t0) * u, 4, "", fill=BLACK)
for r in range(5): lo(r, 0, 25)
hi(0, 1, 3); hi(1, 1, 3, BLACK, "bs.run"); hi(3, 2, 3, ORANGE)
hi(0, 6, 24); hi(1, 6, 24, BLACK, "bs.wait"); hi(2, 7, 23, ORANGE, "CPU stalled (or polls bs.stat instead)"); hi(3, 23, 24, ORANGE)
hi(4, 3, 23, CRIMSON, "front-end · replay · drain")
d.zt(x0, y0 + 5 * 44 - 4, "cycles →   (VU work can be issued between bs.run and bs.wait)", 11, w=560, align="left")
# ---------------- (c) descriptor ----------------
d.zpanel(20, 410, 760, 300, "(c) Descriptor, 32 B (one per input group; chained by 'next')", tsize=15)
words = [("w0", [("mode", 2, ORANGE), ("P", 1, ORANGE), ("Θ", 3, ORANGE), ("rsv", 2, GREY), ("frac_hi", 8, CRIMSON), ("frac_any", 8, CRIMSON), ("irq", 1, BLACK), ("rsv", 7, GREY)]),
         ("w1", [("d_in", 16, TEAL_D), ("n_tiles", 16, TEAL_D)]), ("w2", [("N0_base", 32, MAROON)]), ("w3", [("N1_base (0 = none)", 32, "#a0526e")]),
         ("w4", [("SC_base", 32, "#c47f99")]), ("w5", [("x_src (scratch word)", 16, TEAL), ("y_dst (scratch word)", 16, TEAL)]),
         ("w6", [("next descriptor (0 = end)", 32, BLACK)]), ("w7", [("tag / reserved", 32, GREY)])]
for i, (wn, fl) in enumerate(words):
    d.zt(30, 440 + i * 30, wn, 12, w=30)
    x = 64
    for lab, n, f in fl:
        w = n * 21.5; d.zb(x, 438 + i * 30, w - 2, 26, lab, fill=f, size=11); x += w
d.zt(64, 680, "bit 0 at the left · mode: 0 = M0 {4,skip}, 1 = M1 nested {8,4,skip}, 2 = M2 {4,2,skip}, 3 = M3 dense · P = PROMO_EN", 11, w=700, align="left")
# ---------------- (d) firmware ----------------
d.zpanel(820, 410, 760, 600, "(d) Firmware: one decode step, per layer", tsize=15)
steps = [("VU", "RMSNorm(h) → x (INT8, s_x)", TEAL), ("BS", "bs.cfg qkv · bs.run · bs.wait   (4 tiles)", ORANGE),
         ("VU", "RoPE(q, k) · append k, v to KV cache · attention → a", TEAL), ("BS", "bs.cfg o · run · wait   (1 tile)", ORANGE),
         ("VU", "h += o · RMSNorm → x2", TEAL), ("BS", "bs.cfg gate;up · run · wait   (6 tiles)", ORANGE),
         ("VU", "SiLU(g) · u → x3", TEAL), ("BS", "bs.cfg down · run · wait   (1 tile)", ORANGE), ("VU", "h += down", TEAL)]
for i, (who, t, f) in enumerate(steps):
    d.zb(840, 445 + i * 50, 60, 38, who, fill=(BLACK if who == "BS" else TEAL_D), size=12, bold=True)
    B = d.zb(910, 445 + i * 50, 520, 38, t, fill=f, size=12)
    if i < len(steps) - 1:
        d.zline((1170, 483 + i * 50), None, (1170, 495 + i * 50), None, sw=1.5)
d.box(1440, 445, 18, 438, "", "shape=partialRectangle;left=0;html=1;fillColor=none;strokeColor=#000000;strokeWidth=2;")
d.zt(1462, 640, "× 28\nlayers", 13, w=70, h=40, bold=True)
d.zb(910, 905, 520, 38, "final RMSNorm · bs LM head (149 tiles, M1 ≥ 8-bit) · argmax", fill=CRIMSON, size=12)
d.zt(840, 955, "4 descriptors per layer (qkv, o, gate;up, down) are built once at load time; per token the firmware only "
     "writes x and issues cfg / run / wait. Descriptor chaining can run qkv-style groups back to back.", 12, w=730, align="left", h=46)
# ---------------- (e) counters ----------------
d.zpanel(20, 760, 760, 250, "(e) Monitor counters → thesis metrics", tsize=15)
cnt = [("0 CYC_BUSY", "1 CYC_FRONT", "2 BEATS_TOTAL", "3 BEATS_PLANNED"), ("4 BEATS_PROMO", "5 AXI_TXN", "6 STALL_DRAM", "7 STALL_SCALE")]
for r, row in enumerate(cnt):
    for k, c in enumerate(row):
        d.zb(40 + k * 182, 790 + r * 42, 176, 36, c, fill=PURPLE, size=12)
mets = ["achieved BW = 16 B · BEATS_TOTAL / time", "useful BW = 16 B · (PLANNED + PROMO) / time", "UBR = useful / achieved (100 % by construction)",
        "front-end share = CYC_FRONT / CYC_BUSY · DRAM efficiency = BEATS_TOTAL / CYC_BUSY"]
for k, m in enumerate(mets):
    d.zt(40, 885 + k * 28, "▪ " + m, 12, w=720, align="left")
d.save(OUT + "S8_RISCV_Programming_Model.drawio"); print("ok")
