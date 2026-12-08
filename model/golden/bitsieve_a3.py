"""BitSieve A3.1 golden model: bit-exact, block by block (Run 8, 2026-12-06).

Every function mirrors one RTL block of A3.1 (docs/A3_BitSieve_Architecture_Spec.md §4-§7) with the same widths,
the same order and the same encodings. It replaces the A2-era `bitsieve_model.py` (offset-binary weights,
midpoint tier, tag/promotion router), which no longer matches the spec; that file is kept for history.

Blocks (A3 §10 hook names):
  packer   : hw_scales, quantise, plane codes, pack_image (DRAM image, regions N0 / N1 / SC, 4 KB aligned)
  front-end: abs8, lod_bin, histogram (4 columns/cycle, 4 partial histograms), budget_scan, tier_map (pass 2)
  planner  : plan (per scale group: SC entry, N0 runs, N1 runs; Theta merge; group_end/last), plan_word / unpack
  dispatch : dispatch (S slices, dynamic group dispatch, reference timing model)
  AGU      : agu (byte addresses, 4 KB split, AXI INCR bursts <= 256 beats)
  router   : beats (in-order beat stream with tags; keep = planned | promo_en)
  lane     : lane_decode (per-lane 2-bit code -> contribution, accumulator id, sign latch)
  scale    : drain ((acc0 << 4) + acc1) * s8, per slice partial y
  reduce   : sum of slice partials
Modes supported: M0 {4,skip}, M1 nested {8,4,skip}, M3 dense. M2 {4,2,skip} is not modelled (dropped from RTL v1, Run 8).
"""
import numpy as np

T, LANES, BEATS, G = 1024, 64, 16, 128        # tile rows, lanes/slice, beats/chunk, scale group (columns)
CHUNK, COLB, NBIN = 256, 512, 15              # bytes per 2-bit plane chunk, bytes per column (2 planes), bins
EDGE = [0, 1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128]
REG_SC, REG_N0, REG_N1 = 0, 1, 2
M0, M1, M2, M3 = 0, 1, 2, 3
PT_P0, PT_P1, PT_R0, PT_R1 = 0, 1, 2, 3       # plane type of a beat
ALIGN = 4096
DESC_FIELDS = ("w0", "w1", "N0_base", "N1_base", "SC_base", "xy", "next", "w7")


# =============================== packer (offline toolflow, A3 §4, §5, §8) ===============================
def hw_scales(w):
    """w: (d_out, d_in) float. One 8-bit scale per (row, group) + one FP16 super-scale per row.
    s_ig = max|w| / 7 (RTN, as in Runs 6-7); S_i = fp16(max_g s_ig / 255); s8 = clip(ceil(s / S), 1, 255).
    Returns s8 (uint8, d_out x ng), S (float16, d_out), s_hw = S * s8 (float64)."""
    d_out, d_in = w.shape; ng = d_in // G
    s = np.abs(w.reshape(d_out, ng, G)).max(2) / 7.0
    smax = s.max(1); smax[smax == 0] = 1e-8
    S = (smax / 255.0).astype(np.float16)
    S[S == 0] = np.float16(6e-8)
    s8 = np.clip(np.ceil(s / S.astype(np.float64)[:, None] - 1e-9), 1, 255).astype(np.uint8)
    return s8, S, S.astype(np.float64)[:, None] * s8


def quantise(w, s_hw):
    """RTN INT4 sign-magnitude t in [-7, 7] and nested residual r in [-8, 7] (A3 §4; RTN for M1, A3 §8)."""
    d_out, d_in = w.shape; ng = d_in // G
    q = w.reshape(d_out, ng, G) / s_hw[:, :, None]
    t = np.clip(np.round(q), -7, 7)
    r = np.clip(np.round(16 * (q - t)), -8, 7)
    return t.reshape(d_out, d_in).astype(np.int8), r.reshape(d_out, d_in).astype(np.int8)


def plane_codes(t, r):
    """2-bit codes. P0 = {sign, m2}, P1 = {m1, m0}, R0 = {r3, r2} (two's complement), R1 = {r1, r0}.
    Code bit 1 is the first-named field (sign / m1 / r3 / r1)."""
    t = t.astype(np.int16); r = r.astype(np.int16)
    sign = (t < 0).astype(np.uint8); m = np.abs(t).astype(np.uint8)
    p0 = (sign << 1) | (m >> 2); p1 = m & 3
    ru = (r & 0xF).astype(np.uint8)
    r0 = ru >> 2; r1 = ru & 3
    return p0, p1, r0, r1


def chunk_bytes(codes):
    """codes: (1024,) 2-bit values for the rows of one tile -> 256 bytes.
    Beat b (16 B) holds rows 64b..64b+63; row 64b+l uses bits [2l+1:2l] of the 128-bit beat (little-endian bytes)."""
    c = codes.reshape(BEATS, LANES // 4, 4).astype(np.uint8)
    return (c[..., 0] | (c[..., 1] << 2) | (c[..., 2] << 4) | (c[..., 3] << 6)).reshape(-1)


def _align(n): return (n + ALIGN - 1) // ALIGN * ALIGN


def pack_image(t, r, s8, mode):
    """Build the DRAM image of one stacked matrix (A3 §5). Returns (image bytes, layout dict)."""
    d_out, d_in = t.shape; assert d_out % T == 0 and d_in % G == 0
    nt, ng = d_out // T, d_in // G
    p0, p1, r0, r1 = plane_codes(t, r)
    n0 = np.zeros(nt * d_in * COLB, np.uint8)
    n1 = np.zeros(nt * d_in * COLB, np.uint8) if mode == M1 else np.zeros(0, np.uint8)
    sc = np.zeros(nt * ng * 1024, np.uint8)
    for tau in range(nt):
        rows = slice(tau * T, (tau + 1) * T)
        # chunk_bytes vectorised over columns: (1024, d_in) -> (d_in, 256)
        def cb(codes):
            c = codes[rows].T.reshape(d_in, BEATS, LANES // 4, 4).astype(np.uint8)
            return (c[..., 0] | (c[..., 1] << 2) | (c[..., 2] << 4) | (c[..., 3] << 6)).reshape(d_in, CHUNK)
        blk = np.concatenate([cb(p0), cb(p1)], 1)                      # (d_in, 512): {0: P0_j, 256: P1_j}
        n0[tau * d_in * COLB:(tau + 1) * d_in * COLB] = blk.reshape(-1)
        if mode == M1:
            n1[tau * d_in * COLB:(tau + 1) * d_in * COLB] = np.concatenate([cb(r0), cb(r1)], 1).reshape(-1)
        sc[tau * ng * 1024:(tau + 1) * ng * 1024] = s8[rows].T.reshape(-1)  # SC_base + tau*ng*1024 + g*1024 + row
    N0_base = 0; N1_base = _align(len(n0)) if mode == M1 else 0
    SC_base = _align(N1_base + len(n1)) if mode == M1 else _align(len(n0))
    img = np.zeros(_align(SC_base + len(sc)), np.uint8)
    img[N0_base:N0_base + len(n0)] = n0
    if mode == M1: img[N1_base:N1_base + len(n1)] = n1
    img[SC_base:SC_base + len(sc)] = sc
    return img, dict(N0_base=N0_base, N1_base=N1_base, SC_base=SC_base, n_tiles=nt, d_in=d_in, n_groups=ng)


# =============================== descriptor (A3 §7.1, Run-8 w7 budgets) ===============================
def descriptor(mode, d_in, n_tiles, lay, N_hi, N_any, theta=0, promo_en=0, x_src=0, y_dst=0, tag=0):
    """32-B descriptor. Run 8: w7 carries the exact budgets {tag[31:29], N_any[28:16], N_hi[12:0]};
    the 8-bit frac fields of w0 are kept (informative, = round(256 N / d_in) clipped to 255) but the engine uses w7."""
    fh = min(255, int(round(256 * N_hi / d_in))); fa = min(255, int(round(256 * N_any / d_in)))
    w0 = (mode & 3) | ((promo_en & 1) << 2) | ((theta & 7) << 3) | (fh << 8) | (fa << 16)
    w1 = (d_in & 0xFFFF) | ((n_tiles & 0xFFFF) << 16)
    w5 = (x_src & 0xFFFF) | ((y_dst & 0xFFFF) << 16)
    w7 = (N_hi & 0x1FFF) | ((N_any & 0x1FFF) << 16) | ((tag & 7) << 29)
    return [w0, w1, lay["N0_base"], lay["N1_base"], lay["SC_base"], w5, 0, w7]


def budgets(mode, B, r_hi, d_in):
    """Column budgets from a menu point (same rounding as the accuracy model, run7lib.apply)."""
    if mode == M3: return 0, d_in
    if mode == M0: return 0, int(round(B / 4 * d_in))
    f = B / (4 + 4 * r_hi)
    return int(round(r_hi * f * d_in)), int(round(f * d_in))


# =============================== front-end (A3 §6.1) ===============================
def abs8(x):
    """|x| = (x XOR {8{s}}) + s, 9-bit result (-128 -> 128)."""
    u = np.asarray(x).astype(np.int64) & 0xFF; s = (u >> 7) & 1
    return ((u ^ (s * 0xFF)) + s) & 0x1FF


def lod_bin(v):
    """bin = 0 if v = 0, else 2e + m (e = leading-one position, m = next bit; m = 1 when e = 0). v in 0..128."""
    v = np.asarray(v).astype(np.int64)
    e = np.zeros_like(v)
    for k in range(1, 9): e = np.where(v >> k > 0, k, e)
    m = np.where(e == 0, 1, (v >> np.maximum(e - 1, 0)) & 1)
    return np.where(v == 0, 0, 2 * e + m).astype(np.int64)


def histogram(bins):
    """Pass 1 at 4 columns/cycle: column j goes to partial histogram j % 4; the four are summed before the scan."""
    d = len(bins); part = np.zeros((4, NBIN), np.int64)
    for k in range(4): part[k] = np.bincount(bins[k::4], minlength=NBIN)
    return part, part.sum(0)


def budget_scan(hist, N):
    """Top-down scan from bin 14. Returns (b_full, r): bins >= b_full are taken whole (b_full = 15: none);
    the first r columns (column order) of bin b_full - 1 are admitted. One bin per cycle (15 cycles)."""
    cum, b_full = 0, 15
    for b in range(NBIN - 1, -1, -1):
        if cum + hist[b] <= N: cum += hist[b]; b_full = b
        else: break
    return b_full, N - cum


def tier_map(bins, b_hi, r_hi, b_any, r_any):
    """Pass 2 in column order with two admit down-counters. Returns tier codes: 2 = hi, 1 = lo, 0 = skip."""
    out = np.zeros(len(bins), np.uint8); ah, aa = r_hi, r_any
    for j, b in enumerate(bins):
        hi = b >= b_hi
        if not hi and b == b_hi - 1 and ah > 0: hi = True; ah -= 1
        an = b >= b_any
        if not an and b == b_any - 1 and aa > 0: an = True; aa -= 1
        out[j] = 2 if hi else (1 if an else 0)
    return out


def front_end(x, N_hi, N_any, mode):
    v = abs8(x); bn = lod_bin(v); part, hist = histogram(bn)
    if mode == M3: return dict(abs=v, bins=bn, part=part, hist=hist, scan=(0, 0, 0, 0), tiers=np.ones(len(x), np.uint8))
    bh, rh = budget_scan(hist, N_hi); ba, ra = budget_scan(hist, N_any)
    tiers = tier_map(bn, bh, rh, ba, ra)
    if mode == M0: tiers = np.where(tiers > 0, 1, 0).astype(np.uint8)   # M0: N_hi = 0, selected columns are base (N0 only)
    return dict(abs=v, bins=bn, part=part, hist=hist, scan=(bh, rh, ba, ra), tiers=tiers)


# =============================== planner + coalescer (A3 §6.2) ===============================
def plan(tiers, mode, theta=0):
    """Plan entries in group order: (region, start_col, ncols, planes, group_end, last, promo_cols).
    SC entry: start_col = group index, ncols = 0 (1 KB scale burst), suppressed for an empty group.
    N0 runs: maximal runs of non-skip columns; gaps of <= theta columns are merged (merged columns are 'promotable').
    N1 runs (M1 only): maximal runs of hi columns, theta = 0. Runs never cross a group boundary."""
    d = len(tiers); ent = []
    for g in range(d // G):
        tg = tiers[g * G:(g + 1) * G]; ge = []
        if (tg > 0).any(): ge.append([REG_SC, g, 0, 3, 0, 0, 0])
        for reg, sel, th in ((REG_N0, tg > 0, theta), (REG_N1, tg == 2, 0)):
            if reg == REG_N1 and mode != M1: continue
            runs, j = [], 0
            while j < G:
                if not sel[j]: j += 1; continue
                s = j
                while j < G and sel[j]: j += 1
                if runs and s - runs[-1][1] <= th: runs[-1][1] = j          # merge gap of <= theta columns
                else: runs.append([s, j])
            for s, e in runs:
                ge.append([reg, g * G + s, e - s, 3, 0, 0, int((~sel[s:e]).sum())])
        if ge: ge[-1][4] = 1
        ent += ge
    if ent: ent[-1][5] = 1
    return [tuple(e) for e in ent]


def plan_word(e):
    """32-bit Plan RAM entry: [31:30] region, [29:18] start_col, [17:10] ncols, [9:8] planes, [7] group_end, [6] last."""
    reg, sc, nc, pl, ge, la = e[:6]
    assert 0 <= sc < 4096 and 0 <= nc < 256
    return (reg << 30) | (sc << 18) | (nc << 10) | (pl << 8) | (ge << 7) | (la << 6)


def unpack_word(w):
    return ((w >> 30) & 3, (w >> 18) & 0xFFF, (w >> 10) & 0xFF, (w >> 8) & 3, (w >> 7) & 1, (w >> 6) & 1)


def units(entries):
    """Work units = one scale group's entries (SC, N0, N1)."""
    out, cur = [], []
    for e in entries:
        cur.append(e)
        if e[4]: out.append(cur); cur = []
    return out


def unit_beats(u):
    return sum(64 if e[0] == REG_SC else 32 * e[2] for e in u)


# =============================== dispatch (A3 §6.3) ===============================
def dispatch(us, n_tiles, S, drain=256):
    """Reference dynamic group dispatch: within a tile, each unit goes to the slice that becomes free first
    (ties -> lowest slice id). A slice is busy for max(beats, drain) cycles per unit (STALL_SCALE rule);
    at tile end all slices wait for the slowest, then the S partial y vectors are reduced.
    Returns per tile a list of slice ids (one per unit) and per-slice busy cycles."""
    assign, busy = [], np.zeros((n_tiles, S), np.int64)
    for tau in range(n_tiles):
        free = np.zeros(S, np.int64); a = []
        for u in us:
            s = int(np.argmin(free)); a.append(s); c = max(unit_beats(u), drain)
            free[s] += c; busy[tau, s] += c
        assign.append(a)
    return assign, busy


# =============================== AGU (A3 §5, §6.3) ===============================
def agu(e, tau, lay):
    """Byte address + length of one plan entry in tile tau, split at 4 KB boundaries into AXI INCR bursts.
    Returns [(addr, nbeats)]."""
    reg, sc, nc = e[0], e[1], e[2]
    d_in, ng = lay["d_in"], lay["n_groups"]
    if reg == REG_SC: a, n = lay["SC_base"] + tau * ng * 1024 + sc * 1024, 1024
    else:
        base = lay["N0_base"] if reg == REG_N0 else lay["N1_base"]
        a, n = base + tau * d_in * COLB + sc * COLB, nc * COLB
    out = []
    while n > 0:
        k = min(n, ALIGN - (a % ALIGN)); out.append((a, k // 16)); a += k; n -= k
    return out


# =============================== router + lanes + scale (A3 §6.4-§6.6) ===============================
LANE_TABLE = {}   # (plane type, code) -> (multiplier of x, acc id); P0/P1 sign handled by the latch


def lane_decode(pt, code, x, sign_in):
    """One lane, one beat. Returns (contribution, acc_id, sign_out). x: int8 activation of the column.
    P0 {sign, m2}: latch sign; +-(m2 ? 4x : 0)      -> acc0
    P1 {m1, m0}  : +-{0, x, 2x, 3x} (latched sign)   -> acc0
    R0 {r3, r2}  : {0, x, -2x, -x} << 2              -> acc1
    R1 {r1, r0}  : {0, x, 2x, 3x}                    -> acc1"""
    bus = (0, x, 2 * x, 3 * x)
    if pt == PT_P0:
        s = (code >> 1) & 1; v = bus[2] << 1 if code & 1 else 0
        return (-v if s else v), 0, s
    if pt == PT_P1:
        v = bus[code]; return (-v if sign_in else v), 0, sign_in
    if pt == PT_R0:
        v = (0, x, -2 * x, -x)[code] << 2; return v, 1, sign_in
    v = bus[code]; return v, 1, sign_in


def _decode_vec(pt, codes, x, sign):
    """Vector form of lane_decode over 64 lanes (used for speed; checked against lane_decode)."""
    c = codes.astype(np.int64)
    if pt == PT_P0:
        s = (c >> 1) & 1; v = (c & 1) * 4 * x; return np.where(s == 1, -v, v), 0, s
    if pt == PT_P1:
        v = c * x; return np.where(sign == 1, -v, v), 0, sign
    if pt == PT_R0:
        return np.array([0, 1, -2, -1])[c] * x * 4, 1, sign
    return c * x, 1, sign


def beat_codes(img, addr):
    """64 two-bit codes of one 16-B beat at byte address addr."""
    b = img[addr:addr + 16].astype(np.uint8)
    return np.stack([(b >> (2 * k)) & 3 for k in range(4)], 1).reshape(-1)


def run_matrix(img, lay, desc_mode, tiers, x, S=4, promo_en=0, theta=0, want_trace=False):
    """Replay the plan for every tile across S slices, beat by beat, as the hardware does.
    Returns y (int64, d_out = n_tiles*1024) before the FP scale, plus per-block traces and statistics."""
    d_in, nt, ng = lay["d_in"], lay["n_tiles"], lay["n_groups"]
    ent = plan(tiers, desc_mode, theta)
    us = units(ent); assign, busy = dispatch(us, nt, S)
    y = np.zeros(nt * T, np.int64)
    st = dict(beats=0, beats_planned=0, beats_promo=0, axi_txn=0, max_acc0=0, max_acc1=0, max_a=0, max_term=0,
              max_ypart=0, max_y=0, entries=len(ent), units=len(us))
    trace = dict(axi=[[] for _ in range(S)], acc=[], ypart=[], beats=[[] for _ in range(S)]) if want_trace else None
    for tau in range(nt):
        ypart = np.zeros((S, T), np.int64)
        for u, s in zip(us, assign[tau]):
            acc = np.zeros((2, BEATS, LANES), np.int64); sign = np.zeros((BEATS, LANES), np.int64)
            s8 = None
            for e in u:
                for (a, nb) in agu(e, tau, lay):
                    st["axi_txn"] += 1
                    if want_trace: trace["axi"][s].append((tau, a, nb, e[0]))
                    for k in range(nb):
                        ad = a + 16 * k; st["beats"] += 1
                        if e[0] == REG_SC:
                            off = ad - (lay["SC_base"] + tau * ng * 1024)
                            g = off // 1024; r0 = off % 1024
                            if s8 is None: s8 = np.zeros(T, np.int64)
                            s8[r0:r0 + 16] = img[ad:ad + 16]; st["beats_planned"] += 1
                            if want_trace: trace["beats"][s].append((tau, ad, REG_SC, 0, -1, 0, 1))
                            continue
                        base = lay["N0_base"] if e[0] == REG_N0 else lay["N1_base"]
                        off = ad - (base + tau * d_in * COLB)
                        j = off // COLB; pl = (off % COLB) // CHUNK; b = (off % CHUNK) // 16
                        planned = tiers[j] > 0 if e[0] == REG_N0 else tiers[j] == 2
                        keep = planned or (promo_en and e[0] == REG_N0)
                        if planned: st["beats_planned"] += 1
                        elif keep: st["beats_promo"] += 1
                        if want_trace: trace["beats"][s].append((tau, ad, e[0], pl, j, b, int(keep)))
                        if not keep: continue
                        pt = (PT_P0 + pl) if e[0] == REG_N0 else (PT_R0 + pl)
                        contrib, aid, sg = _decode_vec(pt, beat_codes(img, ad), int(x[j]), sign[b])
                        if pt == PT_P0: sign[b] = sg
                        acc[aid, b] += contrib
            # group end: bank swap + 4-DSP drain
            st["max_acc0"] = max(st["max_acc0"], int(np.abs(acc[0]).max()))
            st["max_acc1"] = max(st["max_acc1"], int(np.abs(acc[1]).max()))
            a_v = ((acc[0] << 4) + acc[1]).reshape(-1)          # index = 64*b + l = row within tile
            term = s8 * a_v
            st["max_a"] = max(st["max_a"], int(np.abs(a_v).max())); st["max_term"] = max(st["max_term"], int(np.abs(term).max()))
            ypart[s] += term
            st["max_ypart"] = max(st["max_ypart"], int(np.abs(ypart[s]).max()))
            if want_trace: trace["acc"].append((tau, u[0][1] if u[0][0] == REG_SC else u[0][1] // G, s, acc.copy()))
        y[tau * T:(tau + 1) * T] = ypart.sum(0)                   # tile-end reduce
        if want_trace: trace["ypart"].append(ypart.copy())
    st["max_y"] = int(np.abs(y).max())
    return y, dict(entries=ent, units=us, assign=assign, busy=busy, stats=st, trace=trace)


# =============================== integer reference (A3 §10) ===============================
def reference_int(t, r, s8, x, tiers, promo_cols=None):
    """y_i = sum_g s8_ig * sum_{j in g} x_j * (16 t_ij + [hi_j] r_ij). Plain numpy int64 GEMV."""
    d_out, d_in = t.shape; ng = d_in // G
    use = (tiers > 0).astype(np.int64); hi = (tiers == 2).astype(np.int64)
    if promo_cols is not None: use = np.maximum(use, promo_cols.astype(np.int64))
    wq = 16 * t.astype(np.int64) * use[None] + r.astype(np.int64) * hi[None]
    prod = (wq * x.astype(np.int64)[None]).reshape(d_out, ng, G).sum(2)
    return (prod * s8.astype(np.int64)).sum(1)


def to_float(y_int, S, sx):
    """Final VU scaling: y = s_x * S_i * y_int / 16."""
    return sx * S.astype(np.float64) * y_int / 16.0


# =============================== Run 12 (2026-12-08 PM): AXI 16-beat split, STREAM mode, top-K tracker ===============================
RD_BEATS = 16                                 # A3 §6.3 (Run 9): every HP read is 16 beats (256 B) or the tail of a run


def agu16(e, tau, lay):
    """The AXI reads one plan entry really issues (A3 §6.3, Run 9 rule): agu() 4 KB pieces cut into reads of <= 16 beats.
    Every read starts 16-B aligned and never crosses 4 KB (a 4 KB piece is a whole number of 256-B chunks except for
    the 1 KB scale burst, which is 4 reads). Returns [(addr, nbeats)]."""
    out = []
    for a, nb in agu(e, tau, lay):
        while nb > 0:
            k = min(nb, RD_BEATS); out.append((a, k)); a += 16 * k; nb -= k
    return out


# ---- STREAM mode (descriptor mode 2, A3 §6.4 / §7.1, Run 11; reorder contract fixed in Run 12) ----
def stream_descriptor(start, n_reads, consumer=0, tag=0):
    """w0 mode = 2; w1 = n_reads (256-B reads); w2 = start offset (256-B aligned); w5[31:16] = VU consumer id
    (0 K stream, 1 V stream, 2 LM-head pass-2 rows; informative); w7[31:29] = tag."""
    assert start % CHUNK == 0 and 0 < n_reads < (1 << 32)
    return [M2, n_reads, start, 0, 0, (consumer & 0xFFFF) << 16, 0, (tag & 7) << 29]


def stream_reads(desc, S=4):
    """Read k (k = 0 .. n-1) covers bytes [start + 256k, +256) and is issued by slice k mod S as one 16-beat read
    (256-B aligned, so it never crosses 4 KB). Returns [(slice, addr, nbeats)] in global read order."""
    start, n = desc[2], desc[1]
    return [(k % S, start + CHUNK * k, RD_BEATS) for k in range(n)]


def stream_fifo(img, desc, S=4, word=64):
    """Reorder contract (Run 12 [spec]): each slice lands its 256-B read in a per-slice staging buffer; the VU input FIFO
    drains reads in global order k = 0, 1, 2 ... at 64 B per cycle (4 words per read), so the VU sees the region in plain
    address order regardless of HP latency or which slice is late. Returns (n_words, 64) uint8."""
    start, n = desc[2], desc[1]
    return img[start:start + n * CHUNK].reshape(-1, word)


# ---- LM-head top-K tracker (A3 §6.6, Run 10; key and tie rule fixed in Run 12) ----
def f32_bits(v):
    return np.asarray(v, np.float32).view(np.uint32).astype(np.uint64)


def topk_key(y_int, S=None):
    """Tracker key per row.
    S = None (Run 12 default [spec]): the LM head is quantised with ONE super-scale for the whole matrix (A3 §4 head rule), so
      the logit order is the order of y_int itself; key = y_int (36-bit signed), ordered form ok = y_int + 2^35.
    S given (fallback [spec]): per-row FP16 super-scales; f = fp32( fp32(y_int) * fp32(S_i) ), IEEE RNE both steps;
      ok = ~bits(f) if negative else bits(f) | 2^31 (monotone in f).
    (The common positive factor s_x/16 never changes the order and is left out.) Ties on ok go to the lower row id:
    the compared value is {ok, ~row[17:0]}. Returns (key value, ok)."""
    y = np.asarray(y_int, np.int64)
    if S is None: return y, (y + (1 << 35)).astype(np.uint64)
    f = (y.astype(np.float32) * np.asarray(S, np.float16).astype(np.float32)).astype(np.float32)
    u = f32_bits(f)
    ok = np.where(u >> 31 == 1, (~u) & 0xFFFFFFFF, u | 0x80000000).astype(np.uint64)
    return f, ok


def topk_reference(y_int, S, K):
    """S = None: uniform-S head (key = y_int). """
    return _topk_ref(y_int, S, K)


def _topk_ref(y_int, S, K):
    """The K rows with the largest {ok, ~row}, sorted by that value descending. Returns (rows, f32 keys)."""
    f, ok = topk_key(y_int, S)
    rows = np.arange(len(ok), dtype=np.int64)
    order = np.lexsort((rows, -ok.astype(np.float64)))[:K]          # ok < 2^36 is exact in float64
    return order, f[order]


def topk_tracker(y_int, S, K, lanes=4, c_ins=8, fifo_depth=None, rows_per_tile=T, cyc_per_tile=None, red_cyc=256):
    """Behavioural tracker with timing (A3 §6.6, Run 12 [spec]).
    Rows arrive from the tile-end reduce at `lanes` rows/cycle (tile τ's 1024 rows start at τ·cyc_per_tile; None = back to back).
    Fill phase: the first K rows are written straight into the BRAM (4 per cycle, no compare), then one heapify of
    ceil(K/2)·log2(K) cycles. Afterwards a 4-wide pre-filter compares each row with the threshold register (= the heap
    minimum, updated after every insert); rows above it enter an insert FIFO; the heap takes one every c_ins cycles,
    re-compares with the live minimum and replaces it if larger. A full FIFO stalls the reduce.
    Returns (rows sorted by {ok, ~row} descending, f32 keys, stats)."""
    import heapq
    from collections import deque
    f, ok = topk_key(y_int, S)
    n = len(ok); okl = ok.tolist()
    val = lambda j: (okl[j] << 18) | (~j & 0x3FFFF)
    heap, fifo = [], deque(); thr = None; busy = 0
    st = dict(candidates=0, inserts=0, max_fifo=0, stall_cycles=0)
    lg = max(1, int(np.ceil(np.log2(K))))

    def service(until):
        nonlocal busy, thr
        while fifo:
            v, ta = fifo[0]; start = max(busy, ta)
            if start > until: break
            fifo.popleft(); busy = start + c_ins
            if v > heap[0]: heapq.heapreplace(heap, v); st["inserts"] += 1
            thr = heap[0]

    t = 0; j = 0
    tiles = (n + rows_per_tile - 1) // rows_per_tile
    last_row_t = 0
    for tau in range(tiles):
        if cyc_per_tile is not None: t = max(t, tau * cyc_per_tile)
        end = min(n, (tau + 1) * rows_per_tile)
        while j < end:
            service(t)
            b = range(j, min(end, j + lanes))
            if len(heap) < K:
                for q in b:
                    if len(heap) < K: heap.append(val(q))
                    else:  # rest of this beat after the fill
                        fifo.append((val(q), t)); st["candidates"] += 1
                if len(heap) == K and thr is None:
                    heapq.heapify(heap); thr = heap[0]; busy = t + (K // 2) * lg
                j = b[-1] + 1; t += 1; continue
            new = [val(q) for q in b if val(q) > thr]
            if fifo_depth is not None and len(fifo) + len(new) > fifo_depth:
                st["stall_cycles"] += 1; t += 1; continue
            for v in new: fifo.append((v, t))
            st["candidates"] += len(new); st["max_fifo"] = max(st["max_fifo"], len(fifo))
            j = b[-1] + 1; t += 1
        last_row_t = t
    service(float("inf"))
    st["done"] = int(max(busy, last_row_t)); st["exposed"] = int(max(0, busy - last_row_t))
    if thr is None: heapq.heapify(heap)
    top = sorted(heap, reverse=True)[:K]
    rows = np.array([(~v) & 0x3FFFF for v in top], np.int64)
    return rows, f[rows], st
