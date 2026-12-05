from ckt import Ckt
d = Ckt("Arch2_Engine_Pipeline_and_Timeline", 1500, 850)
d.lbl(20, 8, "Arch-2 · BitSieve engine microarchitecture — front-end pipeline (decode once), replay pipeline (stream at DRAM rate), and one decoder layer on the timeline", 13, w=1450, bold=True, h=20)
def stage(x, y, w, h, tag, body, fill, stroke, dashed=False):
    st = (f"rounded=0;whiteSpace=wrap;html=1;fillColor={fill};strokeColor={stroke};fontFamily=Helvetica;fontSize=10;fontColor=#000000;"
          "verticalAlign=top;spacingTop=4;strokeWidth=1.3;" + ("dashed=1;" if dashed else ""))
    return d.box(x, y, w, h, f"<b style='font-size:12px'>{tag}</b><br><br>{body}", st)
def preg(x, y, h):
    d.box(x, y, 12, h, "", "rounded=0;html=1;fillColor=#d9d9d9;strokeColor=#000000;")
    d.box(x + 1, y + h - 8, 10, 8, "", "triangle;direction=north;html=1;fillColor=none;strokeColor=#000000;")
# ---------- (a) front-end ----------
d.panel(20, 40, 1460, 225, "(a) Front-end pipeline — once per activation vector, 1 column / cycle (≈ d_in cycles; the histogram is fused into the SFU write-back)", "red", fill="#fdf2f2")
FE = [("F0 · HIST", "SFU writes x_j<br>→ |x|, bin<br>→ CNT[bin]++<br><i>(fused, 0 extra cycles)</i>"),
      ("F1 · SCAN", "15 cycles<br>top-down budget scan<br>→ b₂ r₂ b₁ r₁"),
      ("F2 · READ", "x_j, bin_j<br>from Act SRAM"),
      ("F3 · TIER", "bin ≥ b / = b−1<br>admit counters<br>→ k_j (2 b)"),
      ("F4 · NEED", "need(S0), need(S1)<br>chunk addr 2j, 2j+1"),
      ("F5 · COALESCE", "gap ≤ Θ ∧ len ≤ Lmax<br>→ merge / emit"),
      ("F6 · PUSH", "{start, len}<br>→ Plan RAM<br>→ Burst Queue")]
x = 40
for k, (t, b) in enumerate(FE):
    stage(x, 85, 170, 120, t, b, "#f8cecc", "#b85450", dashed=(k < 2))
    x += 170
    if k >= 2 and k < 6: preg(x + 4, 80, 130)
    x += 24 if k >= 2 else 14
d.lbl(40, 215, "<i>phases F0 → F1 → F2…F6 run in order; F2…F6 are a 5-stage pipeline, and F6 streams bursts to the replay pipeline as soon as they are emitted</i>", 10, w=1100, color="#1f4e8c")
d.lbl(40, 236, "<i>One front-end run serves Q, K, V (same x) or gate, up (same x): the plan is reused across sibling matrices and every row tile.</i>", 10, w=1100, color="#1f4e8c")
# ---------- (b) replay ----------
d.panel(20, 280, 1460, 265, "(b) Replay pipeline — per row tile, one 16-B beat per cycle  ·  scale pipeline — per (row tile, group), overlapped", "yellow", fill="#fffaf0")
RP = [("R1 · POP", "burst {start, len}<br>from queue", "#fff2cc", "#d6b656", False),
      ("R2 · ADDR", "W_base + tile·stride<br>+ (T/4)·start", "#fff2cc", "#d6b656", False),
      ("R3 · AR", "AXI4 INCR burst<br>len·16 beats", "#dae8fc", "#6c8ebf", False),
      ("DRAM", "MIG + DDR3<br>≈ 40–80 cycles<br>(hidden by FIFO)", "#dae8fc", "#6c8ebf", True),
      ("R4 · CHUNK", "c, beat b<br>→ j = c≫1, p = c[0]", "#fff2cc", "#d6b656", False),
      ("R5 · META", "Tier RAM[j] → keep<br>Act SRAM[j] → x_j", "#fff2cc", "#d6b656", False),
      ("R6 · OPND", "{0, x, 2x, 3x}<br>ICG enable", "#fff2cc", "#d6b656", False),
      ("R7 · LANE ‖ FOLD", "64 × (mux, ≪2, add)<br>bank[b] += …<br>C_g −= 6x / 2x", "#fff2cc", "#d6b656", False)]
x = 40
for k, (t, b, f, s, dsh) in enumerate(RP):
    w = 160
    stage(x, 320, w, 105, t, b, f, s, dashed=dsh)
    x += w
    if k < len(RP) - 1: preg(x + 3, 315, 115)
    x += 18
d.lbl(40, 432, "<i>R4–R6 depend only on the burst list, so this metadata runs ahead of the data and meets each beat through a 4-deep meta FIFO.</i>", 10, w=900, color="#1f4e8c")
SP = [("S1 · SWAP", "ping-pong acc bank<br>at group end"), ("S2 · READ", "acc[r] + C_g"), ("S3 · SCALE", "× s_{i,g}  (4 DSPs)"),
      ("S4 · ACCUM", "y_acc[r] +="), ("W · TILE END", "× s_x → Out SRAM → SFU")]
x = 470
for k, (t, b) in enumerate(SP):
    stage(x, 460, 170, 72, t, b, "#d5e8d4", "#82b366")
    x += 170
    if k < len(SP) - 1: preg(x + 3, 455, 82)
    x += 18
d.lbl(40, 470, "scale pipeline (per group, 256 cycles,<br>hidden under the next group's ≥ 256 beats)", 10, w=410, h=34, bold=True, color="#2d7a2d")
d.wire((1364, 425), None, (555, 460), None, pts=[(1364, 446), (555, 446)], color="#2d7a2d", extra="dashed=1;")
d.lbl(1180, 434, "group end → swap", 9, w=110, color="#2d7a2d", bold=True)

# ---------- (c) timeline ----------
d.panel(20, 560, 1460, 280, "(c) One Qwen3-0.6B decoder layer on the timeline — weight streaming only, ideal 16 B/cycle (estimate; attention/KV not included)", "grey", fill="#fafafa")
H, DI, FF = 1024, 1024, 3072
mats = [("Q", 2048, 1024), ("K", 1024, 1024), ("V", 1024, 1024), ("O", 1024, 2048), ("gate", 3072, 1024), ("up", 3072, 1024), ("down", 1024, 3072)]
cyc = lambda dout, din, b: dout * din * b / 8 / 16
scale = 1180 / sum(cyc(o, i, 4) for _, o, i in mats)
X0 = 200
def row(y, b, label, fe):
    d.lbl(30, y + 6, label, 10, w=165, bold=True, h=28)
    x = X0; spans = {}
    seq = []
    for name, o, i in mats:
        if fe and name in ("Q", "O", "gate", "down"):
            seq.append(("FE", i, None))
        if name == "O": seq.append(("attn", None, None))
        if name == "down": seq.append(("SiLU", None, None))
        seq.append((name, o, i))
    for name, o, i in seq:
        if name == "FE":
            w = max(5, o * scale); f, s, lab = "#f8cecc", "#b85450", ""
        elif name in ("attn", "SiLU"):
            w = 46 if name == "attn" else 22; f, s, lab = "#f5f5f5", "#999999", name
        else:
            w = cyc(o, i, b) * scale; f, s, lab = ("#ffcc99", "#d79b00", name) if fe else ("#dae8fc", "#6c8ebf", name)
        d.box(x, y, w, 34, lab, f"rounded=0;html=1;fillColor={f};strokeColor={s};fontSize=10;fontFamily=Helvetica;fontColor=#000000;"
              + ("fillStyle=hatch;" if name in ("attn", "SiLU") else ""))
        spans[name] = (x, x + w); x += w
    return x, spans
endA, _ = row(610, 4, "dense INT4 (B2)", False)
endB, sp = row(680, 2, "BitSieve, b_eff = 2.0", True)
for a, b_, t in (("Q", "V", "one plan: Q, K, V"), ("gate", "up", "one plan: gate, up")):
    x1, x2 = sp[a][0], sp[b_][1]
    d.box(x1, 720, x2 - x1, 8, "", "shape=curlyBracket;rotation=-90;html=1;fillColor=none;strokeColor=#b85450;") if False else None
    d.line((x1, 724), (x2, 724), color="#b85450", dash="1 0", sw=2)
    d.lbl(x1, 727, t, 9, w=x2 - x1, align="center", color="#b85450", bold=True)
d.line((endB, 600), (endB, 750), color="#666666", dash="4 3", sw=1)
d.lbl(endB + 6, 690, f"{endA / endB if False else (sum(cyc(o,i,4) for _,o,i in mats) / (sum(cyc(o,i,2) for _,o,i in mats) + (1024+2048+1024+3072))):.2f}× shorter", 11, w=130, bold=True, color="#8a5a00")
d.box(X0, 780 - 30, 14, 12, "", "rounded=0;html=1;fillColor=#f8cecc;strokeColor=#b85450;")
d.lbl(X0 + 20, 748, "FE = front-end run (≈ d_in cycles; slivers, about 3 % of the layer)", 9, w=420)
d.box(X0 + 440, 750, 14, 12, "", "rounded=0;html=1;fillColor=#f5f5f5;strokeColor=#999999;fillStyle=hatch;")
d.lbl(X0 + 460, 748, "SFU / attention (not accelerated here; grows with context length)", 9, w=420)
L = 28; V = 151936
dense = L * sum(cyc(o, i, 4) for _, o, i in mats) + cyc(V, H, 4)
bits = L * (sum(cyc(o, i, 2) for _, o, i in mats) + 1024 + 2048 + 1024 + 3072) + cyc(V, H, 2) + 1024
d.box(40, 775, 1420, 56,
      f"<b>Whole model per token</b> (28 layers + tied LM head 151 936 × 1024, weight streaming only, 1.6 GB/s ideal): "
      f"dense INT4 ≈ {dense/1e6:.1f} M cycles ≈ {dense/1e5:.0f} ms (≈ {1e8/dense:.1f} tok/s)  ·  BitSieve at b_eff = 2.0 ≈ {bits/1e6:.1f} M cycles ≈ {bits/1e5:.0f} ms (≈ {1e8/bits:.1f} tok/s).<br>"
      "These are upper bounds from byte counts, not measurements: real MIG efficiency, group scales (~3–5 %), attention/KV traffic and SFU time come on top, "
      "and the accuracy at b_eff = 2.0 must be shown first in the golden model (Part C4). The LM head alone is 26 % of the bytes, and its 149 row tiles reuse one plan.",
      "rounded=0;whiteSpace=wrap;html=1;fillColor=#fff2cc;strokeColor=#d6b656;fontSize=10;fontFamily=Helvetica;align=left;verticalAlign=top;spacing=6;")
d.save("../drawio/Arch2_Engine_Pipeline_and_Timeline.drawio")
print(dense, bits, dense / bits)
