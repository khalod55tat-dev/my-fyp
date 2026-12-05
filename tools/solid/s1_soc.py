"""S1 - BitSieve SoC: (a) chassis view, (b) SoC block diagram on the XC7A35T (A3 §3)."""
from s_common import *
d = Z("S1_BitSieve_SoC", 1600, 960)
# ---------------- (a) chassis ----------------
d.zpanel(20, 60, 380, 800, "(a) Where BitSieve sits", tsize=16)
m = d.chassis(60, 95, 300, 430, cpu="PicoRV32 RISC-V\n(control plane)", mem="DDR3 512 MB", storage="UART / host PC",
              bus="AXI4 interconnect", cache="Scratchpad 32 KB", engine_cells=5, engine_label="BitSieve", wall=True)
d.zt(40, 560, "Weights never leave DRAM in full. BitSieve sits on the DRAM → compute path and, "
     "per token, decides which bit-planes cross the memory wall.", 13, w=340, align="left", h=70)
d.zb(40, 645, 340, 195, "", fill="#f3f3f3")
facts = ["DDR3-800 ×16, MIG 4:1 → 128-bit beats", "1.6 GB/s peak; 96.3 % reachable [sim]",
         "One clock domain: ui_clk = 100 MHz", "64 lanes × 2-bit code = 1 beat / cycle",
         "Tile T = 1024 rows, chunk C = 256 B", "4 DSPs for scaling; no per-weight multiply"]
for k, f in enumerate(facts):
    d.zt(52, 655 + k * 30, "▪ " + f, 13, w=325, align="left")
# ---------------- (b) SoC ----------------
d.zpanel(430, 60, 1150, 800, "(b) SoC on the Artix-7 XC7A35T (A7-Lite)", tsize=16)
d.zpanel(450, 85, 1110, 560, "", color=TEAL_D, dash="4 3")
d.zt(1150, 88, "FPGA fabric · single clock ui_clk = 100 MHz", 13, w=400, align="right", color=TEAL_D)
CPU = d.zb(470, 120, 220, 90, "PicoRV32\nRV32IMC + PCPI", size=15, bold=True)
BR = d.zb(715, 120, 150, 90, "Boot / FW\nBRAM 64 KB", fill=TEAL_D, size=13)
UA = d.zb(890, 120, 110, 90, "UART", size=13)
GP = d.zb(1025, 120, 110, 90, "GPIO /\nLEDs", size=13)
PC = d.zb(1180, 120, 360, 90, "PCPI custom-0 decoder\nbs.cfg · bs.run · bs.wait · bs.stat", fill=BLACK, size=13)
d.zline(CPU, "t", PC, "t", pts=[(580, 108), (1250, 108)], sw=2, color=BLACK, label="pcpi_valid / insn / rs1 → rd, wait, ready", size=11)
BUS = d.pill(470, 245, 1070, 36, "AXI4 interconnect  ·  masters: CPU, engine, VU  →  slave: MIG  ·  AXI-Lite: UART, GPIO, CSRs", size=13)
for X, port in ((CPU, "b"), (BR, "b"), (UA, "b"), (GP, "b")):
    d.zline(X, port, (X.x + X.w / 2, 245), None, sw=2, arrow=False)
# left column: scratchpad + VU
SP = d.zb(470, 320, 190, 125, "Scratchpad\n32 KB, dual-port\nx (INT8) · y (INT32)", fill=TEAL_D, size=13)
VU = d.zb(470, 475, 190, 150, "Vector / SFU unit\n(enabler)\nRMSNorm · RoPE\nsoftmax · SiLU·mul\nattention over KV", size=12)
d.zline(SP, "b", VU, "t", sw=2, arrow=True)
d.zline(VU, "t1", SP, "b1", sw=2, arrow=True)
d.zline((565, 281), None, SP, "t", sw=2, arrow=True)
# engine
d.zpanel(690, 305, 620, 325, "", color=ORANGE, dash="", sw=3)
d.zt(700, 308, "BitSieve engine (this work)", 15, w=300, align="left", bold=True, color=ORANGE)
FE = d.zb(705, 340, 140, 85, "Front-end\n|x| → log-bin\nhist · scan · tiers", fill=ORANGE, size=12)
PL = d.zb(860, 340, 140, 85, "Planner +\ncoalescer\n→ Plan RAM", fill=ORANGE, size=12)
AG = d.zb(1015, 340, 140, 85, "Replay AGU\nper tile τ\n4 KB split", fill=ORANGE, size=12)
RT = d.zb(1170, 340, 125, 85, "Stream\nrouter\nSC | N0 | N1", fill=ORANGE, size=12)
OT = d.zb(705, 450, 140, 75, "Operand table\n{0, x, 2x, 3x}", fill=CRIMSON, size=12)
LN = d.zb(860, 450, 295, 75, "64 multiplier-free lanes\n4:1 select · ≪2 · ± · acc0/acc1 (ping-pong)", fill=CRIMSON, size=12)
SC = d.zb(1170, 450, 125, 75, "Scale stage\n4 × DSP48", fill=CRIMSON, size=12)
CS = d.zb(1010, 548, 285, 66, "Descriptor regs · CSRs · FSM\nmode · N_hi/d · N_any/d · Θ · bases", fill=BLACK, size=12)
MO = d.zb(705, 548, 290, 66, "Bandwidth monitor (8 × 64-bit)\nbeats · planned · promoted · stalls", fill=PURPLE, size=12)
for a, b in ((FE, PL), (PL, AG)):
    d.zline(a, "r", b, "l", sw=2)
d.zline(OT, "r", LN, "l", sw=2); d.zline(LN, "r", SC, "l", sw=2)
d.zline(RT, "b", SC, "t", sw=2, label="SC")
d.zline(RT, "b", LN, "t", pts=[(1215, 438), (1008, 438)], sw=2, label="N0 / N1")
d.zline(SP, "r", FE, "l", sw=2, label="x", pts=[(682, 382)])
d.zline(SC, "b", SP, "r1", pts=[(1232, 637), (674, 637), (674, 407)], sw=2, label="y (per tile)", color=TEAL_D)
d.zline((1327, 210), None, CS, "r", pts=[(1327, 581)], sw=1.5, dashed=True, color=BLACK)
# MIG
MIG = d.zb(1345, 320, 195, 305, "MIG 7-series\nDDR3 controller\n\n4:1, 128-bit UI\nui_clk 100 MHz\nrefresh, FR-FCFS\n\n← R data\n128 b / cycle", size=13)
d.zline((1420, 281), None, MIG, "t", sw=2)
d.barrow((1155, 382), (1170, 382), width=10)   # AGU -> router hint
d.zline(AG, "t", (1365, 320), None, sw=1.5, pts=[(1085, 298), (1365, 298)], label="AR (addr)")
d.barrow((1345, 383), (1298, 383), "", width=16)

# DDR3 off-chip
d.barrow((1440, 628), (1440, 690), width=16)
d.zt(1455, 645, "DDR3 ×16\n800 MT/s", 12, w=90, align="left", h=34)
d.zpanel(450, 690, 1110, 150, "", color=MAROON, dash="", sw=2.5)
d.zt(460, 694, "Off-chip DDR3 512 MB (MT41K256M16), 0x8000_0000 – 0x9FFF_FFFF", 14, w=600, align="left", bold=True, color=MAROON)
regs = [("Descriptors\n32 B each", 80, "#4a0b22"), ("N0 planes\nP0 P1 per column", 250, MAROON), ("N1 planes\nR0 R1 (M1 only)", 170, "#8e2a4f"),
        ("Scales\n8-b + FP16", 100, "#a0526e"), ("Embedding / LM head\n(tied, ≥ 8-bit)", 190, "#7a3b55"), ("KV cache\nINT8", 120, "#5b2a40"),
        ("FW data\nlogits", 100, "#3c1426")]
x = 470
for lab, w, f in regs:
    d.zb(x, 728, w - 6, 92, lab, fill=f, size=12); x += w
# legend
legend(d, 40, 880, [(TEAL, "standard SoC IP / enabler"), (ORANGE, "BitSieve front-end & fetch (C1, C3, C4)"),
                    (CRIMSON, "BitSieve datapath (C2, C5)"), (BLACK, "control"), (PURPLE, "counters"), (MAROON, "data in DRAM")])
d.zt(40, 912, "Figure S1. BitSieve SoC. The engine is an AXI4 read master next to the MIG; the RISC-V core configures it through PCPI custom instructions and reads its counters.", 13, w=1500, align="left")
d.save(OUT + "S1_BitSieve_SoC.drawio"); print("ok")
