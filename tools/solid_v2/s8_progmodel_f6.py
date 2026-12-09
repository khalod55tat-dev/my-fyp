"""S8 v2 (Run 13): BitSieve programming model, KV260 build (A3 §7 after Runs 8-13), redrawn in reference format F6
(pastel control / front-end / execution / memory regions, rotated labels, dashed ellipses, stacked dashed copies,
orange trapezoid command queue, hollow block arrows, dash-dot blue separators with italic labels, legend, Calibri).
Content: (a) custom-0 PCPI instructions; (b) the 32-B descriptor with the Run-8/10/11/12 fields (w7 exact budgets,
topk_en/log2K, mode 2 = STREAM); (c) one decode step as the VU command list (Run 11) incl. the two-pass head and the
Run-13 sampler step; (d) monitor counters.
usage (repo root): python3 tools/solid_v2/s8_progmodel_f6.py -> diagrams/solid_v2/S8v2_ProgModel_KV260_F6.drawio"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "drawio"))
from zref import *
OUT = os.path.join(HERE, "..", "..", "diagrams", "solid_v2"); os.makedirs(OUT, exist_ok=True)
d = ZR("S8v2_ProgModel_KV260_F6", 1600, 1000)
S = dict(sans=True)
d.zt(20, 8, "BitSieve programming model, KV260 build: PCPI instructions, 32-B descriptor, VU command list (A3 §7)", 20, w=1300, align="left", bold=True)
# ---------------- (a) control: PicoRV32 + instructions ----------------
d.region(20, 60, 420, 330, "#eeeeee")
d.zt(30, 66, "(a) PicoRV32 (RV32IMC + PCPI), custom-0", 15, w=400, bold=True, align="left")
fx = [("funct7\n0000000", 80), ("rs2", 50), ("rs1", 50), ("funct3", 50), ("rd", 50), ("opcode\n0001011", 90)]
x = 32
for lab, w in fx:
    d.ob(x, 100, w, 40, lab, fill=(P_ORANGE_L if lab == "funct3" else "#ffffff"), **S, size=11); x += w + 4
for k, (f3, mn, sem) in enumerate((("000", "bs.cfg rs1", "load descriptor @ rs1 (32 B)"), ("001", "bs.run rd", "start front-end + replay; rd = job"),
                                   ("010", "bs.wait rd", "pcpi_wait until DONE; rd = status"), ("011", "bs.stat rd, rs1", "rd = counter[rs1] (64-bit)"))):
    y = 160 + k * 42
    d.ob(32, y, 44, 34, f3, fill=P_ORANGE_L, **S, size=12)
    d.ob(82, y, 110, 34, mn, fill="#ffffff", **S, size=12)
    d.ob(198, y, 230, 34, sem, fill="#ffffff", **S, size=11, align="left", extra="spacingLeft=6;")
d.zt(30, 336, "Run 11: the PicoRV32 writes one command list per layer;\nthe VU sequencer issues VU ops and bs descriptors in order.", 11, w=400, h=34, align="left")
# ---------------- (b) descriptor (memory region) ----------------
MX, MY = 20, 420
d.region(MX, MY, 420, 460, P_MEM)
d.zt(MX + 10, MY + 6, "(b) Descriptor, 32 B (one per input group)", 15, w=400, bold=True, align="left")
W = [("w0", "mode[1:0] · promo · Θ · irq · topk_en[25] · log2K[29:26]"), ("w1", "d_in · n_tiles   (STREAM: n_reads)"),
     ("w2", "N0_base   (STREAM: start, 256-B aligned)"), ("w3", "N1_base (0 = no N1)"), ("w4", "SC_base"),
     ("w5", "x_src · y_dst   (STREAM: VU consumer id)"), ("w6", "next descriptor (0 = end)"), ("w7", "N_hi[12:0] · N_any[28:16] · tag")]
for k in range(2, 0, -1):
    d.ob(MX + 60 + k * 7, MY + 44 + k * 7, 340, 8 * 36, "", fill=P_MEM, dashed=True, **S)
for k, (w, txt) in enumerate(W):
    y = MY + 44 + k * 36
    d.ob(MX + 15, y, 40, 32, w, fill="#ffffff", **S, size=12)
    hl = w in ("w0", "w7")
    d.ob(MX + 60, y, 340, 32, txt, fill=(P_ORANGE_L if hl else "#ffffff"), **S, size=11, align="left", extra="spacingLeft=6;")
d.zt(MX + 15, MY + 345, "modes: 0 M0 {4,skip} · 1 M1 nested {8,4,skip} ·\n2 STREAM (Run 11; KV / head rows → VU) · 3 M3 dense", 11, w=400, h=34, align="left")
d.zt(MX + 15, MY + 385, "Run 8: exact budgets in w7 · Run 10: topk_en for the LM head ·\nRun 12: STREAM fields · bases = offsets into the PS-reserved region", 11, w=400, h=40, align="left", color=GREY)
# ---------------- (c) command list (front-end pink = issue, yellow = execute) ----------------
CX, CY = 470, 60
d.region(CX, CY, 640, 820, P_FRONT)
d.zt(CX + 10, CY + 6, "(c) One decode step = VU command list (A3 §7.4)", 15, w=600, bold=True, align="left")
Q = d.trap(CX + 20, CY + 40, 200, 56, "VU command queue", fill=P_ORANGE)
d.hollow((CX + 120, CY + 98), (CX + 120, CY + 126), width=16)
steps = [("VU", "RMSNorm h → x (INT8, s_x); quantise pass fills the histogram"), ("bs", "qkv  (M1 N3.0, 4 tiles)"),
         ("VU", "q/k norms · RoPE · KV append (HPC0 write)"), ("bs", "STREAM K → VU: QKᵀ, online softmax (256-pos blocks)"),
         ("bs", "STREAM V → VU: AV · normalise"), ("bs", "o  (1 tile) → VU: residual + RMSNorm"),
         ("bs", "gate;up  (6 tiles) → VU: SiLU · mul"), ("bs", "down  (1 tile) → VU: residual add")]
for k, (who, txt) in enumerate(steps):
    y = CY + 130 + k * 50
    d.ob(CX + 20, y, 46, 38, who, fill=(P_EXEC if who == "bs" else P_MEM), **S, size=13, bold=True)
    d.ob(CX + 72, y, 460, 38, txt, fill="#ffffff", **S, size=12, align="left", extra="spacingLeft=6;")
    if k: d.tl((CX + 300, y - 12), None, (CX + 300, y), None, sw=1)
d.dellipse(CX + 545, CY + 130, 80, 390, "× 28 layers", dashed="4 3", horizontal=False, size=14)
d.separator(CX + 10, CY + 535, CY + 535) if False else None
d.tl((CX + 10, CY + 540), None, (CX + 630, CY + 540), None, color=P_BLUE_LINE, sw=1.5, arrow=False, dashed=True)
d.itlabel(CX + 360, CY + 518, 270, "per layer ↑   per token ↓", size=13)
head = [("VU", "final RMSNorm → x"), ("bs", "LM head pass 1: N3.0 screen, 149 tiles, topk_en, K = 128"),
        ("bs", "STREAM 128 head rows (row-major INT8 copy) → VU"), ("VU", "pass 2: 128 × 1024 MAC → refined logits"),
        ("VU", "sample over the K refined logits (Run 13: top-k / top-p,\nor argmax(z/T + g) with Gumbel noise added before the tracker)")]
for k, (who, txt) in enumerate(head):
    y = CY + 556 + k * 50 if k < 4 else CY + 556 + 4 * 50
    hgt = 38 if k < 4 else 50
    d.ob(CX + 20, y, 46, hgt, who, fill=(P_EXEC if who == "bs" else P_MEM), **S, size=13, bold=True)
    d.ob(CX + 72, y, 540, hgt, txt, fill=(P_ORANGE_L if k == 4 else "#ffffff"), **S, size=12, align="left", extra="spacingLeft=6;")
    if k: d.tl((CX + 300, y - 12), None, (CX + 300, y), None, sw=1)
# ---------------- engine + VU (execution) ----------------
EX, EY = 1140, 60
d.region(EX, EY, 230, 520, P_EXEC)
d.zt(EX + 10, EY + 6, "Executes", 15, w=200, bold=True, align="left")
for k in range(3, 0, -1):
    d.ob(EX + 20 + k * 7, EY + 40 + k * 7, 80, 300, "", fill=P_EXEC, dashed=True, **S)
d.vbox(EX + 20, EY + 40, 80, 300, "BitSieve slice ×4  (HP0–3)", fill=P_EXEC, size=13)
d.vbox(EX + 130, EY + 40, 80, 300, "VU: 16 lanes + 128 MAC", fill="#ffffff", size=13)
d.ob(EX + 20, EY + 380, 190, 50, "top-K tracker\n(min-heap, FIFO 8)", fill=P_ORANGE_L, **S, size=12)
d.ob(EX + 20, EY + 440, 190, 60, "64 KB scratchpad\nh · x · y · softmax blocks", fill=P_MEM, **S, size=12)
d.hollow((CX + 642, CY + 300), (EX - 2, CY + 300), width=20)
d.hollow((EX + 115, EY + 522), (EX + 115, 640), width=20)
# DDR
DD = d.dellipse(EX, 650, 230, 110, "DDR4-2400 ×64 (PS)\nN0 · N1 · SC · KV cache\nhead row copy · descriptors", dashed="1 0", sw=2, fill="#ffffff", size=12)
d.hollow((442, 650), (CX - 2, 650), width=18)
d.zt(20, 890, "", 1)
# ---------------- (d) counters + legend ----------------
d.legend6(1400, 60, [("#eeeeee", "Control\n(RISC-V)"), (P_FRONT, "Command\nissue"), (P_EXEC, "Execution\n(engine, VU)"), (P_MEM, "Memory\n(DDR, desc.)")],
          w=180, h=56, gap=12, size=15)
d.ob(1400, 345, 180, 200, "(d) bs.stat counters\n0 CYC_BUSY\n1 CYC_FRONT\n2 BEATS_TOTAL\n3 BEATS_PLANNED\n4 BEATS_PROMO\n5 AXI_TXN\n6 STALL_DRAM\n7 STALL_SCALE\n8 SLICE_IDLE", fill="#ffffff", **S, size=11)
d.zt(1400, 555, "achieved BW = 16·BEATS_TOTAL / t\nuseful BW = 16·(PLANNED+PROMO) / t", 11, w=190, h=40, align="left")
d.zt(20, 900, "Figure S8 v2 (format F6). Programming model of the KV260 build: four custom-0 PCPI instructions, one 32-B descriptor per input group "
     "(exact budgets in w7, topk_en for the LM head, mode 2 = STREAM for KV and head rows), and the per-layer VU command list that "
     "sequences VU ops and engine descriptors; after 28 layers the two-pass head and the sampler run (Run 13 adds the Gumbel option).", 12, w=1560, align="left", h=50)
d.save(os.path.join(OUT, "S8v2_ProgModel_KV260_F6.drawio")); print("ok")
