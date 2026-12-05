"""S4 - budget-exact tiering, worked example (golden-model functions; 16 columns, mode M1, N_hi = 3, N_any = 10)."""
from s_common import *
import numpy as np
EDGE = [0, 1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128]
def lod_bin(v):
    if v == 0: return 0
    e = v.bit_length() - 1; m = 1 if e == 0 else (v >> (e - 1)) & 1; return 2 * e + m
x = [12, -3, 45, 0, -7, 100, 5, -18, 2, 33, -60, 9, -1, 24, -6, 17]
b = [lod_bin(abs(t)) for t in x]; h = [b.count(k) for k in range(15)]
def scan(N):
    cum = 0
    for bb in range(14, -1, -1):
        if cum + h[bb] > N: return bb, N - cum
        cum += h[bb]
    return -1, 0
def mask(N):
    bb, r = scan(N); adm = 0; out = []
    for t in b:
        ok = t > bb or (t == bb and adm < r); adm += (t == bb and ok); out.append(ok)
    return out
HI, AN = mask(3), mask(10)
tier = ["hi" if a else ("lo" if c else "skip") for a, c in zip(HI, AN)]
COL = {"hi": HIC, "lo": LOC, "skip": SKIPC}
d = Z("S4_Budget_Exact_Tiering", 1600, 1000)
# ---------------- (a) pass 1 ----------------
d.zpanel(20, 60, 760, 400, "(a) Pass 1: |x| → log-bin (one token, d = 16 shown)", tsize=15)
x0, base = 60, 360
for j, (v, t) in enumerate(zip(x, tier)):
    hgt = max(3, abs(v) * 2.4)
    d.zb(x0 + j * 44, base - hgt, 34, hgt, "", fill=COL[t])
    d.zt(x0 + j * 44 - 4, base + 4, str(v), 12, w=42)
    d.zb(x0 + j * 44 + 2, base + 28, 30, 22, str(b[j]), fill=BLACK, size=11)
    d.zt(x0 + j * 44 - 4, base - hgt - 20, f"j{j}", 10, w=42, color=GREY)
d.zt(30, base + 4, "x", 12, w=24, italic=True); d.zt(22, base + 28, "bin", 12, w=36)
d.zt(400, 72, "bin = 0 if |x| = 0, else 2e + m (e = leading one, m = next bit)\nedges 0 1 2 3 4 6 8 12 16 24 32 48 64 96 128", 12, w=370, align="left", h=34)
# ---------------- (b) histogram + scan ----------------
d.zpanel(820, 60, 760, 400, "(b) Histogram + top-down scan (15 cycles)", tsize=15)
hx, hb = 880, 330
bhi, rhi = scan(3); bany, rany = scan(10)
cum = 0; cums = {}
for k in range(14, -1, -1):
    cum += h[k]; cums[k] = cum
for k in range(15):
    xx = hx + (14 - k) * 46
    f = HIC if k > bhi else (LOC if k > bany else SKIPC)
    if k == bhi: f = HIC
    if k == bany: f = LOC
    for c in range(h[k]):
        d.zb(xx, hb - (c + 1) * 46, 36, 42, "", fill=f)
    if k in (bhi, bany) and h[k] == 2:
        d.zb(xx, hb - 92, 36, 42, "", fill=(LOC if k == bhi else SKIPC))   # the second item is not admitted
    d.zt(xx - 4, hb + 4, str(k), 12, w=44)
    d.zt(xx - 4, hb + 24, str(cums[k]), 11, w=44, color=TEAL_D)
d.zt(822, hb + 4, "bin", 12, w=50); d.zt(822, hb + 24, "cum", 11, w=50, color=TEAL_D)
d.zt(hx - 60, 106, "scan ←  from bin 14 downwards, cum += hist[b]", 12, w=420, align="left")
d.barrow((hx + 14 * 46 + 30, 140), (hx, 140), width=12)
for k, N, r, lab, col in ((bhi, 3, rhi, "N_hi = 3", HIC), (bany, 10, rany, "N_any = 10", ORANGE)):
    xx = hx + (14 - k) * 46
    d.zline((xx + 18, 160), None, (xx + 18, hb - 95), None, color=col, sw=2.5)
    d.zt(xx + 12 - 236, 165 + (0 if k == bhi else 30), f"{lab}: boundary bin {k}, admit r = {r}", 12, w=230, color=col, bold=True, align="right")
d.zt(830, 400, "Exactly N_hi columns become hi and N_any become non-skip: bins above the boundary are taken whole; inside the boundary bin "
     "the first r columns in column order are admitted (admit counter).", 12, w=740, align="left", h=46)
# ---------------- (c) pass 2: tier map + planes ----------------
d.zpanel(20, 520, 1000, 440, "(c) Pass 2 (column order): tier map, admit counters, planes to fetch", tsize=15)
cx, cy = 140, 560
for j, t in enumerate(tier):
    xx = cx + j * 52
    d.zt(xx, cy, f"j{j}", 11, w=46, color=GREY)
    d.zb(xx, cy + 22, 46, 34, t, fill=COL[t], fc=("#ffffff" if t != "skip" else "#444444"), size=12)
    planes = {"hi": ["P0", "P1", "R0", "R1"], "lo": ["P0", "P1"], "skip": []}[t]
    for p in range(4):
        lab = planes[p] if p < len(planes) else ""
        d.zb(xx + 6, cy + 70 + p * 30, 34, 26, lab, fill=(MAROON if p < 2 and lab else ("#a0526e" if lab else "#efefef")), size=10)
d.zt(30, cy + 26, "tier", 13, w=100, align="right"); d.zt(30, cy + 100, "N0 chunks", 12, w=100, align="right"); d.zt(30, cy + 160, "N1 chunks", 12, w=100, align="right")
notes = [(2, "bin 10 = b_hi\nadmit_hi 0→1 ✓"), (9, "bin 10\nadmit_hi = r_hi ✗\n→ lo"), (4, "bin 5 = b_any\nadmit_any 0→1 ✓"), (14, "bin 5\nadmit_any = r ✗\n→ skip")]
for j, s in notes:
    xx = cx + j * 52
    d.zline((xx + 23, cy + 190), None, (xx + 23, cy + 225), None, sw=1.5, color=BLACK)
    d.zt(xx - 32, cy + 228, s, 11, w=110, h=46, color=(HIC if j in (2, 9) else ORANGE))
d.zb(140, 890, 470, 52, "Mode M1 {8,4,skip}: hi → P0 P1 R0 R1 · lo → P0 P1 · skip → nothing\nThis token: 3 × 8 b + 7 × 4 b = 52 b per row of 16 → 3.25 b/w", fill=BLACK, size=12)
d.zb(630, 890, 370, 52, "Descriptor: mode = M1, frac_hi = 48/256,\nfrac_any = 160/256  →  N_hi = 3, N_any = 10 (d = 16)", fill="#3d3d3d", size=12)
# ---------------- (d) why budget-exact ----------------
# synthetic tokens (Laplace, per-token scale, a few outliers), d = 1024: bits/weight of a fixed threshold tuned to the same mean (2.0)
_r = np.random.default_rng(1); _xs = []
for _k in range(60):
    _sc = np.exp(_r.normal(0, 0.5)); _xt = _r.laplace(0, _sc, 1024); _xt[_r.integers(0, 1024, 3)] *= 8
    _xs.append(np.abs(np.clip(np.round(_xt / np.abs(_xt).max() * 127), -127, 127).astype(int)))
_xs = np.array(_xs)
for _tau in range(1, 128):
    m = (_xs >= _tau).mean(1) * 4
    if m.mean() <= 2.0: break
d.zpanel(1060, 520, 520, 440, "(d) Bits per weight, token by token", tsize=15)
gx, gy, gh = 1110, 900, 300
d.zline((gx, gy), None, (gx, gy - gh - 10), None, sw=1.5); d.zline((gx, gy), None, (gx + 450, gy), None, sw=1.5)
for yv in (0, 1, 2, 3):
    d.zt(gx - 38, gy - yv * gh / 3.2 - 10, f"{yv}", 11, w=30, align="right")
    d.zline((gx - 4, gy - yv * gh / 3.2), None, (gx, gy - yv * gh / 3.2), None, sw=1, arrow=False)
for k, v in enumerate(m):
    hh = v * gh / 3.2
    d.zb(gx + 6 + k * 7.3, gy - hh, 5.5, hh, "", fill=TEAL)
yb = gy - 2.0 * gh / 3.2
d.zline((gx, yb), None, (gx + 450, yb), None, sw=3, color=ORANGE, arrow=False)
d.zt(gx + 20, 572, "━ budget-exact: 2.00 b/w on every token", 12, w=360, color=ORANGE, bold=True, align="left")
d.zt(gx + 20, 548, f"▮ fixed τ = 7 (same mean): {m.min():.2f} – {m.max():.2f} b/w per token", 12, w=400, color=TEAL_D, bold=True, align="left")
d.zt(gx, gy + 6, "token (60 synthetic tokens, d = 1024, {4,skip})  [sim, synthetic]", 11, w=440)
d.zt(1066, 596, "b/w", 11, w=30)
legend(d, 40, 975 - 10, [(HIC, "hi (8-b, M1)"), (LOC, "lo (4-b)"), (SKIPC, "skip"), (MAROON, "N0 plane chunk"), ("#a0526e", "N1 plane chunk")])
d.save(OUT + "S4_Budget_Exact_Tiering.drawio"); print("ok", tier)
