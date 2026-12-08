"""S4 v2 (Run 11): budget-exact tiering (C1) redrawn in reference format F5 (decision + system composite, Zafri Fig 3.3)
with an F3-style embedded real plot (the tier-coloured log-bin histogram of a real Qwen3-0.6B activation, R11_6).
Left dotted panel: bracketed x -> |x| -> log-bin, the 15-bin histogram and the top-down scan (worked example with the real
numbers of sim/2026-12-08_run11_vu_token/hist_example.json, scan by the A3.1 golden model). Two white diamonds with maroon
outlines (hi test, any test) branch to refine / base / skip, into the teal chassis with orange engine squares (planner ->
replay slices); orange dotted side panel with the lane adder trees (acc0 / acc1) and a big black arrow to the plan.
usage (repo root): python3 tools/solid_v2/s4_tiering_f5.py -> diagrams/solid_v2/S4v2_Tiering_KV260_F5.drawio"""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); sys.path.insert(0, os.path.join(ROOT, "model", "golden"))
from zref import *
import numpy as np, bitsieve_a3 as A
SIM = os.path.join(ROOT, "sim", "2026-12-08_run11_vu_token"); ex = json.load(open(os.path.join(SIM, "hist_example.json")))
h = np.array(ex["hist"]); bh, rh = A.budget_scan(h, ex["Nh"]); ba, ra = A.budget_scan(h, ex["Na"])
EDGE = [0, 1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128]
OUT = os.path.join(ROOT, "diagrams", "solid_v2"); os.makedirs(OUT, exist_ok=True)
d = ZR("S4v2_Tiering_KV260_F5", 1700, 1120)
d.zt(20, 6, "Budget-exact tiering (C1): one pass over x picks skip / 4-bit / 8-bit for every column under an exact byte budget", 20, w=1650, align="left", bold=True)
X, Y = 20, 60
# ---- dotted panel: x -> bins -> histogram -> scan
d.ob(X, Y, 520, 600, "", fill="none", dashed="2 3", sw=1.5)
d.zt(X + 10, Y + 8, "front-end, once per token per input group", 13, w=500, bold=True)
d.zt(X + 10, Y + 40, "x (INT8, d_in)", 12, w=120); d.bmatrix(X + 30, Y + 66, 1, 16, cell=10, gap=2, color="#c8174e",
     hi={(0, 2), (0, 9), (0, 13)})
d.zt(X + 230, Y + 62, "→ |x| = (x ⊕ s) + s\n→ bin = 2e + m (log2 with\n    one mantissa bit)", 12, w=280, h=60, align="left")
d.ob(X + 20, Y + 140, 480, 46, "pass 1: 15-bin histogram, 4 columns/cycle (Run 11: or filled\nby the VU while it quantises x, 16 columns/cycle)", size=11, align="left", extra="spacingLeft=6;")
d.image(X + 10, Y + 200, 500, 265, os.path.join(SIM, "R11_6_histogram.png"))
d.ob(X + 20, Y + 475, 480, 115, f"scan, top-down from bin 14 (15 cycles), worked example [meas]:\nN_hi = {ex['Nh']} → bins ≥ {EDGE[bh]} taken whole, r_hi = {rh} of bin ≥ {EDGE[bh-1]}\n"
     f"N_any = {ex['Na']} → bins ≥ {EDGE[ba]} taken whole, r_any = {ra} of bin ≥ {EDGE[ba-1]}\nresult: {ex['hi']} refine · {ex['lo']} base · {ex['skip']} skip = 3.00 b/w exactly",
     size=11, align="left", extra="spacingLeft=6;", fill="#ffffff")
# ---- diamonds
D1 = d.odiamond(X + 580, Y + 120, 200, 160, "bin > b_hi, or bin = b_hi\nand admit_hi < r_hi ?", size=13)
D2 = d.odiamond(X + 580, Y + 360, 200, 160, "bin > b_any, or bin = b_any\nand admit_any < r_any ?", size=13)
d.tl((X + 520, Y + 200), None, D1, "l", sw=1.4)
d.tl(D1, "b", D2, "t", sw=1.2, label="no", size=12)
SK = d.ob(X + 605, Y + 570, 150, 50, "skip: no bytes", size=12)
d.tl(D2, "b", SK, "t", sw=1.2, label="no", size=12)
R1 = d.ob(X + 830, Y + 170, 170, 60, "refine (8 b):\nP0 P1 R0 R1", size=12, fill="#ffffff", stroke=ORANGE, sw=2)
B1 = d.ob(X + 830, Y + 410, 170, 60, "base (4 b):\nP0 P1", size=12, fill="#ffffff", stroke=TEAL_D, sw=2)
d.tl(D1, "r", R1, "l", sw=1.4, label="yes", size=12, color="#c8174e"); d.tl(D2, "r", B1, "l", sw=1.4, label="yes", size=12, color="#1d8c2a")
# ---- chassis
m = d.zchassis(X + 1050, Y + 120, 280, 400, cpu="PicoRV32 + VU", engine="BitSieve", engine_n=6)
d.tl(R1, "r", (X + 1046, Y + 200), None, sw=1.5, color="#c8174e"); d.tl(B1, "r", (X + 1046, Y + 440), None, sw=1.5, color="#1d8c2a")
d.zt(X + 1050, Y + 530, "planner: one plan per group,\nreplayed for every 1024-row tile\nby the 4 slices (KV260)", 12, w=280, h=60)
# ---- orange dotted side panel
SX = X + 1360
d.ob(SX, Y, 300, 600, "", fill="none", stroke=ORANGE, dashed="2 3", sw=1.5)
d.zt(SX + 10, Y + 8, "lanes (64 per slice)", 13, w=280, bold=True, color=ORANGE)
d.adder_tree(SX + 30, Y + 50, levels=3, d=18, dx=26)
d.zt(SX + 10, Y + 205, "acc0 ← P0, P1 (INT4 t)\nacc1 ← R0, R1 (residual r)\na = (acc0 ≪ 4) + acc1", 12, w=280, h=60)
d.barrow((SX + 150, Y + 290), (SX + 150, Y + 370), width=26)
d.zt(SX + 10, Y + 385, "y = s_x · S_i · Σ_g s8 · a / 16", 13, w=280)
d.ob(SX + 30, Y + 440, 240, 120, "bytes per token are fixed by\n(N_hi, N_any) alone:\nthe same for every token\n→ deterministic latency", size=12)
# ---- bottom strip: why budget-exact
d.ob(20, 690, 1640, 310, "", fill="#ffffff")
d.zt(30, 696, "What the scan guarantees and what it costs (A3.1 + Runs 6–11)", 15, w=1600, align="left", bold=True)
rows = ["• Exact budget: N_hi and N_any columns per token, never more (descriptor w7, 13-bit counts); GRINQH-style thresholds give 2.01–2.22 b for a 2 b target (Run 5).",
        "• Near-exact ranking: the log-bin scan equals exact top-k selection in KL (Run 6: 1.570 vs 1.589 at 2 b/w); only the boundary bin is cut in column order.",
        "• Cost: pass 1 = d_in / 4 cycles + 15-cycle scan per matrix (2.3 % of an N3.0 token, Run 9); with the Run-11 fused histogram, only the 15-cycle scan stays exposed.",
        "• Quality (real Qwen3-0.6B, Run 6/7): N3.0 KL 0.216 vs dense INT4 0.437 at 25 % fewer bytes; the same scan drives the two-pass LM head screen (Run 10).",
        f"• This example (layer 14 gate;up, token 0): {ex['skip']} of 1024 columns skipped, {ex['hi']} refined; the refine set is the few large-|x| columns, where a weight error costs the most output error."]
for k, s in enumerate(rows): d.zt(40, 730 + k * 52, s, 13, w=1600, h=46, align="left")
d.zt(20, 1035, "Figure S4 v2 (format F5, decision + system composite, with an F3-style embedded real plot). The budget-exact tier decision of the BitSieve front-end on the KV260: "
     "histogram → scan → two admit tests per column → refine / base / skip → plan, replayed by the slices.", 12, w=1650, h=50, align="left")
d.save(os.path.join(OUT, "S4v2_Tiering_KV260_F5.drawio")); print("ok", bh, rh, ba, ra)
