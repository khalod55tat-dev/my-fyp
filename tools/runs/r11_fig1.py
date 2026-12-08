"""R11.1 (Run 11): one full decode step on the KV260 (engine + VU + KV cache), reference format F6 (CPU-microarchitecture,
pastel regions, Calibri). Control (pink): PicoRV32 + the new VU command queue. Execution (yellow): the BitSieve engine
(4 slices, stacked dashed copies) and the VU (16 element lanes, 128-MAC array, SFU LUTs, 64 KB scratchpad). Memory (blue):
HP0-3, HPC0, DDRC, DDR4 regions (weights, KV cache, row-major head copy). The Run-11 change is drawn as the orange "KV stream
mode" path (slices' AGUs + routers feed K/V beats to the VU at 64 B/cycle); the A3.1 HPC0 path is dashed with its cost.
Numbers from sim/2026-12-08_run11_vu_token/results.json [sim]; the embedded chart is the real R11_4 breakdown."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-08_run11_vu_token"); R = json.load(open(os.path.join(SIM, "results.json")))
E1 = R["E1"]; at = R["E3"]["attn_ms_per_token"]
d = ZR("R11_1_Decode_Step_VU_KV_F6", 1600, 1060)
def zs(*a, sans=True, **k):
    r = d.zt(*a, **k)
    if sans:
        c = list(d.cells[-1]); c[7] = c[7].replace(F, SANS); d.cells[-1] = tuple(c)
    return r
zs(20, 8, "One decode step on the KV260 (Run 11): what happens between the matrices, and where the KV cache is read", 20, w=1500, align="left", bold=True)
# ---- control (pink)
d.region(20, 60, 300, 560, P_FRONT)
zs(30, 66, "Control", 15, w=280, bold=True)
d.ob(40, 100, 260, 60, "PicoRV32 (RV32IMC + PCPI)\nwrites one command list per layer", fill="#ffffff", sans=True, size=12)
d.trap(50, 180, 240, 66, "VU command queue (new)\nnorm · RoPE · attn · SiLU · bs", fill=P_ORANGE, size=12)
for k, t in enumerate(("RMSNorm", "bs qkv", "RoPE / KV", "attention", "bs o", "bs gu / down")):
    d.vbox(40 + k * 44, 270, 36, 200, t, fill=P_FRONT, dashed=(t.startswith("bs")), size=12)
d.dellipse(40, 490, 260, 110, f"firmware off the critical path:\n{E1['N3.0+2P']['a31']['br_ms']['fw']:.2f} → {E1['N3.0+2P']['fixed']['br_ms']['fw']:.3f} ms / token", dashed="2 2", size=12)
# ---- execution (yellow)
d.region(350, 60, 560, 560, P_EXEC)
zs(360, 66, "Execution", 15, w=100, align="left", bold=True)
d.stack3d(370, 110, 200, 70, n=4, dx=6, dy=6, fill="#ffffff", label="BitSieve slice\nAGU · router · 64 lanes\n· 4-DSP drain", back_dashed=True, sans=True)
d.ob(370, 200, 210, 50, "shared front-end\n(histogram from the VU pass)", fill="#ffffff", sans=True, size=11)
d.vbox(600, 105, 40, 280, "KV stream mode (new)", fill=P_ORANGE_L, size=12)
d.ob(660, 108, 235, 36, "VU (Run 11 sizing)", fill="#ffffff", sans=True, size=13, bold=True)
d.stack3d(665, 160, 100, 55, n=4, dx=5, dy=5, fill="#ffffff", label="16 element\nlanes", back_dashed=True, sans=True)
d.stack3d(785, 160, 100, 55, n=4, dx=5, dy=5, fill="#f4b6a6", label="128 INT8\nMAC/cycle", back_dashed=True, sans=True)
d.ob(665, 240, 100, 50, "SFU LUTs\nexp · rsqrt · SiLU", fill="#b5d99c", sans=True, size=11)
d.ob(785, 240, 100, 50, "online softmax\n(256-pos blocks)", fill="#ffffff", sans=True, size=11)
d.ob(665, 310, 220, 55, "scratchpad 64 KB (was 32 KB)\nh · x · y · q · scores", fill=P_MEM, sans=True, size=11)
d.ob(370, 390, 525, 90, "Balance (KV via 4 HP ports): K/V bytes arrive at 64 B/cycle; GQA = 2 q heads per kv head,\nso 64 B/cycle × 2 MAC/B = 128 MAC/cycle: the 128-MAC VU exactly matches the ports.\nINT4 KV would need 256 MAC/cycle to gain anything.", fill="#ffffff", sans=True, size=12, align="left", extra="spacingLeft=6;")
d.ob(370, 500, 525, 100, "Per layer, context 512 [sim]: element-wise passes ≈ 12 µs (≈ 6 µs exposed when tile-streamed),\nattention 2 × 33.6 µs (K stream + QK/exp, V stream + AV), KV append 0.2 µs.\nEngine: 4 matrices ≈ 405 µs at N3.0.", fill="#ffffff", sans=True, size=12, align="left", extra="spacingLeft=6;")
# ---- memory (blue)
d.region(940, 60, 330, 560, P_MEM)
zs(950, 66, "Memory subsystem (PS)", 15, w=310, bold=True)
d.dellipse(955, 100, 300, 70, "S_AXI_HP0 … HP3 (4 × 4 GB/s)", dashed="4 3")
d.ob(960, 190, 290, 50, "S_AXI_HPC0 (1 × 4 GB/s, A3.1 VU path)", fill=P_MEM, sans=True, size=12, dashed=True)
d.ob(960, 255, 290, 50, "DDRC  16.2 GB/s sustained", fill=P_MEM, sans=True, size=12)
d.stack3d(975, 330, 250, 46, n=3, dx=6, dy=6, fill="#ffffff", label="weights: N0 / N1 / SC planes", back_dashed=True, sans=True)
d.ob(975, 400, 250, 46, "KV cache INT8 [layer][kv head][pos][128]", fill="#f4b6a6", sans=True, size=11)
d.ob(975, 460, 250, 46, "row-major INT8 head copy (157 MB)", fill="#ffffff", sans=True, size=11)
d.ob(960, 525, 290, 80, f"Attention per token at context 512:\nvia HPC0  {at['HPC0'][2]:.1f} ms  (A3.1)\nvia 4 HP  {at['4HP'][2]:.1f} ms  (Run 11)", fill="#ffffff", sans=True, size=12, bold=False)
# ---- arrows
d.hollow((322, 210), (365, 210)); d.hollow((950, 90), (575, 90), fill="#bcd6ee", width=14)
d.hollow((950, 375), (645, 375), fill=P_ORANGE_L, width=16)
d.tl((960, 230), None, (888, 265), None, pts=[(925, 230), (925, 265)], dashed=True, color="#777777", sw=1.5)
d.separator(335, 60, 640); d.separator(925, 60, 640)
d.itlabel(60, 625, 240, "per layer"); d.itlabel(520, 625, 260, "per pass / per head"); d.itlabel(1000, 625, 220, "per 256-B read")
d.legend6(1290, 70, [(P_FRONT, "Control"), (P_EXEC, "Execution"), (P_MEM, "Memory"), (P_ORANGE, "Queues /\nnew paths")], w=120, h=46, gap=10, size=14)
d.image(1285, 330, 300, 110, os.path.join(SIM, "R11_3_context.png"))
zs(1285, 444, "R11.3 (real plot): tok/s vs context;\ndashed = KV via HPC0", 11, w=300, align="left", h=36)
# ---- embedded breakdown chart + table
d.image(20, 660, 900, 330, os.path.join(SIM, "R11_4_breakdown.png"))
d.ob(940, 660, 640, 330, "", fill="#ffffff")
zs(950, 666, "Full token, Qwen3-0.6B, context 512 [sim: engine cycle model + op-level VU]", 13, w=620, align="left", bold=True)
hdr = ["configuration", "engine only", "A3.1 VU", "Run-11 VU"]
for c, h in enumerate(hdr): zs(955 + c * 150, 700, h, 12, w=150, align="left", bold=True)
rows = [("dense INT4 + INT8 head", "D4+INT8"), ("dense INT4 + INT4 head", "D4+INT4"), ("N3.0 + INT8 head", "N3.0+INT8"),
        ("N3.0 + two-pass head", "N3.0+2P"), ("S2.5 + two-pass head", "S2.5+2P")]
for r_, (nm, c) in enumerate(rows):
    v = E1[c]; vals = [nm, f"{1e3 / v['engine_only_ms']:.1f}", f"{v['a31']['tok_s']:.1f}", f"{v['fixed']['tok_s']:.1f}"]
    for k, s in enumerate(vals): zs(955 + k * 150, 730 + r_ * 30, s, 12, w=150 if k else 160, align="left", bold=(c == "N3.0+2P"))
zs(955, 890, "tok/s. Thesis point vs dense INT4 + INT8 head: 1.52× (engine only 1.58×);\nvs dense INT4 + INT4 head: 1.24×. At context 4096 these fall to 1.30× / 1.14×.", 12, w=620, h=50, align="left", color=ORANGE, bold=True)
zs(20, 1000, "Figure R11.1 (format F6, CPU-microarchitecture). One decode step: the PicoRV32 queues each layer's commands, the engine streams the four matrices, the VU does the passes "
     "between them, and in KV stream mode the engine's 4 HP ports feed the K/V cache to the 128-MAC VU (A3.1 read it through HPC0 at a quarter of the bandwidth).", 12, w=1560, align="left", h=50, sans=False)
d.save(os.path.join(ROOT, "diagrams", "daily", "R11_1_Decode_Step_VU_KV_F6.drawio")); print("ok")
