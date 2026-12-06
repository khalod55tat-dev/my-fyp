"""S1 v2 - BitSieve SoC on the KV260 (A3.1), redrawn in reference format F6 (CPU-microarchitecture, pastel).
Run 6, 2026-12-05.  usage: python3 tools/solid_v2/s1_soc_f6.py  -> diagrams/solid_v2/S1v2_SoC_KV260_F6.drawio"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "drawio"))
from zref import *
OUT = os.path.join(HERE, "..", "..", "diagrams", "solid_v2"); os.makedirs(OUT, exist_ok=True)
d = ZR("S1v2_SoC_KV260_F6", 1720, 1010)
def T(x, y, s, size=15, w=300, bold=True, color="#000000", align="left"):
    d.box(x, y, w, 24, s, "text;html=1;whiteSpace=wrap;align=" + align + ";verticalAlign=middle;strokeColor=none;fillColor=none;" + SANS +
          f"fontSize={size};fontColor={color};fontStyle={1 if bold else 0};")
# ---------------- control plane (pink) ----------------
d.region(20, 50, 430, 720, P_FRONT); T(32, 56, "Control plane (PL, pl_clk0 = 250 MHz)")
CPU = d.vbox(40, 95, 64, 300, "PicoRV32 · RV32IMC + PCPI", fill="#ffffff", size=15)
d.ob(120, 95, 150, 62, "Firmware BRAM\n64 KB", fill=P_FRONT, sans=True, size=13)
d.ob(282, 95, 150, 62, "CSRs + monitor\n9 × 64-bit counters", fill=P_FRONT, sans=True, size=13)
d.ob(120, 172, 312, 66, "PCPI custom-0 decoder\nbs.cfg · bs.run · bs.wait · bs.stat", fill="#ffffff", sans=True, size=13)
d.ob(120, 253, 150, 62, "PS ↔ PL mailbox\nstart · done · token", fill=P_FRONT, sans=True, size=13)
d.stack3d(282, 253, 150, 62, n=2, dx=5, dy=5, fill=P_FRONT, label="Scratchpad 32 KB\nx (INT8) · y (INT32)", back_dashed=True, sans=True, size=13)
d.stack3d(120, 340, 312, 80, n=3, dx=5, dy=5, fill="#ffffff", back_dashed=True, sans=True, size=13,
          label="Vector unit (VU): 64–128 INT8 MAC/cycle on DSP48E2\nRMSNorm · RoPE · softmax · SiLU·mul · attention")
d.dellipse(40, 455, 392, 120, "firmware, one decode step per layer:\nqkv → RoPE/KV/attention → o → gate;up → SiLU·mul → down\n(then final norm → LM head → argmax)", dashed="4 3", size=13)
RUN = d.ob(40, 610, 150, 44, "bs.run", sans=True, size=15)
WAIT = d.ob(40, 672, 150, 44, "bs.wait", sans=True, size=15, extra="shape=process;")
d.hollow((192, 632), (470, 632)); d.hollow((470, 694), (192, 694))
d.box(205, 604, 250, 22, "descriptor (32 B) → job", "text;html=1;align=left;strokeColor=none;fillColor=none;" + SANS + "fontSize=12;")
d.box(205, 716, 250, 22, "done / status (pcpi_wait)", "text;html=1;align=left;strokeColor=none;fillColor=none;" + SANS + "fontSize=12;")
# ---------------- BitSieve engine (yellow) ----------------
d.region(470, 50, 610, 720, P_EXEC); T(482, 56, "BitSieve engine (this work)")
labels = [("x load", False), ("Histogram\n4 col/cycle", True), ("Budget scan\n15 cycles", False), ("Tier map\n(pass 2)", False), ("Planner +\ncoalescer", False)]
for k, (t, dsh) in enumerate(labels):
    d.vbox(490 + k * 58, 95, 50, 240, t.replace("\n", " · "), fill=P_FRONT, dashed=dsh, size=13)
d.trap(790, 95, 270, 66, "Plan RAM 4096 × 32 b\n(group-ordered entries)", fill=P_ORANGE, size=13)
d.dellipse(790, 185, 270, 120, "dynamic group dispatch:\none scale group (SC + N0 + N1 runs)\n= one work unit → next free slice", dashed="4 3", size=12)
d.line((480, 368), (1070, 368), color=P_BLUE_LINE, dash="8 3 2 3", sw=1.5)
d.itlabel(490, 340, 300, "per token · once per input group", size=15)
d.itlabel(490, 374, 310, "per tile · replayed n_tiles times", size=15)
d.hollow((925, 308), (925, 420))
# 4 replay slices, stacked
d.stack3d(490, 440, 440, 240, n=4, dx=9, dy=9, fill="#ffffff", back_dashed=True, sans=True)
T(500, 446, "Replay slice  ×4  (S = 4)", size=14, w=300)
d.vbox(502, 478, 46, 190, "AGU · 4 KB split · ≥4 outst.", fill=P_MEM, size=12)
d.vbox(558, 478, 46, 190, "Stream router SC | N0 | N1", fill=P_ORANGE_L, size=12)
d.ob(614, 478, 120, 44, "Operand table\n{0, x, 2x, 3x}", fill="#ffffff", sans=True, size=12)
d.dellipse(614, 530, 120, 138, "64 lanes\nselect · ≪2 · ±\nacc0 / acc1\nping-pong", dashed="4 3", size=12)
d.stack3d(748, 486, 80, 60, n=3, dx=5, dy=5, fill="#f4b6a6", label="Lanes ×64", back_dashed=True, sans=True, size=12)
d.stack3d(748, 590, 80, 60, n=3, dx=5, dy=5, fill="#b5d99c", label="DSP ×4\nscale", back_dashed=True, sans=True, size=12)
d.vbox(842, 478, 76, 190, "partial y (1024 × 32 b)", fill=P_EXEC, size=12)
d.vbox(976, 440, 90, 240, "4-way reduce → y tile → scratchpad / DRAM", fill="#ffffff", size=13)
d.hollow((946, 560), (974, 560), width=14)
# ---------------- memory subsystem (blue) ----------------
d.region(1100, 50, 420, 720, P_MEM); T(1112, 56, "Memory subsystem (PS side)")
d.ob(1120, 95, 380, 74, "Cortex-A53 ×4 (PS): boot · copies the DRAM image\nSD/eMMC → reserved DDR region · UART console\n(no inference work)", fill="#ffffff", sans=True, size=12)
ports = ["S_AXI_HP0_FPD", "S_AXI_HP1_FPD", "S_AXI_HP2_FPD", "S_AXI_HP3_FPD", "HPC0 · VU / KV", "HPC1 · CPU data"]
for k, p in enumerate(ports):
    d.vbox(1120 + k * 64, 200, 54, 200, p, fill=(P_MEM if k < 4 else "#ffffff"), dashed=(k >= 4), size=12)
d.dellipse(1114, 192, 262, 216, "", dashed="2 3", sw=1.2)
d.box(1120, 410, 260, 22, "engine slices: 4 × 128 b × 250 MHz = 16 GB/s", "text;html=1;align=left;strokeColor=none;fillColor=none;" + SANS + "fontSize=12;fontStyle=2;")
d.ob(1120, 448, 380, 60, "PS DDR controller\nbank-group-interleaving address map (Run 3)", fill=P_MEM, sans=True, size=13)
DD = d.dellipse(1160, 545, 300, 120, "DDR4-2400 ×64\n4 GB · 19.2 GB/s peak\n(≈ 16.2 GB/s dense measured, Li et al.)", dashed="1 0", sw=2, fill="#ffffff", size=13)
d.tl((1310, 510), None, DD, "t", sw=3, both=True)
d.hollow((1080, 300), (1118, 300), width=18)
d.box(1078, 240, 60, 34, "AXI\nread", "text;html=1;align=center;strokeColor=none;fillColor=none;" + SANS + "fontSize=11;")
# ---------------- DRAM region map (bottom) ----------------
d.region(20, 790, 1500, 120, P_MEM)
T(32, 794, "BitSieve DDR region (PS-reserved, 4 KB-aligned regions; descriptor bases are 32-bit offsets from a 40-bit base CSR)", size=13, w=1100)
regs = [("Descriptors\n32 B each", 150), ("N0 planes P0 P1\nall modes", 230), ("N1 planes R0 R1\nnested matrices only", 230),
        ("Scales\n8-bit + FP16", 160), ("Embedding / LM head\nINT8, tied", 230), ("KV cache\nINT8", 170), ("Firmware data\nlogits", 170)]
x = 34
for lab, w in regs:
    d.stack3d(x, 830, w - 22, 60, n=2, dx=4, dy=4, fill="#ffffff", label=lab, back_dashed=True, sans=True, size=12); x += w + 2
# ---------------- legend ----------------
d.legend6(1545, 200, [(P_FRONT, "Control\nplane"), (P_EXEC, "Execution\nengine"), (P_MEM, "Memory\nsubsystem"), (P_ORANGE, "Plan queue")], w=150, h=54, gap=14, size=15)
d.box(1545, 480, 160, 150, "S1 v2 replaces S1 (A7-Lite, solid blocks). The A7-Lite build is the same with 1 slice, MIG DDR3 and ui_clk 100 MHz.",
      "text;html=1;whiteSpace=wrap;align=left;verticalAlign=top;strokeColor=none;fillColor=none;" + SANS + "fontSize=12;fontColor=#555555;")
d.box(20, 930, 1680, 50, "Figure S1 v2 (format F6). BitSieve SoC on the KV260 (A3.1): PicoRV32 control plane, shared per-token front-end, "
      "four replay slices on four AXI HP ports, PS-side DDR4. The PS only boots and loads the image; all inference control stays on the RISC-V.",
      "text;html=1;whiteSpace=wrap;align=left;verticalAlign=top;strokeColor=none;fillColor=none;fontFamily=Times New Roman;fontSize=15;")
d.save(os.path.join(OUT, "S1v2_SoC_KV260_F6.drawio")); print("ok")
