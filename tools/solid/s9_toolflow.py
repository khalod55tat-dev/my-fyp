"""S9 - end-to-end flow: offline model converter + allocator -> DRAM image -> RTL/FPGA -> measurements; golden model drives verification; ASIC branch."""
from s_common import *
d = Z("S9_Toolflow_and_Method", 1600, 960)
# phase panels
d.zpanel(20, 60, 500, 860, "Phase 1 · Model side (Python, offline)", color=MAROON, tsize=16)
d.zpanel(560, 60, 500, 860, "Phase 2 · Hardware (SystemVerilog → FPGA)", color=TEAL_D, tsize=16)
d.zpanel(1100, 60, 480, 860, "Phase 3 · Evaluation and ASIC", color=BLACK, tsize=16)
M = MAROON
a1 = d.zb(50, 90, 440, 60, "HF checkpoint (safetensors): Qwen3-0.6B · SmolLM2 · GPT-2\nvia GitHub release assets (INPUTS.md)", fill="#4a0b22", size=12)
a2 = d.zb(50, 180, 440, 64, "Quantise: INT4 sign-magnitude t (P0, P1) + residual r (R0, R1)\nG = 128 · 8-bit scales + FP16 super-scale per row", fill=M, size=12)
a3 = d.zb(50, 274, 440, 64, "Probe sensitivities (golden model, calibration text)\nper input group × mode × budget → ΔKL", fill=M, size=12)
a4 = d.zb(50, 368, 440, 64, "Allocator: exact multiple-choice knapsack\nunder byte budget B (+ footprint cap for 512 MB)", fill=ORANGE, size=12)
a5 = d.diamond(130, 460, 280, 90, "joint run:\nKL / PPL ok?", size=13)
a6 = d.zb(50, 580, 440, 64, "Packer: N0 / N1 / SC regions, stacked input groups,\n256-B chunks (rows 64b … 64b+63 per beat)", fill=M, size=12)
a7 = d.zb(50, 674, 440, 56, "Descriptor table (32 B each) + DRAM image (.bin)", fill="#4a0b22", size=12)
a8 = d.zb(50, 760, 440, 64, "Golden model (bitsieve_model.py): bit-exact per block\n→ test vectors (x, tiers, plan, beats, y)", fill=CRIMSON, size=12)
for p, q in ((a1, a2), (a2, a3), (a3, a4), (a4, a5), (a6, a7)):
    d.zline(p, "b", q, "t", sw=2)
d.zline(a5, "b", a6, "t", sw=2, label="yes")
d.zline(a5, "l", a4, "l", pts=[(36, 505), (36, 400)], sw=1.5, label="no: revise")
d.zline(a7, "b", a8, "t", sw=2)
# hardware column
b1 = d.zb(590, 90, 440, 64, "Specs frozen: A3 spec + solid figures S1–S9\nparameters T, C, L, G, widths, descriptor, CSRs", fill=BLACK, size=12)
b2 = d.zb(590, 184, 440, 76, "RTL (SV, parameterised): front-end · planner/coalescer · AGU\nrouter · lanes · scale · FSM · PCPI unit · monitor\n+ VU (Phase-1: firmware) · SoC integration", fill=ORANGE, size=12)
b3 = d.zb(590, 290, 440, 64, "Block testbenches (VCS): self-checking vs golden vectors\nSVA on AXI / PCPI · coverage (UVM if time allows)", fill=CRIMSON, size=12)
b4 = d.zb(590, 384, 440, 64, "Vivado: MIG DDR3 + PicoRV32 + engine on XC7A35T\nfit · timing @ 100 MHz", fill=TEAL, size=12)
b5 = d.zb(590, 478, 440, 64, "Week-6 board tests: STREAM bandwidth, t_issue → Θ,\nMIG address map, dense INT4 baseline", fill=TEAL, size=12)
b6 = d.zb(590, 572, 440, 64, "Firmware (RISC-V GCC): load image over UART,\nbuild descriptors, decode loop (S8d)", fill=TEAL_D, size=12)
b7 = d.zb(590, 666, 440, 64, "Run on the A7-Lite: tokens out over UART,\ncounters via bs.stat (S8e)", fill=TEAL, size=12)
for p, q in ((b1, b2), (b2, b3), (b3, b4), (b4, b5), (b5, b6), (b6, b7)):
    d.zline(p, "b", q, "t", sw=2)
d.barrow((490, 702), (590, 698), width=16)
d.zt(492, 636, "DRAM image\n+ descriptors", 11, w=96, h=30)
d.barrow((490, 792), (575, 792), width=12, pts=[(575, 792)])
d.zline((575, 792), None, b3, "l", pts=[(575, 322)], sw=2, label="test vectors")
# evaluation column
c1 = d.zb(1130, 90, 420, 76, "Accuracy (software, real weights): KL / top-1 / PPL\non WikiText-2 vs dense INT4 · TEAL · GRINQH · SpAx\nat equal average bytes", fill=M, size=12)
c2 = d.zb(1130, 196, 420, 76, "DRAM (simulated): Ramulator 2.1 with real burst plans\n(Run 3) → time vs bytes, Θ rule, address map", fill=TEAL_D, size=12)
c3 = d.zb(1130, 302, 420, 76, "FPGA (measured): tok/s, achieved / useful BW, UBR,\nfront-end share, stalls · board energy / token", fill=TEAL, size=12)
c4 = d.zb(1130, 408, 420, 64, "Performance model calibrated on the board\n→ project to KV260 and to 1–8 B models", fill=BLACK, size=12)
c5 = d.zb(1130, 502, 420, 92, "ASIC (Synopsys): DC → ICC2 → PrimeTime\nengine + PicoRV32, SRAM macros or flops\narea · power · timing · GDSII (no tape-out)", fill="#3d3d3d", size=12)
c6 = d.zb(1130, 624, 420, 64, "Thesis (UTM, 5 chapters) + paper:\nC1–C5 with labelled [meas] / [sim] / [est] numbers", fill=ORANGE, size=12)
for p, q in ((c1, c2), (c2, c3), (c3, c4), (c4, c5), (c5, c6)):
    d.zline(p, "b", q, "t", sw=2)
d.barrow((1030, 698), (1128, 340), width=14, pts=[(1080, 698), (1080, 340)])
d.zline(b2, "r", c5, "l", pts=[(1060, 222), (1060, 548)], sw=1.5, dashed=True, label="same RTL")
d.zb(1130, 730, 420, 160, "", fill="#f2f2f2")
d.zt(1145, 738, "Method notes (Zafri-style)", 13, w=390, align="left", bold=True)
for k, t in enumerate(["▪ every number labelled measured / simulated / estimated", "▪ same platform, clock and models for every baseline",
                       "▪ dense baseline uses its best MIG address map (Run 3)", "▪ daily research runs feed the backlog until RTL starts"]):
    d.zt(1145, 768 + k * 28, t, 12, w=400, align="left")
d.zt(20, 930, "Figure S9. From checkpoint to measured tokens: the allocator and packer produce the DRAM image and descriptors; "
     "the golden model produces the test vectors; the board counters and Ramulator close the loop.", 12, w=1560, align="left")
d.save(OUT + "S9_Toolflow_and_Method.drawio"); print("ok")
