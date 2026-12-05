"""Bit-exact behavioural model of the BitSieve circuits drawn in the figures.
Every function mirrors one circuit: same widths, same gates, same order."""
import numpy as np
rng = np.random.default_rng(7)

# ---------- Ckt1(a): |x| = (x XOR {8{s}}) + s  ----------------------------
def abs8(x):                       # x: int8 two's complement -> 8-bit unsigned (0..128)
    u = x & 0xFF; s = (u >> 7) & 1
    return ((u ^ (0xFF if s else 0)) + s) & 0x1FF

# ---------- Ckt1(a): LOD + 1 mantissa bit -> histogram bin (0..14) ---------
EDGE = [0, 1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128]   # lower edge of each bin
def lod_bin(v, mbits=1):
    if v == 0: return 0
    e = v.bit_length() - 1                          # priority encoder (leading one)
    if mbits == 1:
        m = 1 if e == 0 else (v >> (e - 1)) & 1     # bit just below the leading one
        return 2 * e + m
    raise ValueError
assert all(EDGE[lod_bin(v)] <= v and (lod_bin(v) == 14 or v < EDGE[lod_bin(v) + 1]) for v in range(129))

# ---------- Ckt1(b): budget scan -> tau2, tau1 ------------------------------
def budget_scan(hist, N4, N24):
    """scan bins top->down; tau = lower edge of the lowest bin still inside the budget"""
    cum, b2, b1 = 0, 15, 15
    for b in range(14, -1, -1):
        cum += hist[b]
        if cum <= N4:  b2 = b
        if cum <= N24: b1 = b
    tau = lambda b: EDGE[b] if b < 15 else 255     # 255 = nobody qualifies
    return tau(b2), tau(b1)

# ---------- Ckt1(c): tier encoder -----------------------------------------
def tier(v, t1, t2):
    c1, c2 = int(v >= t1), int(v >= t2)
    k1, k0 = c2, c1 & (1 - c2)                     # 10 = 4b, 01 = 2b, 00 = skip
    return (k1 << 1) | k0

# ---------- Ckt2: fetch planner + Q-aware coalescer + promotion -----------
def plan(tiers, theta, lmax):
    """chunk address of column j: S0 = 2j, S1 = 2j+1 (16-B chunks, one row tile).
    returns bursts [(start,len)], tag list [(chunk, col, plane, keep, promoted)]"""
    need = []
    for j, k in enumerate(tiers):
        if k:      need.append(2 * j)
        if k == 2: need.append(2 * j + 1)
    bursts, start, end = [], None, None
    for a in need:
        if start is None: start, end = a, a + 1; continue
        gap = a - end
        if gap <= theta and (a + 1 - start) <= lmax: end = a + 1          # merge (gap-fill)
        else: bursts.append((start, end - start)); start, end = a, a + 1
    if start is not None: bursts.append((start, end - start))
    tags, needset, kept = [], set(need), set()
    for (s, n) in bursts:
        for c in range(s, s + n):
            j, p = c >> 1, c & 1
            planned = c in needset
            promo = (not planned) and (p == 0 or (2 * j) in kept)   # S0 usable alone; S1 only after kept S0
            keep = planned or promo
            if keep: kept.add(c)
            tags.append((c, j, p, int(keep), int(promo)))
    return bursts, tags, need

# ---------- Ckt3 + Ckt4: plane-serial lanes + incremental fold + scale -----
def run_tile(W4, x, sx, scales, G, tags):
    """W4: (L, d) 4-bit offset-binary (z=8), x: int8 (d,), scales: (L, d//G) float"""
    L, d = W4.shape
    acc = np.zeros((L, d // G), np.int64); C = np.zeros(d // G, np.int64)
    for (c, j, p, keep, _) in tags:
        if not keep: continue                       # ICG: lanes not clocked
        g = j // G; xv = int(x[j])
        bus = [0, xv, xv << 1, (xv << 1) + xv]      # operand generator {0,x,2x,3x}
        digit = (W4[:, j] >> 2) & 3 if p == 0 else W4[:, j] & 3   # 2-bit digits for 64 lanes
        prod = np.array([bus[t] for t in digit], np.int64)
        acc[:, g] += (prod << 2) if p == 0 else prod
        C[g] += -((xv << 2) + (xv << 1)) if p == 0 else -(xv << 1)  # -6x on S0, -2x on S1
    y = np.zeros(L)
    for g in range(d // G):                         # one shared multiplier per row, per group
        y += scales[:, g] * sx * (acc[:, g] + C[g])
    return y, acc, C

def reference(W4, x, sx, scales, G, eff_tier):
    L, d = W4.shape; y = np.zeros(L)
    for j in range(d):
        k = eff_tier[j]
        if k == 0: continue
        qh = W4[:, j] if k == 2 else 4 * (W4[:, j] >> 2) + 2   # midpoint phi = 2
        y += scales[:, j // G] * sx * x[j] * (qh.astype(np.int64) - 8)
    return y

# ============================ checks =======================================
if __name__ == "__main__":
    # abs8
    assert all(abs8(x) == abs(x) for x in range(-128, 128)); print("abs8 ok (incl. -128 -> 128)")
    # tier encoder truth table
    for v in range(129):
        for t1 in range(0, 130, 3):
            for t2 in range(t1, 130, 5):
                k = tier(v, t1, t2)
                assert k == (2 if v >= t2 else 1 if v >= t1 else 0)
    print("tier encoder ok")
    # Fig3 worked example
    T = [4,0,2,4,2,0,0,2,4,4,2,0,2,2,0,4]; enc = {0:0, 2:1, 4:2}
    tiers = [enc[t] for t in T]
    for th in (0, 1, 2):
        b, tags, need = plan(tiers, th, 16)
        promo = sum(t[4] for t in tags); fetched = sum(n for _, n in b)
        print(f"Fig3 example theta={th}: need={len(need)} fetched={fetched} bursts={len(b)} promotions={promo}")
    # end-to-end bit exactness incl. promotions
    L, d, G = 64, 1024, 128
    for trial in range(5):
        W4 = rng.integers(0, 16, (L, d)); x = np.clip(np.round(rng.laplace(0, 18, d)), -128, 127).astype(int)
        sx, scales = 0.013, rng.uniform(0.002, 0.02, (L, d // G))
        v = [abs8(int(t)) for t in x]; hist = np.bincount([lod_bin(t) for t in v], minlength=15)
        t2, t1 = budget_scan(hist, N4=d // 4, N24=d // 2)
        tr = [tier(t, t1, t2) for t in v]
        b, tags, need = plan(tr, theta=2, lmax=16)
        eff = [0] * d
        for (c, j, p, keep, _) in tags:
            if keep: eff[j] = max(eff[j], 1 if p == 0 else 2)
        y, _, _ = run_tile(W4, x, sx, scales, G, tags)
        yr = reference(W4, x, sx, scales, G, eff)
        assert np.allclose(y, yr, rtol=0, atol=1e-9), "mismatch"
    print("lane + fold + promotion: bit-exact vs reference (5 random tiles)")

# ---------- Ckt1 v2: budget-EXACT tiering (bin domain + boundary-bin admit counters) --
def budget_scan2(hist, N4, N24):
    """returns (b2, r2, b1, r1): bins >= b fully admitted, first r elements of bin b-1 admitted"""
    cum, out = 0, {}
    for name, N in (("4", N4), ("24", N24)):
        cum, b = 0, 15
        for bb in range(14, -1, -1):
            if cum + hist[bb] <= N: cum += hist[bb]; b = bb
            else: break
        out[name] = (b, N - cum)
    return out["4"][0], out["4"][1], out["24"][0], out["24"][1]

class TierEncoder:
    """mirrors Ckt1(c): 4-bit comparators on the bin, equality on the boundary bin, down-counters"""
    def __init__(self, b2, r2, b1, r1): self.b2, self.r2, self.b1, self.r1 = b2, r2, b1, r1
    def step(self, bn):
        ge2, ge1 = bn >= self.b2, bn >= self.b1
        adm2 = (bn == self.b2 - 1) and self.r2 != 0
        adm1 = (bn == self.b1 - 1) and self.r1 != 0
        if adm2: self.r2 -= 1
        if adm1: self.r1 -= 1
        c2 = ge2 or adm2; c1 = ge1 or adm1 or c2
        return (int(c2) << 1) | int(c1 and not c2)

# ---------- Ckt2(a) as hardware: need-logic + coalescer (visits chunk positions) ---------
def planner_hw(tiers, theta, lmax):
    bursts, run, start, end = [], 0, 0, 0
    for j, k in enumerate(tiers):
        k1, k0 = (k >> 1) & 1, k & 1
        for p in (0, 1):
            c = 2 * j + p
            need = (k1 | k0) if p == 0 else k1               # need = ~p&(k1|k0) | p&k1
            if not need: continue
            gap = c - end
            merge = run and gap <= theta and (c + 1 - start) <= lmax
            if run and not merge: bursts.append((start, end - start))   # emit
            start = start if merge else c
            end, run = c + 1, 1
    if run: bursts.append((start, end - start))
    return bursts

# ---------- Ckt2(b): tag-free keep/promote logic in the stream router --------------------
def router_hw(bursts, tiers):
    out = []
    for (s, n) in bursts:
        keep_prev = 0                                        # cleared at burst start
        for c in range(s, s + n):
            j, p = c >> 1, c & 1
            k1, k0 = (tiers[j] >> 1) & 1, tiers[j] & 1
            planned = k1 if p else (k1 | k0)
            promo = (1 - planned) & ((1 - p) | keep_prev)
            keep = planned | promo
            out.append((c, j, p, keep, promo)); keep_prev = keep
    return out

# ---------- Ckt5(b): bound-guided exact top-1 (LM head, stretch) --------------------------
def lmhead_top1(W4, x, sx, s_row):
    """coarse pass on S0 only (midpoint), |err_i| <= B_i = 2*s_i*sx*sum|x|; refine only rows that can still win"""
    q0 = 4 * (W4 >> 2) + 2
    coarse = s_row * sx * ((q0 - 8) @ x)
    B = 2 * s_row * sx * np.abs(x).sum()
    M = np.max(coarse - B)                                  # running-max register
    refine = coarse + B >= M                                # comparator per row
    exact = s_row * sx * ((W4 - 8) @ x)
    winner = np.flatnonzero(refine)[np.argmax(exact[refine])]
    return winner, int(np.argmax(exact)), refine.mean()

if __name__ == "__main__":
    # planner_hw/router_hw == reference plan() on random tier maps
    for _ in range(300):
        tr = list(rng.choice([0, 1, 2], size=int(rng.integers(1, 300)), p=[.5, .3, .2]))
        th, lm = int(rng.integers(0, 4)), int(rng.integers(2, 20))
        b_ref, tags_ref, _ = plan(tr, th, lm)
        b_hw = planner_hw(tr, th, lm); assert b_hw == b_ref
        assert [t[:4] for t in router_hw(b_hw, tr)] == [t[:4] for t in tags_ref]
    print("planner_hw + router_hw (tag-free) == reference plan, 300 random maps")
    # LM-head: exactness and refine fraction on a peaked synthetic logit distribution
    V, dd = 4096, 512; W4 = rng.integers(0, 16, (V, dd)); x = rng.integers(-40, 41, dd)
    W4[123] = np.clip(W4[123] + 3 * np.sign(x).astype(int), 0, 15)   # plant a clear winner
    w, true, frac = lmhead_top1(W4, x, 0.01, rng.uniform(0.9, 1.1, V) * 0.01)
    assert w == true; print(f"LM-head bound check exact; rows refined = {frac*100:.2f}%")

# ---------- Ckt2(b) final: keep = planned | PROMO_EN  (lemma: every gap chunk is usable) ----
def router_final(bursts, tiers, promo_en=1):
    out = []
    for (s, n) in bursts:
        for c in range(s, s + n):
            j, p = c >> 1, c & 1
            k1, k0 = (tiers[j] >> 1) & 1, tiers[j] & 1
            planned = k1 if p else (k1 | k0)
            out.append((c, j, p, planned | promo_en, (1 - planned) & promo_en))
    return out

if __name__ == "__main__":
    for _ in range(2000):
        tr = list(rng.choice([0, 1, 2], size=int(rng.integers(1, 300)), p=rng.dirichlet([1, 1, 1])))
        b = planner_hw(tr, int(rng.integers(0, 6)), int(rng.integers(2, 32)))
        assert router_final(b, tr) == router_hw(b, tr)
    print("router_final (keep = planned | PROMO_EN) == keep_prev version on 2000 random maps -> keep_prev flop removed")
