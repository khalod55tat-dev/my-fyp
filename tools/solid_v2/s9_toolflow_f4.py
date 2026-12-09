"""S9 v2 (Run 14): the offline toolflow redrawn in reference format F4 (loop / agent flow, Zafri Fig 3.2), with the Run 5-14
additions (BACKLOG diagram item: storage cap, low-bit floor, pluggable quantiser with RTN for M1).
Environment (long-dashed box): the Qwen3-0.6B checkpoint + calibration text (wiki windows 8-23) + held-out text (wiki + code).
Agent (drawn icon) = the allocator; State / Reward / Actions loop with thin lines: state = probe-calibrated KL model
(28 block probes x per-matrix proxy, Run 7), actions = one plan per matrix (mode, N_hi, N_any) from the exact 2-D knapsack
(fetch budget B + storage cap), reward = held-out KL of the joint run (keep uniform unless per-layer wins, low-bit floor).
Before -> after: real Run-7 plots (probe heat map, the 3.5 b/w per-layer plan). Below: quantiser -> packer -> DRAM image +
descriptors -> golden model -> vectors -> SV testbenches + CI (Run 14). Numbers: Run 7 results_run7.json [meas]."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
R7 = os.path.join(ROOT, "sim", "2026-12-06_run7_qwen3_perlayer"); r = json.load(open(os.path.join(R7, "results_run7.json")))
kl = lambda k: (r[k]["kl_h1"], r[k]["kl_code"])
d = ZR("S9v2_Toolflow_F4", 1600, 1120)
d.zt(20, 8, "S9 v2 · Offline toolflow: allocate → quantise → pack → verify (KV260) — reference format F4 (loop / agent flow)", 20, w=1560, align="left", bold=True)
# ---------------- environment
d.ob(30, 70, 430, 470, "", fill="none", dashed="10 6", sw=1.5)
d.zt(40, 44, "Environment: model + text (software, real weights)", 15, w=420, align="left", bold=True)
d.stack3d(70, 120, 230, 90, n=4, dx=12, dy=-12, fill="#fbf3b0", stroke="#9a9a9a", back_dashed=True,
          label="Qwen3-0.6B (safetensors, GitHub\nrelease asset) · 28 layers ×\nqkv · o · gate;up · down = 112 matrices")
d.ob(60, 250, 370, 80, "calibration text: WikiText-2 windows 8–23\n(2 048 tokens, disjoint from evaluation)\nGPTQ Hessians + 28 block probes", size=13)
d.ob(60, 345, 370, 80, "held-out evaluation: wiki H1 windows + 4 numpy-\nsource code windows (domain shift)\nmetric: KL to FP · top-1 · PPL", size=13)
d.ob(60, 440, 370, 80, "numpy forward pass (model/qwen3np.py) with the\nhardware datapath: INT8 x, G = 128, Ckt-1 scan,\nbudget-exact tiers (model/golden)", size=13)
# ---------------- agent loop
AG = d.ob(590, 110, 76, 76, ""); d.icon_agent(596, 116, 64)
d.zt(540, 190, "Allocator (agent)", 14, w=180, bold=True)
EN = d.ob(590, 400, 76, 76, ""); d.icon_maze(596, 406, 64)
d.zt(520, 480, "joint run on the\nenvironment (all 112 matrices)", 13, w=220, h=40)
d.tl(EN, "l", AG, "l", pts=[(545, 438), (545, 148)], sw=1.5)
d.zt(553, 226, "State\n· KL model: c[block, group]\n  × per-matrix proxy (Run 7)\n· bytes, stored b/w\n  per option", 12, w=170, h=100, align="left")
d.zt(553, 330, "Reward\n· held-out KL (H1 + code)", 12, w=170, h=40, align="left")
d.tl(AG, "r", EN, "r", pts=[(740, 148), (740, 438)], sw=1.5)
d.zt(748, 210, "Actions (exact 2-D knapsack)\n· one option per matrix:\n  M1 nested N3.0 … N5.0,\n  M0 S2.0 … S3.5\n· fetch budget B (b/w)\n· storage cap (A7-Lite 5 b/w;\n  none on the KV260)", 12, w=200, h=140, align="left")
d.ob(748, 360, 200, 105, "Rules (Runs 5–7)\n· low-bit floor: no M0 < 3 b/w at B ≥ 3\n· keep uniform unless per-layer\n  wins on held-out text\n· 2-fold held-out check", size=11, fill=P_ORANGE_L, align="left", extra="spacingLeft=6;")
# ---------------- before -> after (real Run-7 plots)
d.zt(980, 44, "Before → after (real Qwen3-0.6B, Run 7)", 15, w=600, align="left", bold=True)
d.image(980, 72, 290, 272, os.path.join(R7, "R7_emb_probe_heat.png"))
d.tri((1275, 200), (1305, 200), "")
d.image(1310, 72, 270, 304, os.path.join(R7, "R7_emb_plan35.png"))
u35, p35 = kl("U|N3.5"), kl("F2|floor|B3.5"); u30 = kl("U|N3.0"); i4 = kl("U|I4")
d.ob(980, 390, 600, 150, f"held-out KL, wiki H1 / code [meas, Run 7]:\n"
     f"dense INT4 {i4[0]:.3f} / {i4[1]:.3f}  ·  uniform N3.0 {u30[0]:.3f} / {u30[1]:.3f} (the 3.0 b/w plan)\n"
     f"uniform N3.5 {u35[0]:.3f} / {u35[1]:.3f}  →  per-layer 3.5 b/w with the floor {p35[0]:.3f} / {p35[1]:.3f}\n"
     "at 3.0 b/w the floored allocator returns uniform N3.0 (per-layer lost on held-out text)\n"
     "cap 5 b/w (A7-Lite): keep the per-type plan", size=12, align="left", extra="spacingLeft=8;")
# ---------------- pipeline to the board
d.ob(30, 580, 1550, 250, "", fill="none", dashed="2 3", sw=1.2)
d.zt(40, 586, "After the loop: one deterministic pipeline per model (offline, Python) → files the RTL and the board consume", 14, w=1000, align="left", bold=True)
steps = [("Quantiser (pluggable)\nRTN t for M1 planes\n(GPTQ breaks the residual\nnibble: r clips 22–31 %);\nGPTQ only for M0 / M3", "#ffffff"),
         ("Packer\nN0 · N1 · SC regions, 4 KB\naligned; stacked input groups;\nLM head: one super-scale\n(Run 12) + row-major copy", "#ffffff"),
         ("DRAM image (.bin)\n+ 32-B descriptors\n(w7 exact budgets,\ntopk_en / gumbel_en /\nblk_en)", "#fbf3b0"),
         ("Golden model\nmodel/golden/bitsieve_a3.py\nblock by block, same widths\n(Run 8 → Run 14: Gumbel\nunit, block-refine AGU)", P_ORANGE_L),
         ("$readmemh vectors\nRun 8 / 12 / 14 cases\n(real Qwen3 data +\nsynthetic edge cases)", "#ffffff"),
         ("SV testbenches + CI\nIcarus: Run-12 regression,\nRun-14 kit; GitHub Actions\n(scripts/ci_sv.sh, 13 + 10\nchecks); RTL from ~12 Dec", P_ORANGE_L)]
for k, (t, f) in enumerate(steps):
    d.stack3d(55 + k * 255, 640, 215, 150, n=2 if k in (2, 4) else 1, dx=6, dy=-6, fill=f, label=t, size=12, back_dashed=True)
    if k < 5: d.tri((272 + k * 255, 715), (305 + k * 255, 715), "")
d.arc((1450, 640), (1450, 545), (1510, 590), sw=1.2)
d.zt(1150, 548, "board counters (bs.stat) close the loop in Week 6", 11, w=280, h=20, italic=True)
# ---------------- notes
d.ob(30, 850, 1550, 150, "", fill="#ffffff")
d.zt(40, 856, "What changed since S9 (A2 era)", 14, w=600, align="left", bold=True)
d.zt(42, 880, "• Main board KV260 (A3.1): no storage cap; the A7-Lite keeps the 5 b/w cap and block refine for the head (Run 13).\n"
     "• The allocator is probe-calibrated with a low-bit floor and a keep-uniform rule (Run 7); at the thesis point (3.0 b/w) it returns uniform N3.0.\n"
     "• The quantiser is pluggable but RTN is required for nested planes; dense-INT4 GPTQ is reported as the strongest 4-bit baseline (with its out-of-domain score).\n"
     "• The golden model, not the accuracy model, is now the contract: every RTL block has a function, vectors and an SV check; CI runs them on every push (Run 14).", 12.5, w=1520, h=100, align="left")
d.zt(30, 1012, "Figure S9 v2 (format F4, loop / agent flow). The allocator (agent) proposes one plan per matrix from a probe-calibrated KL model, the joint run on real Qwen3-0.6B weights returns the "
     "held-out KL, and the rules (floor, keep-uniform, cap) decide; the chosen plan then goes through the quantiser, packer, golden model and vectors to the SV testbenches. Plots: real Run-7 probes and plan.", 12, w=1550, align="left", h=50)
d.save(os.path.join(ROOT, "diagrams", "solid_v2", "S9v2_Toolflow_F4.drawio")); print("ok")
