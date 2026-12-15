"""Figure R24.1 (format F6, CPU-microarchitecture style, pastel regions): RTL block 8 and the PL control subsystem
(rtl/bs_soc.sv, Run 24). Pink = PicoRV32 + firmware BRAM (control); yellow = bs_pcpi (custom-0 decoder, block 8);
blue = bs_core (blocks 1-7) with the 4 HP ports; white = scratchpad, 4 banks, with a worked bank-mapping example;
orange accent = what is new in Run 24. Embedded chart R24_2 (firmware timeline of one real layer + control cost) [sim].
usage (repo root): python3 tools/runs/r24_fig1.py -> diagrams/daily/R24_1_PCPI_Firmware_SoC_F6.drawio"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-15_run24_pcpi_firmware")
A = json.load(open(os.path.join(SIM, "analysis.json")))
r0 = A["L13"]["records"][0]
OUT = os.path.join(ROOT, "diagrams", "daily"); os.makedirs(OUT, exist_ok=True)
d = ZR("R24_1_PCPI_Firmware_SoC_F6", 1700, 1560)
d.zt(20, 6, "Run 24: RTL block 8 (bs_pcpi) — PicoRV32 firmware drives bs_core through custom-0 instructions (KV260 PL) — format F6", 20, w=1660, align="left", bold=True)
X, Y = 20, 60
# ---------------- CPU
d.region(X, Y, 470, 660, P_FRONT)
d.zt(X + 10, Y + 6, "PicoRV32 (RV32I + PCPI) + firmware", 15, w=450, align="left", bold=True)
d.stack3d(X + 20, Y + 50, 200, 110, n=2, dx=6, dy=6, fill="#ffffff", back_dashed=True, label="firmware BRAM\n64 KB @ 0x0000_0000\n(fw/main.c, 8.8 KB)", sans=True, size=11)
d.ob(X + 250, Y + 50, 190, 110, "PicoRV32 core\nRV32I, counters\nno MUL / DIV / IRQ", fill="#ffffff", sans=True, size=12)
d.tl((X + 220, Y + 105), None, (X + 250, Y + 105), None, sw=1.5, both=True)
steps = ["copy x, write descriptor(s)\n(VU's job in the real SoC)", "bs.cfg  0x1200_F000", "bs.run  → job id", "bs.wait → {JOBS, irq, err, done}",
         "bs.stat × 8 → mailbox record", "check word of y → mailbox"]
for k, s in enumerate(steps):
    d.ob(X + 20, Y + 190 + k * 62, 420, 52, f"{k + 1}. {s}", fill=(P_ORANGE_L if 1 <= k <= 4 else "#ffffff"), sans=True, size=11)
    if k < 5: d.tl((X + 230, Y + 242 + k * 62), None, (X + 230, Y + 252 + k * 62), None, sw=1.2)
d.zt(X + 20, Y + 570, "firmware per run: one mailbox record of 17 words\n(job id, status, counters, cycle stamps, y check)", 11, w=430, h=40, align="left", italic=True)
d.ob(X + 20, Y + 615, 200, 36, "mailbox 0x1000_0000 → PS", fill="#ffffff", sans=True, size=11)
# ---------------- PCPI
PX = X + 490
d.region(PX, Y, 380, 360, P_EXEC)
d.zt(PX + 10, Y + 6, "block 8: bs_pcpi.sv (A3 §7.2)", 15, w=360, align="left", bold=True)
d.trap(PX + 20, Y + 45, 340, 50, "decode: opcode 0001011, funct7 0, funct3 0–3", fill=P_ORANGE_L, size=12)
rows = [("000 bs.cfg rs1", "cmd_cfg, cmd_addr = rs1[15:2]"), ("001 bs.run rd", "cmd_run; rd = job id (busy → −1)"),
        ("010 bs.wait rd", "pcpi_wait until idle; rd = status"), ("011 bs.stat rd,rs1", "counter rs1[3:0], half rs1[4]")]
for k, (a, b) in enumerate(rows):
    d.ob(PX + 20, Y + 110 + k * 46, 150, 40, a, fill="#ffffff", sans=True, size=11)
    d.ob(PX + 175, Y + 110 + k * 46, 185, 40, b, fill="#ffffff", sans=True, size=10)
d.zt(PX + 20, Y + 300, f"answers in 2 cycles; bs.wait returns {r0['wait_extra']} cycles after the engine is idle [sim]\nYosys [est]: ≈ 100 LUT + 86 FF", 11, w=350, h=50, align="left", color=MAROON)
d.hollow((X + 440, Y + 105), (PX + 20, Y + 70))
# ---------------- scratchpad
SX = PX
d.region(SX, Y + 380, 380, 280, "#ffffff")
d.zt(SX + 10, Y + 386, "scratchpad 64 KB @ 0x1200_0000 (4 banks)", 14, w=360, align="left", bold=True)
for b in range(4):
    d.stack3d(SX + 20 + b * 88, Y + 425, 70, 80, n=2, dx=4, dy=4, fill=P_MEM, back_dashed=True, label=f"bank {b}\n2 048 × 64", sans=True, size=10)
d.ob(SX + 20, Y + 530, 340, 120, "64-b word q → bank q[5:4], index {q[12:6], q[3:0]}\nworked example: y rows r = 0x1013 + 16k (k = 0..3)\n→ banks 1, 2, 3, 0 (one write per bank per cycle)\nCPU waits (mem_ready low) while the engine owns\nthe scratchpad", fill=P_ORANGE_L, stroke=P_ORANGE, sw=2, sans=True, size=10)
# ---------------- bs_core
CX = PX + 400
d.region(CX, Y, 520, 660, P_MEM)
d.zt(CX + 10, Y + 6, "bs_core.sv (blocks 1–7, Runs 19–23)", 15, w=500, align="left", bold=True)
st = ["IDLE", "DESC", "START", "RUN", "FLUSH", "DONE"]
for k, s in enumerate(st):
    d.ob(CX + 20 + k * 80, Y + 45, 70, 50, s, fill="#ffffff", sans=True, size=11)
    if k < 5: d.tl((CX + 90 + k * 80, Y + 70), None, (CX + 100 + k * 80, Y + 70), None, sw=1.2)
d.tl((CX + 375, Y + 95), None, (CX + 135, Y + 95), None, pts=[(CX + 375, Y + 115), (CX + 135, Y + 115)], label="w6 ≠ 0: next descriptor (chain)", sw=1.2, size=10, sans=True, color=MAROON)
d.trap(CX + 20, Y + 150, 220, 56, "front-end\n(4 columns / cycle)", fill=P_ORANGE_L, size=11)
d.ob(CX + 260, Y + 150, 240, 56, "planner → Plan RAM\n4 128 × 32", fill="#ffffff", sans=True, size=11)
d.stack3d(CX + 20, Y + 240, 480, 120, n=4, dx=8, dy=8, fill="#ffffff", back_dashed=True, label="4 replay slices: AGU → HP port → lanes (64) → drain\n16 outstanding 256-B reads per port", sans=True, size=12)
d.ob(CX + 20, Y + 395, 480, 50, "reduce → y_int, 4 rows / cycle → scratchpad port B", fill="#ffffff", sans=True, size=11)
d.ob(CX + 20, Y + 465, 230, 70, "monitor counters 0–8, 11\n(64 b, read by bs.stat)", fill="#ffffff", sans=True, size=11)
d.ob(CX + 270, Y + 465, 230, 70, "HP0…HP3 → PS DDR4\n(randomised AXI BFM in sim)", fill="#ffffff", sans=True, size=11)
d.zt(CX + 20, Y + 555, f"layer 13 qkv [sim]: CYC_BUSY {r0['cyc_busy']}, BEATS {r0['beats']},\nutil {r0['util']:.3f}; control per run "
     f"{r0['control']} cycles ({100 * r0['control'] / r0['cyc_busy']:.2f} %)", 12, w=480, h=50, align="left", color=MAROON, bold=True)
d.hollow((PX + 360, Y + 160), (CX + 20, Y + 70))
d.hollow((CX + 20, Y + 420), (SX + 360, Y + 465))
for k, (f, t) in enumerate([(P_FRONT, "Control CPU"), (P_EXEC, "PCPI (new)"), (P_MEM, "Engine"), (P_ORANGE_L, "Run 24")]):
    d.ob(X + 520 + k * 170, Y + 700, 150, 34, t, fill=f, stroke="none", size=13, sans=True)
d.separator(PX - 10, Y + 10, Y + 660); d.separator(CX - 10, Y + 10, Y + 660)
d.itlabel(X + 140, Y + 665, 200, "per instruction"); d.itlabel(CX + 160, Y + 665, 200, "per descriptor / beat")
d.image(X, Y + 790, 1600, int(1600 * 5.2 / 14), os.path.join(SIM, "R24_2_firmware_timeline.png"))
d.zt(X, Y + 1400, "Figure R24.1 (format F6). The PL control subsystem of Run 24: the PicoRV32 runs firmware from a 64 KB BRAM and drives bs_core "
     "with four custom-0 instructions decoded by bs_pcpi (yellow); descriptors, x and y live in a 4-bank scratchpad (white) that the CPU "
     "can use only while the engine is idle; the engine (blue) is the Run 19–23 RTL. Chart: one real Qwen3-0.6B layer run by the "
     "firmware, and the control cost against the engine time [sim].", 12, w=1660, h=70, align="left")
d.save(os.path.join(OUT, "R24_1_PCPI_Firmware_SoC_F6.drawio")); print("ok")
