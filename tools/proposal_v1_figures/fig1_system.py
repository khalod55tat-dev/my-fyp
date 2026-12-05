from dio import Diagram, box_style as B, container_style as C

d = Diagram("Fig1_System_Architecture", 1300, 740)

# ---------------- containers ----------------
d.box(170, 20, 1110, 560, "BitSieve SoC &nbsp;<font style='font-weight:normal;font-size:11px'>(FPGA prototype: A7-Lite / KV260 &nbsp;·&nbsp; ASIC: Synopsys DC → ICC2 → PT)</font>", C("grey", fill="#fafafa", size=13))
d.box(190, 55, 575, 245, "Compute Domain", C("blue", fill="#f4f8fd"))
d.box(790, 55, 470, 490, "Memory-Side Domain &nbsp;<font style='font-weight:normal'>(next to the DRAM controller)</font>", C("red", fill="#fff7f6"))

# ---------------- host ----------------
host = d.box(20, 88, 135, 62, "<b>Host PC</b><br>tokenizer · UI · logs", B("grey"))

# ---------------- compute domain, row 1 ----------------
uart = d.box(205, 90, 110, 55, "<b>UART / GbE</b><br>token I/O", B("purple"))
cpu = d.box(330, 90, 140, 55, "<b>RISC-V Core</b><br>control firmware", B("blue"))
sram = d.box(485, 90, 110, 55, "<b>I/D SRAM</b><br>code + data", B("yellow"))
perf = d.box(610, 90, 140, 55, "<b>Perf Counters</b><br>cycles · bytes · tok/s", B("blue"))

axi = d.box(200, 165, 555, 30, "<b>AXI4 Interconnect</b>", B("purple", rounded=0))

# ---------------- compute domain, row 2 ----------------
desc = d.box(205, 215, 140, 70, "<b>Descriptor Queue + CSRs</b><br>layer dims · addr · τ thresholds", B("blue"))
act = d.box(360, 215, 110, 70, "<b>Activation Buffer</b><br>x, y vectors", B("yellow"))
vec = d.box(485, 215, 125, 70, "<b>Vector / SFU</b><br>RMSNorm · RoPE · Softmax · SiLU·gate · add", B("green", size=10))
att = d.box(625, 215, 125, 70, "<b>Attention Engine</b><br>QKᵀ · softmax · ·V<br>(KV cache)", B("green", size=10))

for b in (uart, cpu, sram, perf):
    d.edge(b, axi, kind="data", exit=(0.5, 1), entry=None, extra="startArrow=block;startFill=1;endSize=4;startSize=4;")
for b in (desc, act, vec, att):
    d.edge(b, axi, kind="data", exit=(0.5, 0), extra="startArrow=block;startFill=1;endSize=4;startSize=4;")

d.edge(host, uart, "tokens", kind="data", extra="startArrow=block;startFill=1;")

# ---------------- memory-side domain ----------------
nmp_label = ("<b style='font-size:14px'>★ BitSieve Near-Memory Engine</b><br><br>"
             "<div style='text-align:left;font-size:11px;line-height:1.5'>"
             "① Activation Significance Encoder + Fetch Planner<br>"
             "② DRAM-Aware Plane Coalescer (gap-fill, long bursts)<br>"
             "③ Plane Stream Router + chunk tag FIFO<br>"
             "④ Plane-Serial Accumulation Lanes (multiplier-free)<br>"
             "⑤ Row-Invariant Correction + Group-Scale Fold<br>"
             "⑥ Logit Top-k Reducer (LM head, optional)<br>"
             "⑦ Telemetry: useful-bandwidth ratio, gap-fill bytes</div>")
nmp = d.box(805, 92, 440, 258, nmp_label, B("red", sw=2.5, valign="middle"))

arb = d.box(805, 385, 440, 42, "<b>Memory Arbiter / QoS</b> &nbsp;(weight plane stream ⇄ KV cache &amp; host traffic)", B("purple"))
mc = d.box(805, 455, 440, 60, "<b>Memory Controller</b><br>MIG (FPGA) &nbsp;/&nbsp; DDR controller + PHY (ASIC)", B("orange"))

# sideband links compute <-> NMP (routed under the compute domain)
d.edge(desc, nmp, "layer descriptor", kind="ctrl", exit=(0.5, 1), entry=(0, 0.95), pts=[(275, 337), (805, 337)])
d.edge(act, nmp, "x (INT8, d_in)", kind="data", exit=(0.3, 1), entry=(0, 0.83), pts=[(393, 306), (805, 306)])
d.edge(nmp, act, "y — results only (d_out)", kind="result", exit=(0, 0.89), entry=(0.75, 1), pts=[(442, 321)])

# AXI -> arbiter (KV cache / general traffic)
d.edge(axi, arb, "", kind="data", exit=(1, 0.5), entry=(0, 0.5), pts=[(775, 180), (775, 406)],
       extra="startArrow=block;startFill=1;")

# memory path
d.edge(nmp, arb, "coalesced read bursts", kind="stream", exit=(0.3, 1), entry=(0.3, 0))
d.edge(arb, nmp, "compact plane stream", kind="stream", exit=(0.7, 0), entry=(0.7, 1))
d.edge(arb, mc, "", kind="stream", exit=(0.5, 1), entry=(0.5, 0), extra="startArrow=block;startFill=1;")

# ---------------- DRAM ----------------
dram = d.box(895, 625, 260, 100,
             "<b>Off-chip DRAM</b><br>DDR3 512 MB (A7-Lite) / DDR4 4 GB (KV260)<br>"
             "<font style='font-size:10px'>bit-plane weights · group scales · KV cache · descriptors</font>",
             "shape=cylinder;whiteSpace=wrap;html=1;boundedLbl=1;backgroundOutline=1;size=14;"
             "fillColor=#ffe6cc;strokeColor=#d79b00;fontFamily=Helvetica;fontSize=11;fontColor=#000000;spacingTop=14;")
d.edge(mc, dram, "DDR bus — the bottleneck", kind="bus", exit=(0.5, 1), entry=(0.5, 0),
       extra="startArrow=block;startFill=1;")
d.text(1160, 588, 120, 30, "<i>chip boundary</i>", size=10)
d.box(170, 600, 1110, 1, "", "line;strokeWidth=1;dashed=1;html=1;strokeColor=#999999;")

# ---------------- legend + key ideas ----------------
leg = ("<b>Legend</b><br>"
       "<span style='color:#000'>━━▶</span> data &nbsp;&nbsp; "
       "<span style='color:#6c8ebf'>╍╍▶</span> control<br>"
       "<span style='color:#d79b00;font-weight:bold'>━━▶</span> compact bit-plane stream<br>"
       "<span style='color:#82b366;font-weight:bold'>━━▶</span> results only &nbsp;&nbsp; "
       "<span style='color:#b85450;font-weight:bold'>━━▶</span> DRAM bus<br>"
       "<span style='background:#f8cecc;border:1px solid #b85450'>&nbsp;★&nbsp;</span> proposed contribution")
d.box(190, 375, 250, 100, leg, B("white", valign="top", align="left", size=10, extra="spacingLeft=8;spacingTop=4;"))

key = ("<b>Key ideas</b><br>"
       "1. Only the <b>significant bit-planes</b> leave DRAM, chosen per token from |x|<br>"
       "2. Fine-grained fetches are <b>coalesced</b> into long DRAM bursts<br>"
       "3. Weights are consumed <b>at the memory side</b> by add-only lanes<br>"
       "4. Weights never touch on-chip SRAM; only <b>y</b> returns")
d.box(455, 375, 300, 100, key, B("yellow", valign="top", align="left", size=10, extra="spacingLeft=8;spacingTop=4;"))

d.save("../drawio/Fig1_System_Architecture.drawio")
print("ok")
