from dio import Diagram, box_style as B, container_style as C

d = Diagram("Fig5_ASE_and_Fetch_Planner", 1300, 610)

# ---------------- ASE band ----------------
d.box(150, 20, 1140, 255, "① Activation Significance Encoder (ASE): one pass over x per layer, P elements / cycle", C("red", fill="#fff7f6"))
xin = d.box(10, 120, 115, 60, "<b>Activation<br>Buffer</b><br>x, P / cycle", B("yellow", size=10))
absu = d.box(175, 110, 110, 80, "<b>|·| × P</b><br>magnitude<br>(sign kept)", B("green", size=10))
cmp_ = d.box(330, 105, 140, 95, "<b>Dual comparator × P</b><br>|x| ≥ τ<sub>2</sub> ?<br>|x| ≥ τ<sub>1</sub> ?", B("green", size=10))
thr = d.box(330, 215, 140, 38, "τ<sub>1</sub>, τ<sub>2</sub> registers (per layer)", B("blue", size=9))
enc = d.box(520, 110, 125, 80, "<b>Tier encoder</b><br>k ∈ {skip, 2 b, 4 b}<br>2-bit code", B("red", sw=2, size=10))
xram = d.box(700, 65, 160, 50, "<b>x RAM</b><br>INT8 × d<sub>in</sub>", B("yellow", size=10))
tram = d.box(700, 150, 160, 50, "<b>Tier-Map RAM</b><br>2 b × d<sub>in</sub>", B("yellow", size=10))
pop = d.box(905, 150, 150, 50, "<b>Group popcount</b><br>planned bytes / token", B("blue", size=10))
bud = d.box(1095, 150, 180, 50, "<b>Bandwidth-budget monitor</b><br>(optional) Δτ for next token", B("blue", size=9, dashed=True))

d.edge(xin, absu, "")
d.edge(absu, cmp_, "")
d.edge(thr, cmp_, "", kind="ctrl")
d.edge(cmp_, enc, "")
d.edge(xin, xram, "raw x", exit=(0.5, 0), entry=(0, 0.5), pts=[(67, 90)])
d.edge(enc, tram, "k<sub>j</sub>", exit=(1, 0.5), entry=(0, 0.5))
d.edge(tram, pop, "")
d.edge(pop, bud, "")
d.edge(bud, thr, "token-level QoS knob", kind="ctrl", exit=(0.5, 1), entry=(1, 0.5), pts=[(1185, 234)])

# ---------------- Planner band ----------------
d.box(150, 300, 1140, 300, "① Fetch Planner: turns the tier map into column requests + the group correction scalar", C("red", fill="#fff7f6"))
scan = d.box(700, 345, 160, 75, "<b>Group scanner</b><br>g, j counters<br>reads P tiers / cycle", B("green", size=10))
comp = d.box(905, 345, 170, 75, "<b>Non-skip compaction</b><br>priority encoder →<br>(j, k<sub>j</sub>)", B("red", sw=2, size=10))
rq = d.box(1115, 345, 160, 75, "<b>Request FIFO</b><br>(j, k<sub>j</sub>, group-end)<br>→ Coalescer (Fig. 6)", B("yellow", size=10))
sa = d.box(905, 470, 170, 95, "<b>Shift-add corrector</b><br>x<sub>j</sub>·(φ<sub>k</sub> − z)<br>2 b: −(x≪2 + x≪1)<br>4 b: −(x≪3)", B("green", size=10))
cg = d.box(1115, 480, 160, 75, "<b>C<sub>g</sub> accumulator</b><br>→ C<sub>g</sub> FIFO<br>→ Fold (Fig. 7)", B("yellow", size=10))

d.edge(tram, scan, "tiers", exit=(0.5, 1), entry=(0.5, 0))
d.edge(scan, comp, "")
d.edge(comp, rq, "")
d.edge(comp, sa, "(j, k<sub>j</sub>)", exit=(0.5, 1), entry=(0.5, 0))
d.edge(xram, sa, "x<sub>j</sub>", exit=(1, 0.5), entry=(0, 0.5), pts=[(882, 90), (882, 517)])
d.edge(sa, cg, "")

notes = ("<b>Design notes</b><br>"
         "• The plan is <b>exact</b>: x is fully known before W·x starts, so no sparsity predictor and no retraining "
         "(unlike Deja Vu-style predictors).<br>"
         "• The correction needs <b>no multiplier</b>: with z = 8 and φ ∈ {0, 2}, (φ − z) ∈ {−8, −6} is a shift-add.<br>"
         "• Each request already carries its length (k<sub>j</sub>/2 chunks), so the coalescer never re-reads the tier map.<br>"
         "• Throughput: P tiers in, ≤ R requests out per cycle. R = 2 is enough because one request moves ≥ 1 chunk "
         "(T/4 bytes = several DRAM beats).<br>"
         "• Planning layer n+1 overlaps the tail of layer n's fold; planning group g+1 overlaps fetching group g.")
d.box(165, 345, 515, 180, notes, B("white", size=10, align="left", valign="top", extra="spacingLeft=8;spacingTop=6;"))

d.save("../drawio/Fig5_ASE_and_Fetch_Planner.drawio")
print("ok")
