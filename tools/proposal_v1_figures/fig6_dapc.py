from dio import Diagram, box_style as B, container_style as C

d = Diagram("Fig6_Coalescer_and_Stream_Router", 1300, 620)

mc = d.box(1145, 40, 140, 540, "<b>Memory<br>Controller</b><br><br>MIG / DDR ctrl<br><br>AXI4 AR (in)<br>AXI4 R (out)", B("orange"))

# ---------------- DAPC band ----------------
d.box(150, 20, 975, 260, "② DRAM-Aware Plane Coalescer (DAPC)", C("red", fill="#fff7f6"))
rq = d.box(10, 100, 120, 70, "<b>Request FIFO</b><br>(j, k<sub>j</sub>)<br>from Fig. 5", B("yellow", size=10))
ag = d.box(170, 80, 195, 110, "<b>Address generator</b><br>a = base + tile·S<sub>t</sub><br>+ g·S<sub>g</sub> + j·2C<br>len = (k<sub>j</sub>/2)·C", B("green", size=10))
ge = d.box(405, 80, 185, 110, "<b>Gap evaluator</b><br>gap = a − end<sub>cur</sub><br>merge if gap ≤ Θ·C<br>and size ≤ L<sub>max</sub>", B("red", sw=2, size=10))
bb = d.box(630, 65, 185, 140, "<b>Burst builder</b><br>start / end registers<br><br>merge: end ← a + len<br>(gap read through)<br>else: emit burst, open new", B("red", sw=2, size=10))
ar = d.box(860, 80, 165, 110, "<b>AR issue</b><br>ARADDR, ARLEN<br>(≤ 256 beats)<br>4 KB-boundary split", B("purple", size=10))
inj = d.box(405, 215, 185, 50, "<b>Scale-vector request</b><br>at each group end", B("green", size=10))

d.edge(rq, ag, "")
d.edge(ag, ge, "(a, len)")
d.edge(ge, bb, "merge / close")
d.edge(bb, ar, "")
d.edge(ar, mc, "AR: long bursts", kind="stream", entry=(0, 0.2))
d.edge(inj, bb, "", exit=(1, 0.5), entry=(0, 0.85), pts=[(612, 240), (612, 184)])

# ---------------- Tag FIFO ----------------
tag = d.box(630, 300, 185, 55, "<b>Chunk Tag FIFO</b><br>per chunk: (j, s, keep / drop)", B("yellow", size=10))
d.edge(bb, tag, "tags", exit=(0.5, 1), entry=(0.5, 0))

# ---------------- Router band ----------------
d.box(150, 375, 975, 230, "③ Plane Stream Router", C("red", fill="#fff7f6"))
al = d.box(860, 410, 165, 90, "<b>Beat counter /<br>chunk aligner</b><br>C / 16 beats per chunk", B("green", size=10))
kd = d.box(630, 410, 185, 90, "<b>Keep / drop filter</b><br>gap-fill chunks<br>discarded here", B("red", sw=2, size=10))
dm = d.box(405, 410, 185, 90, "<b>Destination demux</b><br>plane digits → lanes<br>scale beats → buffer", B("green", size=10))
o1 = d.box(170, 400, 195, 50, "→ <b>Plane-Serial Lanes</b> (Fig. 7)<br>64 digits / beat + (j, s)", B("white", size=10))
o2 = d.box(170, 465, 195, 45, "→ <b>Scale Buffer</b> (Fig. 7)", B("white", size=10))
tel = d.box(405, 535, 410, 50, "<b>Telemetry</b>: bytes requested · kept · dropped (gap-fill) · bursts · stall cycles<br>→ UBR = kept / requested", B("blue", size=10))

d.edge(mc, al, "R: 128 b / beat", kind="stream", exit=(0, 0.84), entry=(1, 0.5))
d.edge(al, kd, "(beat, chunk id)")
d.edge(tag, kd, "", exit=(0.5, 1), entry=(0.5, 0))
d.edge(kd, dm, "kept")
d.edge(dm, o1, "", exit=(0, 0.3), entry=(1, 0.5), pts=[(385, 437), (385, 425)])
d.edge(dm, o2, "", exit=(0, 0.75), entry=(1, 0.5), pts=[(385, 477), (385, 487)])
d.edge(kd, tel, "", kind="ctrl", exit=(0.5, 1), entry=(0.75, 0))

d.text(170, 525, 225, 80, "<i>In-order AXI read data means a simple FIFO of tags is enough. No reorder buffer is needed.</i>", size=10)

d.save("../drawio/Fig6_Coalescer_and_Stream_Router.drawio")
print("ok")
