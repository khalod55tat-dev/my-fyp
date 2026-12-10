"""R15.1 (Run 15): the VU made bit-exact, reference format F6 (CPU-microarchitecture: pastel regions, rotated labels,
stacked dashed copies, orange accents, hollow arrows, Calibri). Pink = sequencing and storage (command queue, scratchpad,
ROMs, RoPE rows); yellow = datapath (16 fp32 element lanes RNE/FTZ, SFUs, lane-ordered reduce, INT8 quantiser,
128-MAC integer array, online-softmax state); blue = engine / DRAM interfaces. Embedded: R15_2 (KL of the VU variants).
Numbers: sim/2026-12-10_run15_vu_formats/{study_results,sfu_check,token_case}.json and sv/sv_results.txt [meas / sim]."""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-10_run15_vu_formats")
R = json.load(open(os.path.join(SIM, "study_results.json"))); SF = json.load(open(os.path.join(SIM, "sfu_check.json")))
T = json.load(open(os.path.join(SIM, "token_case.json")))
L = open(os.path.join(SIM, "sv", "sv_results.txt")).read().split("\n")
npass = sum(1 for l in L if l.startswith("tb_vu:") and l.endswith("PASS")); nfail = sum(1 for l in L if l.startswith("tb_vu:") and l.endswith("FAIL"))
def kl(v): return float(np.nanmean(np.concatenate([np.array(R[w][v]["kl"], float) for w in R])))
d = ZR("R15_1_VU_Bit_Exact_F6", 1600, 1180)
def zs(*a, **k):
    r = d.zt(*a, **k); c = list(d.cells[-1]); c[7] = c[7].replace(F, SANS); d.cells[-1] = tuple(c); return r
zs(20, 8, "Vector unit (VU) made bit-exact (A3 §7.5, Run 15): fp32 element lanes + 3 SFU ROMs + integer MAC array", 20, w=1560, align="left", bold=True)
# pink
d.region(20, 60, 330, 640, P_FRONT); zs(30, 66, "Sequencing and storage", 15, w=300, bold=True)
d.ob(40, 100, 290, 75, "VU command queue (Run 11)\none list per layer: VU ops + bs\ndescriptors, in order", fill="#ffffff", sans=True, size=12)
d.stack3d(40, 200, 290, 105, n=3, dx=6, dy=6, fill="#ffffff", back_dashed=True, sans=True,
          label="scratchpad 64 KB (fp32)\nh, x, q, k, v, attention out,\ngate;up, online-softmax\nstate per head {m, l, o[128]}")
d.ob(40, 330, 290, 95, "SFU ROMs (3 × 256 × 32 b = 3 KB)\nrcp: 1/(1 + (i+½)/256)\nrsqrt: 2 × 128 (exponent parity)\nexp2: 2^(k/256)", fill=P_ORANGE_L, sans=True, size=12)
d.ob(40, 440, 290, 75, "RoPE row per position (fp32 cos/sin,\n64 + 64 words = 512 B) read from DDR\nonce per token, shared by all layers", fill="#ffffff", sans=True, size=12)
d.ob(40, 530, 290, 150, "Number rules [spec]\n• fp32, RNE on every op, FTZ, no FMA\n• int→fp RNE; fp→int RNE + clip\n• sums: 16 lanes (l, l+16, …) then a\n  halving tree (8, 4, 2, 1)\n• KV scale stored FP16, s_x fp32",
     fill="#ffffff", sans=True, size=12, align="left", extra="spacingLeft=6;")
# yellow
d.region(380, 60, 820, 640, P_EXEC); zs(390, 66, "Datapath", 15, w=800, align="left", bold=True)
d.stack3d(400, 105, 70, 300, n=4, dx=5, dy=5, fill="#ffffff", back_dashed=True, label="")
d.vbox(400, 105, 70, 300, "E = 16 fp32 lanes\nfmul · fadd (RNE, FTZ)")
d.ob(500, 105, 200, 95, "SFU (1 per 16 lanes)\nrcp: ROM + 1 Newton\nrsqrt: ROM + 1 Newton\nexp2(t ≤ 0): ROM · (1 + d·ln2)", fill=P_ORANGE_L, sans=True, size=12)
d.ob(500, 215, 200, 85, "lane-ordered reduce\nΣ (RMSNorm, softmax l)\nmax (quantiser, softmax m)", fill="#ffffff", sans=True, size=12)
d.ob(500, 315, 200, 90, "q8 quantiser\ns = m·(1/127), k = rcp(m)·127\nq = clip(rne(v·k), ±127)\n(+ engine histogram)", fill="#ffffff", sans=True, size=12)
d.ob(730, 105, 220, 140, "element ops (per layer)\nfinal scale y = fp32(y_int)·\n   ((s_x·2⁻⁴)·S_i)\nRMSNorm (h·r)·γ, r = rsqrt(Σh²/d + ε)\nRoPE x1·c − x2·s, x2·c + x1·s\nSiLU·mul g·σ(g)·u, σ via exp2 + rcp\nresidual add", fill="#ffffff", sans=True, size=11, align="left", extra="spacingLeft=6;")
d.ob(730, 260, 220, 145, "attention, per head, blocks of 256\nsc = fp32(q·k)·s_k·(s_q·log2e/√128)\nm' = max, p = exp2(sc − m')\nl = l·α + Σp,  α = exp2(m − m')\nw = p·s_v → UINT8 per block\no = o·α + fp32(Σ w_q·v)·(w_max/255)\nout = o · rcp(l)", fill=P_ORANGE_L, sans=True, size=11, align="left", extra="spacingLeft=6;")
d.stack3d(980, 105, 200, 140, n=3, dx=6, dy=6, fill="#ffffff", back_dashed=True, sans=True,
          label="M = 128 integer MACs\n(DSP48E2)\nQK: INT8 × INT8\nAV: UINT8 × INT8\nint32 accumulate (exact)")
d.ob(980, 265, 200, 140, "KV append (Run 15 fix)\nk' = k·(1/c), q' = q·c\n(c per channel, calibrated)\nq8 per (pos, kv head)\n+ FP16 scale → HPC0", fill=P_ORANGE, sans=True, size=12)
d.dellipse(400, 425, 780, 60, "one pipeline: every op is a sequence of fp32 mul/add + SFU calls in a fixed order", dashed="4 3", size=13)
sp = SF["exp2_rom8_lin"]; rc = SF["rcp"]["e0"]; rs = SF["rsqrt"]["e0"]
d.ob(400, 505, 380, 175, f"SFU accuracy [meas, 2^22–2^24 inputs]\nrcp max rel {rc['max_rel']:.1e}, rsqrt {rs['max_rel']:.1e},\nexp2 {sp['max_rel']:.1e}, SiLU {SF['silu']['max_rel']:.1e}\n"
     f"(INT8 step at full scale: 3.9e-3)\nexp2 ROM 64 without the linear term:\n{SF['exp2_rom6']['max_rel']:.1e} (rejected)", fill="#ffffff", sans=True, size=12, align="left", extra="spacingLeft=6;")
TL = T[sorted(T, key=lambda k: T[k]["layer"])[0]]
eq = all(all(v.values()) for v in [t["decode_equals_teacher_forced"] for t in T.values()])
d.ob(800, 505, 380, 175, f"Token case (real Qwen3-0.6B, pos 299)\nlayers {', '.join(str(T[k]['layer']) for k in sorted(T, key=lambda k: T[k]['layer']))}: decode step = teacher-\nforced pass, bit for bit: {'yes' if eq else 'NO'}\n"
     f"engine beat-level replay = int64 GEMV\nIcarus tb_vu: {npass} PASS, {nfail} FAIL\n(every FAIL a planted fault)", fill=P_ORANGE_L, sans=True, size=12, align="left", extra="spacingLeft=6;")
for a, b in (((473, 150), (497, 150)), ((703, 150), (727, 175)), ((703, 360), (727, 330)), ((953, 175), (977, 175)), ((953, 330), (977, 330))):
    d.hollow(a, b, width=12)
# blue
d.region(1230, 60, 350, 640, P_MEM); zs(1240, 66, "Engine and DRAM interfaces", 15, w=330, bold=True)
d.ob(1250, 105, 310, 80, "engine → VU: y_int (36 b) per row\n+ S_i (FP16) per row; tile-streamed", fill="#ffffff", sans=True, size=12)
d.ob(1250, 200, 310, 80, "VU → engine: x INT8 (d_in ≤ 4096)\n+ histogram (hist_fused, Run 11)", fill="#ffffff", sans=True, size=12)
d.trap(1250, 300, 310, 60, "KV stream FIFO 64 B/cycle (4 HP ports)", fill=P_ORANGE, size=12)
d.ob(1250, 380, 310, 80, "HPC0: KV append writes, γ vectors,\nRoPE rows (small traffic)", fill="#ffffff", sans=True, size=12)
d.ob(1250, 480, 310, 200, "Rejected [meas]\n• INT8 K per (pos, head) alone:\n  VU-only KL 0.083 (outlier channels)\n• fp16 elements: overflow (NaN)\n• bf16 elements: KL +"
     f"{100 * (kl('G_bf16') / kl('B_spec') - 1):.0f} % vs fp32\n• exp2 ROM 64 without linear term\n• fp32 P·V (no gain, 128 fp MACs)", fill="#ffffff", sans=True, size=12, align="left", extra="spacingLeft=6;")
d.hollow((1203, 150), (1247, 150), fill="#bcd6ee", width=14)
d.separator(365, 60, 720); d.separator(1215, 60, 720)
d.itlabel(70, 710, 240, "storage"); d.itlabel(690, 710, 220, "datapath"); d.itlabel(1300, 710, 220, "interfaces")
d.image(20, 750, 1100, 380, os.path.join(SIM, "R15_2_vu_variants.png"))
d.legend6(1140, 760, [(P_FRONT, "sequencing / storage"), (P_EXEC, "VU datapath"), (P_MEM, "engine / DRAM"), (P_ORANGE, "fixed in Run 15")], w=200, h=44, gap=10, size=13)
d.ob(1360, 760, 220, 250, f"Quality [meas, KL to FP,\n4 × 512-token windows]\nN3.0 + ideal VU {kl('A_ideal'):.3f}\nN3.0 + draft (INT8 K\nper pos) {kl('B_spec'):.3f}\nN3.0 + spec (K smooth.)\n{kl('B3_spec_ksm10'):.3f}\nVU alone: {kl('C_fpw'):.3f} → {kl('C4_fpw_ksm10'):.4f}", fill="#ffffff", sans=True, size=12, align="left", extra="spacingLeft=6;")
d.zt(20, 1136, "Figure R15.1 (format F6, CPU-microarchitecture). The A3 VU with every number format fixed: fp32 lanes (RNE, FTZ), three 256-word SFU ROMs, a lane-ordered reduce, "
     "an INT8 quantiser for the engine and the KV cache, and a 128-MAC integer array for attention (INT8 QK, UINT8 P·s_v). Chart: KL of the format variants on real Qwen3-0.6B.", 12, w=1560, align="left", h=42)
d.save(os.path.join(ROOT, "diagrams", "daily", "R15_1_VU_Bit_Exact_F6.drawio")); print("ok")
