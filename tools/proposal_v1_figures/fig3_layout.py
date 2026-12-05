from dio import Diagram, box_style as B, container_style as C

d = Diagram("Fig3_BitPlane_Layout_and_Fetch_Plan", 1300, 670)
SMALL = "fontSize=10;"

# ---------------- (a) weight decomposition ----------------
d.box(10, 10, 560, 230, "(a) 4-bit weight → two 2-bit segments", C("grey", fill="#fafafa"))
bits = ["b3", "b2", "b1", "b0"]
for i, b in enumerate(bits):
    col = "red" if i < 2 else "blue"
    d.box(40 + i * 46, 75, 46, 40, f"<b>{b}</b>", B(col, rounded=0))
d.text(40, 119, 130, 20, "q ∈ [0,15], z = 8", size=9)
s0 = d.box(250, 40, 120, 40, "<b>S0</b> = (b3, b2)<br>MSB segment", B("red", size=10))
s1 = d.box(250, 112, 120, 40, "<b>S1</b> = (b1, b0)<br>LSB segment", B("blue", size=10))
d.edge(None, s0, "", sp=(86, 75), pts=[(86, 58)], entry=(0, 0.45))
d.edge(None, s1, "", sp=(178, 115), pts=[(178, 132)], entry=(0, 0.5))
recon = ("<b>Reconstruction by tier k<sub>j</sub></b><br>"
         "4 b: q̂ = 4·S0 + S1<br>"
         "2 b: q̂ = 4·S0 + φ &nbsp;(φ = 2)<br>"
         "0 &nbsp;: column skipped<br>"
         "w<sub>ij</sub> = s<sub>i,g</sub> · (q̂<sub>ij</sub> − z)")
d.box(385, 40, 175, 112, recon, B("yellow", size=10, align="left", valign="top", extra="spacingLeft=6;spacingTop=4;"))
d.text(30, 160, 530, 75,
       "Truncating to the MSB segment is itself a valid coarser quantization (step 4s). The midpoint φ removes "
       "the downward bias of truncation. The terms φ and z do not depend on the output row i, so the hardware "
       "folds them into one scalar per group (Fig. 7) instead of correcting every weight.", size=10)

# ---------------- (b) DRAM hierarchy ----------------
d.box(590, 10, 700, 230, "(b) Weight layout in DRAM (input-major, prefix-contiguous)", C("grey", fill="#fafafa"))
lv = [("Layer region", "orange"), ("Row tile (T output rows)", "orange"), ("Column group g (G = 128 inputs, shared scales s<sub>i,g</sub>)", "yellow"),
      ("Column j (one input channel)", "yellow"), ("Segment S0 → S1 (MSB first)", "red"), ("Chunk = T × 2 bits = T/4 bytes", "green")]
for i, (t, c) in enumerate(lv):
    d.box(610 + i * 22, 45 + i * 30, 420 - i * 22, 26, t, B(c, rounded=0, size=10, align="left", extra="spacingLeft=6;"))
d.text(1050, 45, 230, 190,
       "<b>Why this order?</b><br>• A column's needed segments are always a <b>prefix</b> "
       "(S0, or S0+S1), so each column is one contiguous request.<br>• Columns are fetched in address order, "
       "giving <b>row-buffer locality</b>.<br>• Chunk size T/4 B (e.g. 256 B for T = 1024) matches DRAM burst granularity.", size=10)

# ---------------- (c) example ----------------
d.box(10, 255, 1280, 405, "(c) Worked example: one column group, 16 input channels, one token", C("red", fill="#fff7f6"))
tiers = [4, 0, 2, 4, 2, 0, 0, 2, 4, 4, 2, 0, 2, 2, 0, 4]
cw = 68   # width of one column (2 chunks)
x0 = 120
d.text(20, 300, 100, 40, "<b>Activation<br>tier k<sub>j</sub></b>", size=10)
tier_col = {4: "#b85450", 2: "#f8cecc", 0: "#ffffff"}
for j, k in enumerate(tiers):
    lab = {4: "4 b", 2: "2 b", 0: "skip"}[k]
    fc = "#ffffff" if k == 4 else "#000000"
    d.box(x0 + j * cw, 295, cw - 4, 34, f"<b>x<sub>{j}</sub></b><br>{lab}",
          f"rounded=0;whiteSpace=wrap;html=1;fillColor={tier_col[k]};strokeColor=#b85450;fontFamily=Helvetica;fontSize=10;fontColor={fc};")
d.text(x0, 332, 1100, 20, "|x<sub>j</sub>| ≥ τ<sub>2</sub> → 4 b &nbsp;&nbsp;·&nbsp;&nbsp; τ<sub>1</sub> ≤ |x<sub>j</sub>| &lt; τ<sub>2</sub> → 2 b (S0 only) "
       "&nbsp;&nbsp;·&nbsp;&nbsp; |x<sub>j</sub>| &lt; τ<sub>1</sub> → skip &nbsp;&nbsp; (τ calibrated offline per layer)", size=10)

# chunk strip
need = set()
for j, k in enumerate(tiers):
    if k >= 2: need.add(2 * j)
    if k == 4: need.add(2 * j + 1)
# coalescing with gap-fill threshold = 1 chunk
idx = sorted(need)
bursts = []
cur = [idx[0], idx[0]]
for c in idx[1:]:
    if c - cur[1] - 1 <= 1:
        cur[1] = c
    else:
        bursts.append(tuple(cur)); cur = [c, c]
bursts.append(tuple(cur))
gapfill = {c for (a, b) in bursts for c in range(a, b + 1) if c not in need}
runs_nogf = 0
prev = None
for c in idx:
    if prev is None or c != prev + 1:
        runs_nogf += 1
    prev = c

d.text(20, 372, 100, 40, "<b>DRAM<br>address →</b>", size=10)
chw = cw / 2
for c in range(32):
    j, s = divmod(c, 2)
    if c in need:
        st = "rounded=0;html=1;fillColor=#ffe6cc;strokeColor=#d79b00;fontFamily=Helvetica;fontSize=9;fontColor=#000000;fontStyle=1;"
    elif c in gapfill:
        st = ("rounded=0;html=1;fillColor=#fff4e6;strokeColor=#d79b00;dashed=1;fontFamily=Helvetica;fontSize=9;"
              "fontColor=#d79b00;")
    else:
        st = "rounded=0;html=1;fillColor=#ffffff;strokeColor=#bbbbbb;fontFamily=Helvetica;fontSize=9;fontColor=#aaaaaa;"
    d.box(x0 + c * chw, 370, chw - 2, 40, f"S{s}", st)
d.text(x0, 412, 1100, 20, "each cell = one chunk (j, S<sub>s</sub>) · solid = needed · dashed = gap-filled (read, then dropped) · grey = never read", size=9)

# bursts
d.text(20, 450, 100, 40, "<b>Coalesced<br>bursts</b>", size=10)
for bi, (a, b) in enumerate(bursts):
    n = b - a + 1
    gf = sum(1 for c in range(a, b + 1) if c in gapfill)
    lab = f"<b>Burst {bi+1}</b>: {n} chunks" + (f" ({gf} gap-fill)" if gf else "")
    d.box(x0 + a * chw, 448, n * chw - 2, 40, lab,
          "rounded=1;whiteSpace=wrap;html=1;fillColor=#d79b00;strokeColor=#9c6c00;fontFamily=Helvetica;fontSize=9;fontColor=#ffffff;")

useful = len(need); moved = sum(b - a + 1 for a, b in bursts)
beff = useful * 2 / 16
summ = (f"<b>Result for this token and group</b><br>"
        f"• Needed chunks: <b>{useful}</b> of 32 → b<sub>eff</sub> = <b>{beff:.1f} bits/weight</b> (vs 4)<br>"
        f"• Chunks actually transferred: <b>{moved}</b> → DRAM bytes = <b>{moved/32*100:.0f} %</b> of a dense INT4 fetch "
        f"(<b>{32/moved:.2f}× fewer</b>)<br>"
        f"• Useful-bandwidth ratio UBR = {useful}/{moved} = <b>{useful/moved*100:.0f} %</b><br>"
        f"• DRAM requests: <b>{len(bursts)}</b> bursts with gap-fill vs <b>{runs_nogf}</b> without "
        f"(fewer, longer bursts → fewer row activations, higher bus efficiency)")
d.box(120, 515, 700, 92, summ, B("white", size=10, align="left", valign="top", extra="spacingLeft=8;spacingTop=6;"))
pol = ("<b>Gap-fill rule (programmable Θ)</b><br>If the gap to the next needed chunk is ≤ Θ chunks, "
       "read through it and drop it in the router; otherwise close the burst.<br>"
       "Θ trades a few wasted bytes for long bursts. Here Θ = 1.")
d.box(840, 515, 430, 92, pol, B("yellow", size=10, align="left", valign="top", extra="spacingLeft=8;spacingTop=6;"))
d.text(120, 615, 1150, 40, "<i>Illustrative example. Real tier distributions come from calibration on each model "
       "(Part B). GRINQH reports ~2–4 average bits with small perplexity loss on 0.6B–8B models in software; "
       "BitSieve's contribution is doing this in memory-side hardware.</i>", size=9)

d.save("../drawio/Fig3_BitPlane_Layout_and_Fetch_Plan.drawio")
print("ok", bursts, gapfill, useful, moved, runs_nogf)
