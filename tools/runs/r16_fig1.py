"""R16.1 (Run 16): the whole-token golden case, reference format F3 (layer stack + plot, Zafri Fig 2.10):
vertical stack of thin-outlined boxes in a red -> pink gradient (one decode step of Qwen3-0.6B through A3: 28 layers, final
norm, two-pass LM head, greedy pick), curved residual arcs on the left, 'Measure' lines with black triangle heads to real
plots embedded on the right (R16_5 beats per layer, R16_2 generation). Numbers: sim/2026-12-10_run16_whole_token/
{whole_token.json, sv/sv_results_full28.txt} [meas / sim]."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
SIM = os.path.join(ROOT, "sim", "2026-12-10_run16_whole_token")
W = json.load(open(os.path.join(SIM, "whole_token.json"))); A_ = W["prompts"]["A"]; B_ = W["prompts"]["B"]
L = open(os.path.join(SIM, "sv", "sv_results_full28.txt")).read().split("\n")
npass = sum(1 for l in L if l.startswith("tb_vu: ../vectors/tokA_L") and l.endswith("PASS"))
st = W["engine_beat_replay_promptA_step0"]
d = ZR("R16_1_Whole_Token_F3", 1600, 1250)
d.zt(20, 8, "One decode token through the whole A3 path, bit-exact (Run 16): Qwen3-0.6B, prompt “The capital of France is”, position 4", 20, w=1560, align="left", bold=True)
X = 120
d.ob(X, 50, 300, 34, f"token id {A_['prompt_ids'][-1]} (\u201c is\u201d) \u2192 embedding row h (fp32)", size=12)
d.zline((X + 150, 84), None, (X + 150, 104), None, sw=3)
ops = ["VU: RMSNorm → q8 (x int8, s_x fp32)", "bs qkv (N3.0, 4 slices) → final scale",
       "VU: q/k norm, RoPE, K smoothing, KV append,\nonline softmax (INT8 QK, UINT8 P·s_v)", "bs o → residual add",
       "VU: RMSNorm → bs gate;up → SiLU·mul", "bs down → residual add"]
y = 104
for lab, shade, Ltxt in (("L0", RED_GRAD[0], "layer 0"), ("L27", RED_GRAD[2], "layer 27")):
    top = y
    for k, n in enumerate(ops):
        hh = 40 if "\n" in n else 26
        d.ob(X, y, 300, hh, n, fill=shade, size=11); y += hh + 4
    d.arc((X, top + 128), (X, top + 8), (X - 60, top + 68)); d.arc((X, y - 6), (X, top + 136), (X - 60, (top + 136 + y) / 2))
    d.zt(X - 110, top + 100, Ltxt, 13, w=50)
    d.tri((X + 302, top + 92), (X + 420, top + 92), "Measure", size=12)
    if lab == "L0":
        d.zt(X - 20, y + 4, "layers 1 – 26 (same 6 steps, 24 more layers)", 13, w=340, italic=True)
        d.stack3d(X + 40, y + 34, 220, 22, n=4, dx=6, dy=6, fill=RED_GRAD[1], label="L1 … L26", size=11)
        y += 86
d.zline((X + 150, y), None, (X + 150, y + 16), None, sw=3); y += 16
head = ["VU: final RMSNorm → q8", "bs LM head pass 1: N3.0 screen of 151 936 rows\n(uniform-S planes, 149 tiles)",
        "top-K tracker K = 128 (key y_int, ties → lower row)", "VU pass 2: 128 rows at INT8 from the row-major copy",
        "VU greedy: max refined logit → token 7407 (“ located”)"]
top = y
for n in head:
    hh = 40 if "\n" in n else 26
    d.ob(X, y, 300, hh, n, fill="#fde3e1", size=11, stroke=(ORANGE if "greedy" in n else "#000000"), sw=(2 if "greedy" in n else 1)); y += hh + 4
d.zt(X - 110, top + 60, "LM head", 13, w=60)
d.tri((X + 302, top + 70), (X + 420, top + 70), "Measure", size=12)
# right: embedded plots + check boxes
d.image(545, 60, 1030, 310, os.path.join(SIM, "R16_5_beats.png"))
d.ob(545, 380, 1030, 70, f"Engine [meas]: golden beat-level replay (4 slices) = int64 GEMV in 112 / 112 matrices; {st['beats'] / 1e6:.2f} M beats = "
     f"{st['beats'] * 16 / 1e6:.0f} MB of planes per token; tier maps = hardware scan.   VU [sim]: tb_vu (independent fp32 SV reference) "
     f"{npass} / 28 layers PASS, 59 458 values each; h_in(l+1) = h_out(l) for all 28 links; tb_topk + head pass 2 + greedy PASS; 3 planted faults FAIL.",
     size=12, sans=True, align="left", extra="spacingLeft=8;")
d.image(545, 470, 1030, 355, os.path.join(SIM, "R16_2_generation.png"))
nA = sum(s["agree"] for s in A_["steps"]); nB = sum(s["agree"] for s in B_["steps"])
d.ob(545, 835, 1030, 120, f"Greedy generation through the hardware path [meas, 16 tokens each]\n"
     f"A spec: “{A_['spec_text'].strip()[:70]}…”   FP: “{A_['fp_text'].strip()[:48]}…”\n"
     f"B spec = FP for all 16 tokens.   Hardware token = FP argmax on the same prefix: {nA}/16 (A), {nB}/16 (B).\n"
     f"Decode path (KV caches, one position at a time) = teacher-forced pass over the final sequence, bit for bit, at all 32 steps.",
     size=12, sans=True, align="left", extra="spacingLeft=8;")
d.legend6(120, 1000 - 0, [(RED_GRAD[0], "layer 0"), (RED_GRAD[1], "layers 1–26"), (RED_GRAD[2], "layer 27"), ("#fde3e1", "LM head + sampler")], w=170, h=36, gap=10, size=12)
d.zt(20, 1200, "Figure R16.1 (format F3, layer stack + plot). One decode step of Qwen3-0.6B through every A3 block at spec (N3.0 engine, §7.5 VU with K smoothing, "
     "two-pass LM head, greedy over the K refined logits). Measure lines: engine beats per layer (top) and the generation check (bottom).", 12, w=1560, align="left", h=42)
d.save(os.path.join(ROOT, "diagrams", "daily", "R16_1_Whole_Token_F3.drawio")); print("ok")
