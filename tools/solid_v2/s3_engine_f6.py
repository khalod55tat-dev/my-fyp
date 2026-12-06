"""S3 v2 (Run 7): BitSieve engine microarchitecture, KV260 build (A3.1 §6), redrawn in reference format F6
(pastel front-end / execution / memory regions, rotated labels, dashed ellipses, stacked dashed slice copies,
orange trapezoid Plan RAM, hollow block arrows, dash-dot blue separators, legend on the right, Calibri)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, "..", "drawio"))
from zref import *
OUT = os.path.join(HERE, "..", "..", "diagrams", "solid_v2"); os.makedirs(OUT, exist_ok=True)
d = ZR("S3v2_Engine_KV260_F6", 1560, 900)
S = dict(sans=True)
d.zt(20, 8, "BitSieve engine, KV260 build: shared front-end + 4 replay slices (A3.1 §6)", 20, w=1100, align="left", bold=True)
# ---------------- control (PicoRV32) ----------------
d.region(20, 60, 250, 250, "#ffffff")
d.zt(30, 66, "PicoRV32 (PCPI)", 15, w=230, bold=True)
CF = d.ob(40, 100, 210, 34, "bs.cfg  → descriptor (32 B)", **S, size=13)
RU = d.ob(40, 144, 210, 34, "bs.run", **S, size=14)
WA = d.ob(40, 188, 210, 34, "bs.wait", **S, size=14, extra="shape=process;")
ST = d.ob(40, 232, 210, 34, "bs.stat ← 9 monitor counters", **S, size=13)
d.zt(30, 272, "w0 mode, frac_hi, frac_any · w1 d_in, n_tiles\nw2–w4 N0 / N1 / SC base offsets", 11, w=230, h=32)
# ---------------- front-end (per token, per input group) ----------------
FX, FY = 300, 60
d.region(FX, FY, 470, 560, P_FRONT)
d.ob(FX + 15, FY + 15, 150, 44, "x scratchpad\n(INT8, d_in ≤ 4096)", fill=P_FRONT, **S, size=12)
d.ob(FX + 180, FY + 15, 275, 44, "|x| → log-bin  (4 columns / cycle)", fill=P_FRONT, **S, size=13)
d.stack3d(FX + 20, FY + 90, 60, 220, n=4, dx=6, dy=6, fill=P_FRONT, back_dashed=True, sans=True)
d.vbox(FX + 20, FY + 90, 60, 220, "Histogram  15 bins ×4", fill=P_FRONT, size=13)
d.vbox(FX + 110, FY + 90, 60, 220, "Budget scan (15 cyc)", fill=P_FRONT, size=13)
d.vbox(FX + 190, FY + 90, 60, 220, "Tier encoder (pass 2)", fill=P_FRONT, size=13)
d.vbox(FX + 270, FY + 90, 60, 220, "Planner + coalescer", fill=P_FRONT, size=13)
d.dellipse(FX + 350, FY + 95, 105, 210, "admit\ncounters\nN_hi, N_any\n(b_hi, r_hi)", dashed="2 2", size=12)
PR = d.trap(FX + 150, FY + 345, 190, 64, "Plan RAM\n4096 × 32 b", fill=P_ORANGE)
d.dellipse(FX + 20, FY + 345, 120, 64, "Group\ndispatcher", dashed="2 2", size=13)
d.ob(FX + 20, FY + 440, 435, 100, "Plan entry {region, start_col, ncols, planes, group_end, last}\n"
     "per scale group g: SC burst (1 KB) → N0 runs → N1 runs (M1 only)\n"
     "pass 2 + plan overlap replay: replay starts after group 0", fill="#ffffff", **S, size=12, align="left", extra="spacingLeft=8;")
# ---------------- execution (per tile, 4 slices) ----------------
EX, EY = 800, 300
d.region(EX, EY, 520, 520, P_EXEC)
d.zt(EX + 10, EY + 6, "Replay slice s = 0 … 3  (one per HP port)", 14, w=400, align="left", bold=True)
for k in range(3, 0, -1):
    d.ob(EX + 20 + k * 9, EY + 40 + k * 9, 330, 380, "", fill=P_EXEC, dashed=True, sans=True)
d.ob(EX + 20, EY + 40, 330, 380, "", fill=P_EXEC, sans=True)
d.vbox(EX + 34, EY + 55, 46, 350, "Replay AGU  (base + τ·stride, 4 KB split)", fill="#ffffff", size=13)
d.vbox(EX + 90, EY + 55, 46, 350, "Stream router (in-order tags)", fill=P_ORANGE_L, size=13)
d.vbox(EX + 146, EY + 55, 40, 350, "Operand table {0, x, 2x, 3x}", fill="#ffffff", size=12)
d.dellipse(EX + 194, EY + 55, 48, 350, "64 lanes · 2-bit code → ±sel ≪2", dashed="4 3", horizontal=False, size=12)
d.stack3d(EX + 252, EY + 70, 80, 70, n=3, dx=5, dy=5, fill="#f4b6a6", label="acc0 / acc1\nping-pong\n20 b", back_dashed=True, sans=True, size=11)
d.stack3d(EX + 252, EY + 175, 80, 70, n=3, dx=5, dy=5, fill="#b5d99c", label="Scale\n4 × DSP48E2", back_dashed=True, sans=True, size=11)
d.stack3d(EX + 252, EY + 280, 80, 70, n=3, dx=5, dy=5, fill=P_MEM, label="Scale\nbuffer", back_dashed=True, sans=True, size=11)
RD = d.ob(EX + 380, EY + 120, 120, 90, "4-way\nreduce\n(1024 × 32 b)", fill="#ffffff", **S, size=13)
OB = d.ob(EX + 380, EY + 260, 120, 70, "y tile → scratch-\npad / DRAM", fill="#ffffff", **S, size=12)
d.hollow((EX + 352, EY + 165), (EX + 378, EY + 165), width=16)
d.hollow((EX + 440, EY + 212), (EX + 440, EY + 258), width=16)
d.zt(EX + 20, EY + 468, "1 beat (16 B) / cycle / slice · 4 × 16 B × 250 MHz = 16 GB/s\nstall if a group has < 256 beats (STALL_SCALE)", 12, w=480, h=34, align="left")
# ---------------- memory (PS DDR4) ----------------
MX, MY = 800, 60
d.region(MX, MY, 520, 210, P_MEM)
for k in range(4):
    d.ob(MX + 15 + k * 92, MY + 15, 82, 46, f"S_AXI_HP{k}\n128 b", fill=P_MEM, **S, size=12)
d.ob(MX + 385, MY + 15, 120, 46, "HPC0 / HPC1\nVU · CPU", fill="#ffffff", **S, size=12)
d.ob(MX + 15, MY + 80, 490, 46, "PS DDR4 controller (bank-group-interleaved map, 4 KB-aligned regions)", fill=P_MEM, **S, size=13)
d.ob(MX + 15, MY + 140, 160, 54, "N0 region\nP0, P1", fill="#ffffff", **S, size=12)
d.ob(MX + 180, MY + 140, 160, 54, "N1 region (M1)\nR0, R1", fill="#ffffff", **S, size=12)
d.ob(MX + 345, MY + 140, 160, 54, "Scales\n8 b + FP16 super", fill="#ffffff", **S, size=12)
DD = d.dellipse(1350, 90, 180, 90, "DDR4-2400 ×64\n4 GB · 19.2 GB/s", dashed="1 0", sw=2, fill="#ffffff", size=14)
d.tl((MX + 522, 135), None, DD, "l", sw=3, both=True)
d.hollow((EX + 60, EY - 2), (EX + 60, MY + 212), width=22)
# ---------------- connections from control and front-end ----------------
d.hollow((272, 161), (FX - 2, 161))
d.hollow((FX - 2, 205), (272, 205))
d.hollow((FX + 340, FY + 377), (EX - 2, FY + 377))
# separators and labels
d.separator(785, 60, 840)
d.itlabel(FX + 60, 630, 360, "per token × input group  (front-end, once)")
d.itlabel(EX + 60, 830, 420, "per row tile τ  (replayed; qkv 4, o 1, gate;up 6, down 1, LM head 149)")
d.legend6(1350, 330, [(P_FRONT, "Front-end"), (P_EXEC, "Execution\nengine ×4"), (P_MEM, "Memory\nsubsystem"), ("#eeeeee", "Control\n(RISC-V)")],
          w=180, h=56, gap=12, size=15)
d.ob(1350, 600, 180, 150, "Counters (bs.stat)\nCYC_BUSY · CYC_FRONT\nBEATS_TOTAL / PLANNED\nAXI_TXN · STALL_DRAM\nSTALL_SCALE · SLICE_IDLE", fill="#ffffff", **S, size=11)
d.zt(20, 860, "Figure S3 v2 (format F6). Engine for the KV260 (A3.1): one shared budget-exact front-end per token and input group, a group-ordered plan, "
     "and four replay slices that each take whole scale groups from the dispatcher; partial y vectors are reduced at tile end.", 12, w=1500, align="left", h=34)
d.save(os.path.join(OUT, "S3v2_Engine_KV260_F6.drawio")); print("ok")
