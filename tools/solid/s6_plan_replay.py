"""S6 - plan once, replay per tile: (a) matrix grid of one input group for one token, (b) Plan RAM, (c) replay loop, (d) coalescing rule."""
from s_common import *
import numpy as np
rng = np.random.default_rng(3)
D, GSZ, NT = 32, 16, 4                          # 32 columns shown, 2 scale groups of 16, 4 tiles
x = np.round(rng.laplace(0, 14, D)).astype(int); x[[5, 21]] = [70, -88]
v = np.abs(x); order = np.argsort(-v, kind="stable")
NHI, NANY = 4, 16                                 # M1 nested: B = (8*4 + 4*12)/32 = 2.5 b/w
tier = np.zeros(D, int); tier[order[:NANY]] = 1; tier[order[:NHI]] = 2
def runs(mask):
    out, j = [], 0
    while j < len(mask):
        if mask[j]:
            k = j
            while k < len(mask) and mask[k]: k += 1
            out.append((j, k - j)); j = k
        else: j += 1
    return out
plan = []
for g in range(D // GSZ):
    sl = slice(g * GSZ, (g + 1) * GSZ)
    plan.append(("SC", g, 1, ""))
    for s0, n in runs(tier[sl] >= 1): plan.append(("N0", g * GSZ + s0, n, ""))
    for s0, n in runs(tier[sl] == 2): plan.append(("N1", g * GSZ + s0, n, ""))
    plan[-1] = plan[-1][:3] + ("group_end",)
plan[-1] = plan[-1][:3] + ("group_end, last",)
d = Z("S6_Plan_Once_Replay", 1600, 1000)
COL = {0: SKIPC, 1: LOC, 2: HIC}
# ---------------- (a) matrix grid ----------------
d.zpanel(20, 60, 900, 430, "(a) One token, one input group (qkv, 4 tiles): the same column choice for every tile", tsize=15)
gx, gy, cw = 120, 120, 22
for j in range(D):
    d.zb(gx + j * (cw + 2) + (12 if j >= GSZ else 0), gy - 30, cw, 24, "", fill=COL[tier[j]])
d.zt(20, gy - 30, "tier", 12, w=90, align="right")
for t in range(NT):
    for j in range(D):
        base = gy + 6 + t * 62
        xx = gx + j * (cw + 2) + (12 if j >= GSZ else 0)
        if tier[j] == 0:
            d.zb(xx, base, cw, 56, "", fill="#f0f0f0")
        else:
            d.zb(xx, base, cw, 27, "", fill=MAROON)                       # N0 (P0 P1)
            d.zb(xx, base + 29, cw, 27, "", fill=("#a0526e" if tier[j] == 2 else "#f0f0f0"))   # N1
    d.zt(20, gy + 6 + t * 62 + 16, f"tile τ = {t}", 12, w=92, align="right")
d.zt(gx, gy + 6 + 4 * 62 + 4, "scale group g = 0 (16 columns shown)", 12, w=380)
d.zt(gx + GSZ * 24 + 12, gy + 6 + 4 * 62 + 4, "scale group g = 1", 12, w=380)
nb = int(((tier >= 1).sum() * 2 + (tier == 2).sum() * 2))
d.zt(40, 420, f"Per tile: {int((tier>=1).sum())} of {D} columns read N0 (P0 P1), {int((tier==2).sum())} also read N1 (R0 R1) → {nb} chunks of 256 B "
     f"instead of {2*D} (dense INT4) or {4*D} (INT8) · B = 2.5 b/w", 12, w=860, align="left", h=40)
legend(d, 40, 462, [(MAROON, "N0 chunk pair fetched"), ("#a0526e", "N1 chunk pair fetched"), ("#f0f0f0", "not fetched"), (HIC, "hi"), (LOC, "lo"), (SKIPC, "skip")], size=11)
# ---------------- (b) plan RAM ----------------
d.zpanel(960, 60, 620, 430, "(b) Plan RAM, written once per token per group", tsize=15)
hdr = ("#", "region", "start col", "ncols", "flags")
ws = (40, 90, 100, 80, 200)
for k, (h, w) in enumerate(zip(hdr, ws)):
    d.zb(985 + sum(ws[:k]), 85, w - 3, 26, h, fill=BLACK, size=12, bold=True)
rowsN = min(len(plan), 12)
for i, (reg, st, n, fl) in enumerate(plan[:rowsN]):
    f = {"SC": "#c47f99", "N0": MAROON, "N1": "#a0526e"}[reg]
    vals = (str(i), reg, (f"g = {st}" if reg == "SC" else str(st)), ("1 KB" if reg == "SC" else str(n)), fl)
    for k, (c, w) in enumerate(zip(vals, ws)):
        d.zb(985 + sum(ws[:k]), 114 + i * 26, w - 3, 23, c, fill=(f if k == 1 else "#f2f2f2"), fc=("#ffffff" if k == 1 else "#000000"), size=11)
if len(plan) > rowsN:
    d.zt(985, 114 + rowsN * 26, f"… {len(plan) - rowsN} more entries ({len(plan)} in total)", 11, w=400, align="left")
d.zt(985, 440, "Per group: SC entry, then N0 runs, then N1 runs. Runs never cross a group, so the lanes can swap "
     "accumulator banks at group_end.", 12, w=580, align="left", h=40)
# ---------------- (c) replay loop ----------------
d.zpanel(20, 540, 900, 440, "(c) Replay loop (one plan → every tile)", tsize=15)
A = d.zb(60, 590, 210, 60, "start: τ = 0, e = 0", fill=BLACK, size=14)
B = d.zb(330, 590, 250, 60, "read entry e from Plan RAM", fill=ORANGE, size=13)
C = d.zb(640, 590, 250, 60, "AGU: base_region + τ·stride\n+ start·512 (SC: g·1024)", fill=ORANGE, size=12)
E = d.zb(640, 700, 250, 60, "split at 4 KB → AXI INCR bursts\n(≤ 256 beats, ≤ 4 outstanding)", fill=TEAL, size=12)
F = d.zb(330, 700, 250, 60, "router: SC → scale buffer\nN0 / N1 → lanes (1 beat / cycle)", fill=CRIMSON, size=12)
G = d.diamond(355, 790, 200, 70, "group_end?", size=13)
H = d.zb(640, 796, 250, 58, "swap acc banks;\n4 DSPs drain the old bank", fill=CRIMSON, size=12)
I = d.diamond(380, 888, 150, 68, "last entry?", size=13)
K = d.zb(60, 690, 210, 54, "τ += 1, e = 0\n(same plan)", fill=BLACK, size=13)
J = d.diamond(90, 790, 150, 70, "last tile?", size=13)
L = d.zb(60, 895, 210, 60, "FLUSH → DONE\n(bs.wait returns)", fill=PURPLE, size=13)
d.zline(A, "r0", B, "l0", sw=2); d.zline(B, "r", C, "l", sw=2); d.zline(C, "b", E, "t", sw=2); d.zline(E, "l", F, "r", sw=2)
d.zline(F, "b", G, "t", sw=2); d.zline(G, "r", H, "l", sw=2, label="yes"); d.zline(G, "b", I, "t", sw=2, label="no")
d.zline(H, "b", I, "r", pts=[(765, 922)], sw=1.5)
d.zline(I, "l", B, "l1", pts=[(300, 922), (300, 632)], sw=1.5)
d.zt(304, 860, "no:\ne += 1", 12, w=50, h=34, align="left")
d.zline(I, "b", J, "r", pts=[(455, 972), (268, 972), (268, 825)], sw=1.5, label="yes")
d.zline(J, "t", K, "b", sw=2, label="no")
d.zline(K, "r", (300, 717), None, sw=1.5, arrow=False)
d.zline(J, "b", L, "t", sw=2, label="yes")
# ---------------- (d) coalescing rule ----------------
d.zpanel(960, 540, 620, 440, "(d) Coalescing: merge gaps ≤ Θ columns (default Θ = 0)", tsize=15)
pat = [1, 1, 0, 1, 1, 1, 0, 0, 1, 0, 1, 1]
for row, (theta, lab) in enumerate(((0, "Θ = 0"), (1, "Θ = 1"))):
    yy = 600 + row * 110
    d.zt(975, yy + 6, lab, 14, w=60, bold=True)
    merged = list(pat)
    if theta:
        for j in range(1, len(pat) - 1):
            if pat[j] == 0 and pat[j - 1] and pat[j + 1]: merged[j] = 2
    for j, m in enumerate(merged):
        d.zb(1045 + j * 40, yy, 36, 34, "", fill=(MAROON if m == 1 else (ORANGE_L if m == 2 else "#f0f0f0")))
    rr = runs([m > 0 for m in merged]); extra = merged.count(2)
    for s0, n in rr:
        d.box(1043 + s0 * 40, yy - 3, n * 40, 40, "", "rounded=1;arcSize=20;html=1;fillColor=none;strokeColor=#000000;strokeWidth=2;")
    d.zt(1045, yy + 44, f"{len(rr)} runs · {sum(pat)} needed columns" + (f" + {extra} promoted (paid 1:1 in bytes)" if extra else ""), 12, w=500, align="left")
d.zb(975, 830, 590, 130, "Rule from Run 3 [sim, Ramulator 2.1]: on DDR3 ×16 time = bytes, so a merged gap only adds time "
     "(Θ = 2: 0.500 → 0.621 of dense). Θ > 0 only if N_txn · t_issue > T_DRAM, i.e. small chunks on a wide bus. "
     "Θ is calibrated at boot; PROMO_EN turns the extra bytes into precision.", fill="#f2f2f2", fc="#000000", size=12, extra="align=left;spacingLeft=10;spacingRight=10;")
d.save(OUT + "S6_Plan_Once_Replay.drawio"); print("ok", len(plan), plan[:6], tier.tolist())
