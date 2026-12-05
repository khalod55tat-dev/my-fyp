from dio import Diagram, box_style as B, container_style as C

d = Diagram("Fig4_NMP_Engine_Microarchitecture", 1400, 720)

# external blocks
desc = d.box(10, 60, 120, 60, "<b>Descriptor Queue</b><br>(compute side)", B("blue", size=10))
act = d.box(10, 150, 120, 440, "<b>Activation<br>Buffer</b><br><br>(compute side)<br><br>x in (top)<br>y out (bottom)", B("yellow"))
mc = d.box(1245, 150, 140, 440, "<b>Memory<br>Controller</b><br><br>MIG (FPGA)<br>DDR ctrl + PHY<br>(ASIC)<br><br>AR: requests in<br>R: data out", B("orange"))
dram = d.box(1255, 625, 120, 85, "<b>DRAM</b>",
             "shape=cylinder;whiteSpace=wrap;html=1;boundedLbl=1;size=10;fillColor=#ffe6cc;strokeColor=#d79b00;"
             "fontFamily=Helvetica;fontSize=11;fontColor=#000000;")
d.edge(mc, dram, "", kind="bus", extra="startArrow=block;startFill=1;")

# engine container
d.box(150, 40, 1075, 640, "★ BitSieve Near-Memory Engine (memory-side domain)", C("red", fill="#fff7f6", size=13))

ctrl = d.box(170, 72, 1035, 48,
             "<b>Engine Controller</b> (per-layer FSM: plan → fetch → accumulate → fold → write) &nbsp;·&nbsp; "
             "<b>Clock-gating</b> of idle lanes &nbsp;·&nbsp; <b>Telemetry CSRs</b> (bytes requested / kept / dropped, bursts, cycles)",
             B("blue", size=10))
d.edge(desc, ctrl, "descriptor", kind="ctrl", entry=(0, 0.5))

# ---- plan path (top row) ----
ase = d.box(180, 150, 175, 80, "<b>① Activation Significance<br>Encoder</b><br>|x<sub>j</sub>| vs τ<sub>1</sub>, τ<sub>2</sub> → tier k<sub>j</sub>", B("red", sw=2, size=10))
plan = d.box(405, 150, 175, 80, "<b>① Fetch Planner</b><br>tier-map scan →<br>column requests (j, k<sub>j</sub>)", B("red", sw=2, size=10))
dapc = d.box(630, 150, 215, 80, "<b>② DRAM-Aware Plane<br>Coalescer</b><br>addr gen · gap-fill (Θ) · burst build", B("red", sw=2, size=10))

# ---- middle row ----
ram = d.box(180, 280, 175, 60, "<b>Tier-Map RAM + x RAM</b><br>2 b + 8 b per input", B("yellow", size=10))
bog = d.box(630, 280, 215, 60, "<b>Broadcast Operand Gen</b><br>{0, x, 2x, 3x} ≪ shift(s)", B("green", size=10))
tag = d.box(925, 280, 200, 60, "<b>Chunk Tag FIFO</b><br>(j, s, keep / drop)", B("yellow", size=10))

# ---- data path (bottom row, right to left) ----
rtr = d.box(925, 430, 200, 90, "<b>③ Plane Stream Router</b><br>beat → chunk alignment<br>drop gap-fill · demux", B("red", sw=2, size=10))
d.box(560, 405, 310, 140, "④ Plane-Serial Lanes (L = 64)", C("red", dashed=False, fill="#f8cecc", size=11))
for k, lab in enumerate(["Lane 0", "Lane 1", "⋯", "Lane L−1"]):
    d.box(572 + k * 73, 440, 66, 90, f"<b>{lab}</b><br><font style='font-size:9px'>4:1 mux<br>+ add<br>acc bank</font>" if lab != "⋯" else "<b>⋯</b>",
          B("white", size=10))
psal_anchor = d.box(560, 405, 310, 140, "", "rounded=1;fillColor=none;strokeColor=none;")
fold = d.box(330, 430, 185, 90, "<b>⑤ Row-Invariant Correction<br>+ Group-Scale Fold</b><br>y<sub>i</sub> += s<sub>i,g</sub>(acc<sub>i</sub> + C<sub>g</sub>)", B("red", sw=2, size=10))
outw = d.box(170, 430, 130, 90, "<b>Output Writer</b><br>+ ⑥ Logit Top-k<br>(LM head, opt.)", B("green", size=10))
scb = d.box(705, 600, 185, 50, "<b>Scale Buffer</b><br>s<sub>i,g</sub> (FP16) per group", B("yellow", size=10))

# ---- edges: plan path ----
d.edge(act, ase, "x (INT8)", entry=(0, 0.5), exit=(1, 0.11))
d.edge(ase, ram, "", exit=(0.5, 1), entry=(0.5, 0))
d.edge(ram, plan, "tier map", exit=(1, 0.5), entry=(0, 0.75), pts=[(380, 310), (380, 210)])
d.edge(plan, dapc, "(j, k<sub>j</sub>)")
d.edge(dapc, mc, "AR: coalesced long bursts", kind="stream", exit=(1, 0.5), entry=(0, 0.09))
d.edge(dapc, tag, "", exit=(0.85, 1), entry=(0.5, 0), pts=[(813, 255), (1025, 255)])
d.edge(plan, fold, "C<sub>g</sub>", exit=(0.5, 1), entry=(0.85, 0), pts=[(492, 400)])
d.edge(ram, bog, "x<sub>j</sub>", exit=(0.5, 1), entry=(0.35, 1), pts=[(267, 375), (705, 375)])

# ---- edges: data path ----
d.edge(mc, rtr, "R: planes", kind="stream", exit=(0, 0.75), entry=(1, 0.5))
d.edge(tag, rtr, "", exit=(0.5, 1), entry=(0.5, 0))
d.edge(rtr, psal_anchor, "d<sub>i</sub>", kind="stream", exit=(0, 0.5), entry=(1, 0.5))
d.edge(bog, psal_anchor, "operand bus", exit=(0.75, 1), entry=(0.74, 0))
d.edge(psal_anchor, fold, "acc<sub>i</sub>", exit=(0, 0.5), entry=(1, 0.5))
d.edge(rtr, scb, "scales", exit=(0.5, 1), entry=(1, 0.5), pts=[(1025, 625)])
d.edge(scb, fold, "", exit=(0, 0.5), entry=(0.5, 1), pts=[(422, 625)])
d.edge(fold, outw, "y")
d.edge(outw, act, "y — results only", kind="result", exit=(0, 0.5), entry=(1, 0.75))

d.text(170, 640, 520, 35, "<i>Weights flow DRAM → router → lanes and are never written to on-chip SRAM. "
       "Only per-group scales are buffered.</i>", size=10)

d.save("../drawio/Fig4_NMP_Engine_Microarchitecture.drawio")
print("ok")
