"""S6 v2 (Run 12): "plan once, replay per tile" redrawn in reference format F4 (loop / agent flow, Zafri Fig 3.2), KV260 version.
Environment (long-dashed box): the stacked q;k;v matrix of layer 0 in DDR4, 4 row tiles, 1024 input columns.
Agent (drawn icon) = planner + dispatcher; environment icon (maze) = the 4 replay slices on HP0-3.
State / Reward / Actions loop drawn with thin lines: state = free slice + next unit + partial-y parity, actions = claim the next
unit (look-ahead claim, Run 9) and issue 16-beat reads, feedback = beats, group_end -> drain, tile done -> reduce.
Before -> after grids of small squares use REAL data: the tier map of the Run-8 vector case real_L0_qkv_N30 (layer 0 qkv,
N3.0, token 0; columns 0-127 = scale group 0) and its 240 plan entries; the same plan is replayed for all tiles.
Embedded plot: the real Run-9 slice timeline (R9_5). Numbers: Run 8 (slice efficiency), Run 9 (O = 16, reduce 4 rows/cycle)."""
import os, sys, json
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "drawio")); from zref import *
V = os.path.join(ROOT, "sim", "2026-12-06_run8_golden_vectors", "vectors", "real_L0_qkv_N30")
rd = lambda f: [int(l, 16) for l in open(os.path.join(V, f)).read().split("\n")[1:] if l.strip()]
tiers = rd("tiers.hex"); plan = rd("plan.hex"); ex = json.load(open(os.path.join(V, "expected.json")))
g0 = [(w >> 30) & 3 for w in plan if ((w >> 18) & 0xFFF) < 128 or ((w >> 30) & 3) == 0 and ((w >> 18) & 0xFFF) == 0]
d = ZR("S6v2_Replay_KV260_F4", 1600, 1080)
d.zt(20, 8, "S6 v2 · Plan once per token, replay per tile (KV260, 4 slices) — reference format F4 (loop / agent flow)", 20, w=1500, align="left", bold=True)
# ---------------- environment: DDR4 with the stacked matrix
d.ob(30, 70, 420, 520, "", fill="none", dashed="10 6", sw=1.5)
d.zt(40, 44, "Environment: DDR4 (BitSieve region)", 15, w=400, align="left", bold=True)
d.stack3d(70, 130, 240, 120, n=4, dx=14, dy=-14, fill="#fbf3b0", stroke="#9a9a9a", label="", back_dashed=True)
d.zt(70, 160, "layer 0  q;k;v  (4096 × 1024)\n4 row tiles τ = 0…3\n(Run-8 vector case: first 2 tiles)", 13, w=240, h=60)
d.grid(80, 290, 8, 32, cell=8, gap=1, color=lambda r, c: "#23407a" if (r + c) % 3 else "#6d86b5")
d.zt(80, 370, "N0 planes P0/P1 · N1 planes R0/R1 · 1 KB scale bursts\n(column-major chunks, 256 B per plane per tile)", 12, w=360, h=40, align="left")
d.ob(60, 430, 360, 140, "per tile τ the AGU only changes the tile offset:\naddr = base + τ·(d_in·512) + start_col·512\n\nsame plan entries, same column set,\nsame scale-group units → no re-planning", fill="#ffffff", size=13)
# ---------------- agent + slices loop
AG = d.ob(560, 120, 76, 76, ""); d.icon_agent(566, 126, 64)
d.zt(520, 200, "Planner + dispatcher\n(Plan RAM, 4096 entries)", 13, w=160, h=36)
EN = d.ob(560, 380, 76, 76, ""); d.icon_maze(566, 386, 64)
d.zt(500, 460, "4 replay slices on HP0…HP3\n(AGU · router · 64 lanes · 4-DSP drain)", 13, w=200, h=40)
d.tl(EN, "l", AG, "l", pts=[(500, 418), (500, 158)], sw=1.5)
d.zt(508, 240, "State\n· a slice is free\n· next unit (scale group)\n· partial-y parity τ mod 2", 12, w=150, h=80, align="left")
d.tl(AG, "r", EN, "r", pts=[(700, 158), (700, 418)], sw=1.5)
d.zt(706, 236, "Actions\n· claim next unit\n  (look-ahead: when its last\n  read is issued, Run 9)\n· issue 16-beat reads,\n  ≤ 16 outstanding", 12, w=190, h=100, align="left")
d.zt(706, 350, "Feedback\n· group_end → drain (256 cyc)\n· tile done → reduce\n  4 rows/cycle", 12, w=190, h=70, align="left")
d.tl((600, 510), None, (950, 345), None, pts=[(600, 525), (925, 525), (925, 345)], sw=1.2, label="replay every tile", size=11)
# ---------------- before -> after grids (real data)
d.zt(950, 44, "Before → after (real: layer 0 q;k;v, N3.0, token 0)", 15, w=620, align="left", bold=True)
col = {0: "#ffffff", 1: "#6d86b5", 2: ORANGE}
d.grid(960, 90, 8, 16, cell=12, gap=2, color=lambda r, c: col[tiers[r * 16 + c]], stroke="#bbbbbb")
d.zt(950, 210, f"tier map, scale group 0 (128 columns)\norange hi (N_hi = {ex['N_hi']}), blue lo, white skip", 12, w=260, h=36, align="left")
d.tri((1195, 140), (1240, 140), "")
rc = {0: "#fbf3b0", 1: "#6d86b5", 2: ORANGE}
d.grid(1250, 90, 6, 40, cell=7, gap=2, color=lambda r, c: rc[(plan[r * 40 + c] >> 30) & 3], stroke="#bbbbbb")
d.zt(1250, 150, f"{ex['stats']['entries']} plan entries for the whole matrix\n(yellow SC, blue N0 runs, orange N1 runs)", 12, w=330, h=36, align="left")
d.ob(1250, 200, 330, 60, f"8 units (one per scale group) × {ex['n_tiles']} tiles\n= {ex['stats']['axi_txn']} AXI pieces, {ex['stats']['beats']:,} beats, bit-exact [meas, Run 8]", fill="#ffffff", size=12)
# loop over tiles
d.ob(950, 290, 630, 110, "", fill="none", dashed="2 3", sw=1.2)
for k in range(4):
    d.stack3d(975 + k * 150, 318, 110, 52, n=2, dx=5, dy=-5, fill=("#dae8f5" if k % 2 == 0 else "#fdf2c4"), label=f"replay tile τ = {k}\npartial-y buffer {k % 2}", back_dashed=True, size=11)
for k in range(3): d.tri((1088 + k * 150, 344), (1120 + k * 150, 344), "")
d.zt(960, 375, "for τ = 0 … n_tiles − 1: the SAME plan; no barrier between tiles (Run 8), slices wait only at the end of the matrix", 11, w=620, h=24, align="left")
d.arc((1560, 300), (975, 300), (1270, 255), sw=1.2)
# ---------------- embedded real plot + numbers
d.image(30, 610, 1000, 400, os.path.join(ROOT, "sim", "2026-12-07_run9_cycle_model", "R9_5_timeline.png"))
d.ob(1050, 430, 530, 390, "", fill="#ffffff")
d.zt(1060, 440, "Why plan once and replay", 15, w=500, align="left", bold=True)
txt = ("• The tier choice depends only on x (one per token per input group),\n  so pass 1 + scan + pass 2 + planning run once and every row tile\n  reuses the plan: qkv 4 tiles, o 1, gate;up 6, down 1, LM head 149.\n\n"
       "• Dynamic group dispatch: a unit = one scale group's SC + N0 + N1\n  entries; the first free slice claims the next unit, across tiles.\n\n"
       "• Slice efficiency at N3.0: 90.8 % with a per-tile barrier →\n  97.1 % without it [sim, Run 8]. Port utilisation 0.94 [sim, Run 9].\n\n"
       "• 16 outstanding 256-B reads per HP port hold 0.90 of the ideal up to\n  800 ns latency [sim, Run 9].\n\n"
       "• Run 12: the same read path passes bit-exact under randomised AXI\n  back-pressure (random ARREADY, latency, RVALID gaps, RREADY) in a\n  clocked Icarus testbench, all 7 vector cases [sim].")
d.zt(1062, 470, txt, 12.5, w=515, h=330, align="left")
d.zt(30, 1020, "Figure S6 v2 (format F4, loop / agent flow). The planner turns one token's tier map into a group-ordered plan once; the dispatcher hands scale-group units to whichever of the 4 slices is free, "
     "and every row tile replays the same plan with only the tile offset changed. Grids: real Run-8 tier map and plan; plot: real Run-9 slice timeline (layer 13, N3.0).", 12, w=1550, align="left", h=50)
d.save(os.path.join(ROOT, "diagrams", "solid_v2", "S6v2_Replay_KV260_F4.drawio")); print("ok")
