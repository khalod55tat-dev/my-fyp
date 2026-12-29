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


# =============================== Run 14 (2026-12-09 PM): Gumbel noise unit + block-refine AGU ===============================
# A3 §6.6 Gumbel mode (Run 13) made bit-exact: counter-based PRNG, Gumbel LUT, noise scale, saturating add, VU pick.
GN_F = 11                                      # fraction bits of the LUT output g_q (int16, Q4.11)
GN_UBITS = 16                                  # LUT index bits (u16; Run 14 E2 picks the width)
Y_MIN, Y_MAX = -(1 << 35), (1 << 35) - 1       # 36-bit reduce output


def _ror16(v, s): return ((v >> s) | (v << (16 - s))) & 0xFFFF
def _rol16(v, s): return ((v << s) | (v >> (16 - s))) & 0xFFFF


def speck_round_keys(key64):
    """Speck32/64 key schedule (Beaulieu et al., NSA 2013; alpha 7, beta 2, 22 rounds, m = 4 key words).
    key64 = {l2, l1, l0, k0} (16 b each, l2 in the top bits) as in the paper's test vector 1918 1110 0908 0100.
    Returns the 22 round keys (Python ints). Computed once per seed (firmware or a small sequential FSM)."""
    k = [key64 & 0xFFFF]; l = [(key64 >> 16) & 0xFFFF, (key64 >> 32) & 0xFFFF, (key64 >> 48) & 0xFFFF]
    for i in range(21):
        l.append(((k[i] + _ror16(l[i], 7)) & 0xFFFF) ^ i)
        k.append(_rol16(k[i], 2) ^ l[i + 3])
    return k


def speck32(rk, x, y):
    """Speck32/64 encryption of the block (x, y) (x = upper word), vectorised over numpy arrays. Returns (x, y) uint32.
    Round: x = ((x >>> 7) + y) ^ k ; y = (y <<< 2) ^ x. 22 rounds = 22 pipeline stages of 16-b add / xor / rotate."""
    x = np.asarray(x, np.uint32) & 0xFFFF; y = np.asarray(y, np.uint32) & 0xFFFF
    for k in rk:
        x = ((((x >> 7) | (x << 9)) & 0xFFFF) + y) & 0xFFFF ^ k
        y = (((y << 2) | (y >> 14)) & 0xFFFF) ^ x
    return x, y


def gn_u16(rk, tok, rows):
    """Counter-based uniform u16 per row (A3 §6.6 Gumbel mode, Run 14 [spec]): block = {tok[13:0], row[17:0]},
    x = block[31:16], y = block[15:0]; u16 = ciphertext x. Same (seed, tok, row) -> same u on the engine and on the VU."""
    rows = np.asarray(rows, np.uint32); blk = ((np.uint32(tok) & 0x3FFF) << 18) | (rows & 0x3FFFF)
    cx, _ = speck32(rk, blk >> 16, blk & 0xFFFF)
    return cx.astype(np.uint32)


def gn_lut(ubits=GN_UBITS, F=GN_F):
    """Gumbel ROM: entry i = round(-ln(-ln((i + 0.5) / 2^ubits)) * 2^F) as int16 (range -2.47 .. +11.78 at 16 b)."""
    u = (np.arange(1 << ubits, dtype=np.float64) + 0.5) / (1 << ubits)
    return np.rint(-np.log(-np.log(u)) * (1 << F)).astype(np.int16)


def gn_scale_csr(T, c, F=GN_F):
    """Firmware: GSCALE (18 b unsigned) and GSH (5 b) with GSCALE / 2^GSH ~= (T / c) / 2^F; c = logit per y LSB (s_x*S/16).
    GSCALE is normalised to [2^17, 2^18) when GSH allows (relative error <= 2^-18)."""
    r = (T / c) / (1 << F)
    gsh = int(np.clip(17 - np.floor(np.log2(r)), 0, 31))
    gs = int(np.clip(np.rint(r * (1 << gsh)), 1, (1 << 18) - 1))
    return gs, gsh


def gn_noise(g_q, gs, gsh):
    """n = (g_q * GSCALE + 2^(GSH-1)) >>> GSH (one 16 x 18 multiply = 1 DSP48E2, round half up, arithmetic shift)."""
    p = np.asarray(g_q, np.int64) * int(gs)
    return (p + ((1 << gsh) >> 1)) >> gsh


def gn_key(y_int, n):
    """Saturating 36-bit add before the tracker pre-filter: key = sat36(y_int + n)."""
    return np.clip(np.asarray(y_int, np.int64) + np.asarray(n, np.int64), Y_MIN, Y_MAX)


def gumbel_unit(y_int, rows, rk, tok, lut, gs, gsh, ubits=GN_UBITS):
    """The whole noise unit for a batch of rows (4 per cycle in hardware). Returns dict(u16, idx, g_q, n, key)."""
    u = gn_u16(rk, tok, rows); idx = u >> (16 - ubits); g = lut[idx].astype(np.int64)
    n = gn_noise(g, gs, gsh)
    return dict(u16=u, idx=idx, g_q=g, n=n, key=gn_key(y_int, n))


def vu_gumbel_pick(z, rows, g_q, invT, F=GN_F):
    """VU side (fp32): score_i = fp32(fp32(z_i) * fp32(1/T)) + fp32(g_q_i * 2^-F) (exact), argmax, ties -> lower row.
    z: refined logits of the K tracker rows (fp32); rows: their row ids; g_q: the same LUT values regenerated for them."""
    z = np.asarray(z, np.float32); g = (np.asarray(g_q, np.float32) * np.float32(2.0 ** -F)).astype(np.float32)
    sc = (z * np.float32(invT)).astype(np.float32) + g
    rows = np.asarray(rows, np.int64)
    best = np.lexsort((rows, -sc.astype(np.float64)))[0]
    return int(rows[best]), sc


# ---- block refine (A3 §5 / §6.6, Run 13; AGU and list format made exact in Run 14) ----
BLK_ROWS = LANES                               # one 16-B beat of a column chunk holds 64 rows


def blk_list(rows):
    """VU: de-duplicate the K tracker rows into sorted 64-row block ids (row >> 6). The scratchpad list at w6 is
    word 0 = n_blocks, words 1..n = block ids (12 b used for the 151 936-row head: 2 374 blocks)."""
    b = np.unique(np.asarray(rows, np.int64) >> 6)
    return b, [len(b)] + [int(v) for v in b]


def blk_descriptor(lay, list_off, tag=0):
    """Block-refine descriptor: M1, all columns hi (N_hi = N_any = d_in), blk_en = w0[31], w6 = list offset."""
    d = descriptor(M1, lay["d_in"], lay["n_tiles"], lay, lay["d_in"], lay["d_in"], tag=tag)
    d[0] |= (1 << 31); d[6] = list_off
    return d


def blk_agu(blocks, lay):
    """Reads of one block-refine job, in issue order (Run 14 [spec]). Per block b (tile tau = b >> 4, beat bb = b & 15),
    per scale group g: the 64 s8 bytes of the block's rows (one 4-beat read at SC_base + tau*ng*1024 + g*1024 + 64*bb),
    then for each column j of g: P0, P1 (N0 region) and R0, R1 (N1 region), one 16-B read each at
    base + tau*d_in*512 + j*512 + {0, 256} + 16*bb. Never crosses 4 KB (16-B aligned, the 64-B s8 read is 64-B aligned).
    Returns a list of (addr, nbeats, kind) with kind 0 = s8, 1 = P0, 2 = P1, 3 = R0, 4 = R1."""
    d_in, ng = lay["d_in"], lay["n_groups"]; out = []
    for b in blocks:
        tau, bb = int(b) >> 4, int(b) & 15
        for g in range(ng):
            out.append((lay["SC_base"] + tau * ng * 1024 + g * 1024 + 64 * bb, 4, 0))
            for j in range(G * g, G * g + G):
                a0 = tau * d_in * COLB + j * COLB + 16 * bb
                out += [(lay["N0_base"] + a0, 1, 1), (lay["N0_base"] + a0 + CHUNK, 1, 2),
                        (lay["N1_base"] + a0, 1, 3), (lay["N1_base"] + a0 + CHUNK, 1, 4)]
    return out


def blk_refine(img, lay, blocks, x):
    """Lanes on the block-refine beat stream (the ordinary M1 lanes; every column hi). Returns y_int (n_blocks, 64)
    = the 64 rows of each block at INT8 (y = sum_g s8 * ((acc0 << 4) + acc1)), plus max |acc| / |y| for width checks."""
    d_in, ng = lay["d_in"], lay["n_groups"]
    reads = blk_agu(blocks, lay); y = np.zeros((len(blocks), BLK_ROWS), np.int64); k = 0; mx = dict(acc=0, y=0)
    per_blk = ng * (1 + 4 * G)
    for bi in range(len(blocks)):
        for g in range(ng):
            a, nb, kind = reads[k]; k += 1; s8 = img[a:a + 64].astype(np.int64)
            acc = np.zeros((2, BLK_ROWS), np.int64); sign = np.zeros(BLK_ROWS, np.int64)
            for j in range(G * g, G * g + G):
                for pt in (PT_P0, PT_P1, PT_R0, PT_R1):
                    a, nb, kind = reads[k]; k += 1
                    c, aid, sg = _decode_vec(pt, beat_codes(img, a), int(x[j]), sign)
                    if pt == PT_P0: sign = sg
                    acc[aid] += c
            mx["acc"] = max(mx["acc"], int(np.abs(acc).max()))
            y[bi] += s8 * ((acc[0] << 4) + acc[1])
        mx["y"] = max(mx["y"], int(np.abs(y[bi]).max()))
    assert k == len(reads) == len(blocks) * per_blk
    return y, mx


# ---- Run 14 fix: segmented (log-domain) Gumbel ROM. A flat u16 ROM has coarse top levels (g = 11.78, 10.68, 10.17 ...):
# exact full-vocabulary TV to softmax up to ~4 % at high-entropy positions [meas, tv_full.py]. The segmented ROM indexes
# by the number s of leading ones of a 32-bit uniform v (= how close u is to 1) and the next b bits, so every segment
# (u in [1 - 2^-s, 1 - 2^-(s+1))) spans ~0.7 nats of g at a step of ~0.7/2^b.
GN_SEG_B = 6                                    # mantissa bits per segment (Run 14 E2c: seg6 TV <= 1.6e-4, 2 048 entries)
GN_SEG_S = 32                                  # segments s = 0..31 -> ROM 32 * 2^b entries


def gn_seg_entry(s, m, b=GN_SEG_B):
    """u interval of ROM entry (s, m): v has s leading ones, a zero, then the b-bit mantissa m (bits past bit 0 read as 0).
    Returns (w_lo, w_hi) with w = 1 - u, and the probability of the entry."""
    k = min(b, max(0, 31 - s))                                  # mantissa bits that exist in a 32-bit v
    if s >= 32: return 0.0, 2.0 ** -32, 2.0 ** -32
    if m & ((1 << (b - k)) - 1): return None                    # unreachable entry (missing low bits are 0)
    mt = m >> (b - k); wid = 2.0 ** -(s + 1 + k)
    w_hi = 2.0 ** -s - mt * wid; return w_hi - wid, w_hi, wid


def gn_lut_seg(b=GN_SEG_B, F=GN_F):
    """Segmented Gumbel ROM: entry (s, m) = round(-ln(-ln(u_mid)) * 2^F), u_mid = the middle of the entry's u interval
    (computed as w = 1 - u to keep the precision); signed 17 b (Q5.11, max ~ 22.2). s = 31 also takes v = all ones.
    Returns (rom int32 [32 * 2^b], prob float64 [32 * 2^b]); unreachable entries get prob 0 and repeat the previous value."""
    n = GN_SEG_S << b; rom = np.zeros(n, np.int32); pr = np.zeros(n)
    for s in range(GN_SEG_S):
        for m in range(1 << b):
            e = gn_seg_entry(s, m, b); i = (s << b) | m
            if e is None: rom[i] = rom[i - 1]; continue
            lo, hi, p = e
            if s == 31: p += 2.0 ** -32                         # v = all ones -> (31, 0)
            wm = 0.5 * (lo + hi); E = -np.log1p(-wm)
            rom[i] = int(np.rint(-np.log(E) * (1 << F))); pr[i] = p
    return rom, pr


def gn_seg_index(v32, b=GN_SEG_B):
    """ROM index from the 32-bit Speck output v = {x, y}: s = leading ones of v (31 if all ones), m = the b bits after the
    first zero (missing bits = 0). Hardware: a 32-b leading-one detector + a barrel shifter."""
    v = np.asarray(v32, np.uint64) & 0xFFFFFFFF; inv = (~v) & 0xFFFFFFFF
    s = np.where(inv == 0, 31, 31 - np.floor(np.log2(np.maximum(inv, 1).astype(np.float64))).astype(np.int64))
    s = np.minimum(s, 31).astype(np.int64)
    sh = (v << (s + 1).astype(np.uint64)) & 0xFFFFFFFF          # drop the ones and the zero
    m = (sh >> np.uint64(32 - b)).astype(np.int64)
    m = np.where(inv == 0, 0, m)
    return (s << b) | m


def gn_v32(rk, tok, rows):
    """Both ciphertext words: v = {x, y} (32 b) for block {tok[13:0], row[17:0]}."""
    rows = np.asarray(rows, np.uint32); blk = ((np.uint32(tok) & 0x3FFF) << 18) | (rows & 0x3FFFF)
    cx, cy = speck32(rk, blk >> 16, blk & 0xFFFF)
    return (cx.astype(np.uint64) << np.uint64(16)) | cy.astype(np.uint64)


def gumbel_unit_seg(y_int, rows, rk, tok, rom, gs, gsh, b=GN_SEG_B):
    """Run-14 noise unit: Speck -> v32 -> (s, m) -> segmented ROM g_q (Q5.11, 17 b) -> n -> sat36 key."""
    v = gn_v32(rk, tok, rows); idx = gn_seg_index(v, b); g = rom[idx].astype(np.int64)
    n = gn_noise(g, gs, gsh)
    return dict(v32=v, idx=idx, g_q=g, n=n, key=gn_key(y_int, n))


# ---- LM-head pass 2 refine unit (A3 §5 / §6.6, Run 31; RTL rtl/bs_refine.sv, block 11) ----
REF_QB, REF_SCB = 1024, 16                     # bytes per row: Q region (1 KB aligned rows), scale region (16 B)


def refine_records(q8, s8, S):
    """Row-major copy split into two regions (Run 31): Q record = 1 024 INT8 q (q = 16 t + r, column order);
    scale record = 16 B: bytes 0..7 s8 of groups 0..7, bytes 8..9 S_i (fp16, little endian), bytes 10..15 zero.
    Returns (qrec uint8 [n, 1024], screc uint8 [n, 16])."""
    q8 = np.atleast_2d(np.asarray(q8, np.int8)); n = q8.shape[0]
    sc = np.zeros((n, REF_SCB), np.uint8); sc[:, :8] = np.atleast_2d(s8).astype(np.uint8)
    sc[:, 8:10] = np.asarray(S, np.float16).reshape(n, 1).view(np.uint8).reshape(n, 2)
    return q8.view(np.uint8), sc


def refine_reads(rows, q_base, sc_base, S=4):
    """Per-port read list of pass 2 (Run 31 read schedule): list entry k (row r): port c reads Q chunk c
    (q_base + 1024 r + 256 c, 16 beats); port k mod 4 first reads the scale beat (sc_base + 16 r, 1 beat).
    Returns [[(addr, beats, kind)] per port], kind 's' or 'q'."""
    out = [[] for _ in range(S)]
    for k, r in enumerate(np.asarray(rows, np.int64)):
        for c in range(S):
            if k % S == c: out[c].append((int(sc_base + REF_SCB * r), 1, "s"))
            out[c].append((int(q_base + REF_QB * r + 256 * c), 16, "q"))
    return out


def refine_ref(xq, s_x, rows, q8, s8, S, invT=None, g_q=None):
    """Golden pass 2 for the K tracker rows (list order): y2 (exact int), z = final scale (A3 §7.5), score
    (= z, or fp32(z * 1/T) + g * 2^-11 in Gumbel mode) and the picked row (max score, ties -> lower row).
    q8 / s8 / S are the rows' records (already indexed by rows)."""
    import vu_a3 as V
    q = np.asarray(q8, np.int64).reshape(len(rows), 8, 128); x = np.asarray(xq, np.int64).reshape(8, 128)
    P = (q * x).sum(2); y2 = (P * np.asarray(s8, np.int64)).sum(1)
    z = V.final_scale(y2, s_x, S)
    if g_q is None:
        o = np.lexsort((np.asarray(rows, np.int64), -np.asarray(z, np.float64)))[0]
        return dict(P=P, y2=y2, z=z, score=z, row=int(rows[o]), idx=int(o))
    row, sc = vu_gumbel_pick(z, rows, g_q, invT)
    return dict(P=P, y2=y2, z=z, score=sc, row=row, idx=int(np.where(np.asarray(rows) == row)[0][0]))


# =============================== Run 41 (2026-12-26 PM): tile height h (NM2 row slices, A4 §7.1) ===============================
# A tile holds h rows instead of 1 024 (h = 1024 >> hs, hs = 0..3 -> h = 1024 / 512 / 256 / 128). Everything per column
# scales with h: a 2-bit plane chunk is h/4 B (h/64 beats), a column h/2 B, a scale-group SC block h B (h/16 beats).
# Descriptor: hs = w6[27:26] for normal (non-topk) descriptors; d_out = h * n_tiles. Drain and reduce walk h/4 addresses.
# At hs = 0 every function below equals its Run-8 / Run-12 counterpart (asserted in sim/2026-12-26_run41_tile_height/).
def tile_h(hs): return T >> hs


def pack_image_h(t, r, s8, mode, hs):
    """DRAM image with h-row tiles. N0 / N1: base + tau*d_in*h/2 + col*h/2 + plane*h/4 + beat*16 (beat b = rows 64b..64b+63);
    SC: SC_base + tau*ng*h + g*h + row. Regions 4 KB aligned as in pack_image."""
    h = tile_h(hs); d_out, d_in = t.shape; assert d_out % h == 0 and d_in % G == 0
    nt, ng, nb, cw = d_out // h, d_in // G, h // LANES, h // 2
    p0, p1, r0, r1 = plane_codes(t, r)
    n0 = np.zeros(nt * d_in * cw, np.uint8)
    n1 = np.zeros(nt * d_in * cw, np.uint8) if mode == M1 else np.zeros(0, np.uint8)
    sc = np.zeros(nt * ng * h, np.uint8)
    for tau in range(nt):
        rows = slice(tau * h, (tau + 1) * h)
        def cb(codes):
            c = codes[rows].T.reshape(d_in, nb, LANES // 4, 4).astype(np.uint8)
            return (c[..., 0] | (c[..., 1] << 2) | (c[..., 2] << 4) | (c[..., 3] << 6)).reshape(d_in, h // 4)
        n0[tau * d_in * cw:(tau + 1) * d_in * cw] = np.concatenate([cb(p0), cb(p1)], 1).reshape(-1)
        if mode == M1:
            n1[tau * d_in * cw:(tau + 1) * d_in * cw] = np.concatenate([cb(r0), cb(r1)], 1).reshape(-1)
        sc[tau * ng * h:(tau + 1) * ng * h] = s8[rows].T.reshape(-1)
    N0_base = 0; N1_base = _align(len(n0)) if mode == M1 else 0
    SC_base = _align(N1_base + len(n1)) if mode == M1 else _align(len(n0))
    img = np.zeros(_align(SC_base + len(sc)), np.uint8)
    img[:len(n0)] = n0
    if mode == M1: img[N1_base:N1_base + len(n1)] = n1
    img[SC_base:SC_base + len(sc)] = sc
    return img, dict(N0_base=N0_base, N1_base=N1_base, SC_base=SC_base, n_tiles=nt, d_in=d_in, n_groups=ng, hs=hs)


def descriptor_h(mode, d_in, n_tiles, lay, N_hi, N_any, hs, **kw):
    """descriptor() + hs in w6[27:26] (chain pointer w6[15:0] stays 0 here)."""
    d = descriptor(mode, d_in, n_tiles, lay, N_hi, N_any, **kw); d[6] = (hs & 3) << 26; return d


def agu_h(e, tau, lay):
    """agu() for h-row tiles: SC entry h B, N0/N1 entry ncols*h/2 B, cut at 4 KB."""
    hs = lay.get("hs", 0); h = tile_h(hs); reg, sc, nc = e[0], e[1], e[2]
    d_in, ng = lay["d_in"], lay["n_groups"]
    if reg == REG_SC: a, n = lay["SC_base"] + tau * ng * h + sc * h, h
    else:
        base = lay["N0_base"] if reg == REG_N0 else lay["N1_base"]
        a, n = base + tau * d_in * (h // 2) + sc * (h // 2), nc * (h // 2)
    out = []
    while n > 0:
        k = min(n, ALIGN - (a % ALIGN)); out.append((a, k // 16)); a += k; n -= k
    return out


def agu16_h(e, tau, lay):
    out = []
    for a, nb in agu_h(e, tau, lay):
        while nb > 0:
            k = min(nb, RD_BEATS); out.append((a, k)); a += 16 * k; nb -= k
    return out


def unit_beats_h(u, hs):
    return sum((64 if e[0] == REG_SC else 32 * e[2]) >> hs for e in u)


def run_matrix_h(img, lay, desc_mode, tiers, x, S=4, promo_en=0, theta=0):
    """Beat-level replay with h-row tiles (same lane / drain / reduce arithmetic as run_matrix; reads from agu16_h).
    Returns y (d_out = n_tiles*h) and stats."""
    hs = lay.get("hs", 0); h = tile_h(hs); nb_c = h // LANES
    d_in, nt, ng = lay["d_in"], lay["n_tiles"], lay["n_groups"]
    ent = plan(tiers, desc_mode, theta); us = units(ent)
    y = np.zeros(nt * h, np.int64); st = dict(beats=0, axi_txn=0, entries=len(ent), units=len(us))
    for tau in range(nt):
        yt = np.zeros(h, np.int64)
        for u in us:
            acc = np.zeros((2, nb_c, LANES), np.int64); sign = np.zeros((nb_c, LANES), np.int64); s8 = np.zeros(h, np.int64)
            for e in u:
                for (a, nb) in agu16_h(e, tau, lay):
                    st["axi_txn"] += 1
                    for k in range(nb):
                        ad = a + 16 * k; st["beats"] += 1
                        if e[0] == REG_SC:
                            off = ad - (lay["SC_base"] + tau * ng * h); r0 = off % h
                            s8[r0:r0 + 16] = img[ad:ad + 16]; continue
                        base = lay["N0_base"] if e[0] == REG_N0 else lay["N1_base"]
                        off = ad - (base + tau * d_in * (h // 2))
                        j = off // (h // 2); pl = (off % (h // 2)) // (h // 4); b = (off % (h // 4)) // 16
                        planned = tiers[j] > 0 if e[0] == REG_N0 else tiers[j] == 2
                        if not (planned or (promo_en and e[0] == REG_N0)): continue
                        pt = (PT_P0 + pl) if e[0] == REG_N0 else (PT_R0 + pl)
                        contrib, aid, sg = _decode_vec(pt, beat_codes(img, ad), int(x[j]), sign[b])
                        if pt == PT_P0: sign[b] = sg
                        acc[aid, b] += contrib
            yt += s8 * ((acc[0] << 4) + acc[1]).reshape(-1)
        y[tau * h:(tau + 1) * h] = yt
    return y, dict(entries=ent, units=us, stats=st)


# =============================== Run 46 (2026-12-29 AM): fp16 Y writer at the reduce output (A4 §7 item 2) ===============================
# A unit applies the A3 §7.5 final scale to its own rows and returns fp16 (A4 §2, §4 Y packet), so the host never sees y_int.
#   z_i  = fp32(y_int_i) * c_i,  c_i = fp32(s_x * 2^-4) * fp32(S_i)          (vu_a3.final_scale, bit for bit)
#   y16_i = fp16(z_i): round to nearest even, fp16 subnormals kept (gradual underflow), |z| beyond the largest fp16 value
#          saturates to +-65504 (0x7BFF / 0xFBFF; no inf on the link), -0 stays -0.
# Where the unit finds its operands (descriptor w0[7] = y16_en; no new descriptor word):
#   s_x : one fp32 word right after x in the scratchpad (x_src + d_in/4), i.e. the A4 X packet "INT8 x + fp32 s_x" as written.
#   S_i : an SS region in DDR right after the SC region of the matrix: SS_base = SC_base + n_tiles * n_groups * h.
#         SS is split into 4 bank sub-regions (one per reduce lane k): sub-region k (at SS_base + k * d_out / 2) holds, in row
#         order, the rows whose bits [5:4] equal k (rows 16k..16k+15, 64+16k.., ...), 2 B each (fp16, little endian).
#         HP port k reads sub-region k into SS bank k, so the loader never has two ports writing one bank.
#   y16 : one 64-b scratchpad word per reduce beat, the 4 rows r + 16k of the beat in lanes k = 0..3 ([16k+15:16k]),
#         at y_dst + tau * h / 4 + (r >> 6) * 16 + (r & 15)  (r = the beat's row inside the tile, r & 0x30 = 0).
#         The Y region is n_tiles * h / 4 words (2 B per row = the A4 Y packet), 4x smaller than the y_int region.
def ss_base(lay):
    return lay["SC_base"] + lay["n_tiles"] * lay["n_groups"] * tile_h(lay.get("hs", 0))


def ss_region(S):
    """fp16 per-row super-scales S (d_out,) -> SS region bytes (4 sub-regions of d_out / 2 B)."""
    S = np.asarray(S, np.float16); d_out = len(S); assert d_out % 64 == 0
    rows = np.arange(d_out)
    return np.concatenate([S[rows[((rows >> 4) & 3) == k]].view(np.uint8) for k in range(4)])


def f32_to_f16_sat(z):
    """fp32 -> fp16 bits (uint16): RNE, subnormals kept, overflow saturates to +-65504. Integer-only reference
    (independent of numpy's cast; Run 46 checks the two against each other)."""
    u = np.asarray(z, np.float32).view(np.uint32).astype(np.int64).ravel()
    s = (u >> 31) & 1; e = (u >> 23) & 0xFF; f = u & 0x7FFFFF
    out = np.zeros(u.shape, np.int64)
    E = e - 127
    m = f | (1 << 23)                                              # 24-b significand, value m * 2^(E-23)
    # normal fp16 (E >= -14): keep 10 fraction bits
    nm = (e != 0) & (E >= -14)
    mant = (m >> 13); g = (m >> 12) & 1; st = (m & 0xFFF) != 0
    mant = mant + (g & (st | (mant & 1)).astype(np.int64))         # 11-b with hidden bit, may carry to 2048
    ee = E + 15 + (mant >> 11); mant = np.where(mant >> 11, mant >> 1, mant)
    nv = (ee << 10) | (mant & 0x3FF)
    nv = np.where(ee >= 31, 0x7BFF, nv)                            # saturate
    out = np.where(nm, nv, out)
    # subnormal fp16 (E < -14): N = round(m * 2^(E+24-23)) = round(m >> (-E-1))
    sb = (e != 0) & (E < -14)
    sh = np.clip(-E - 1, 0, 40)
    q = np.where(sh < 40, m >> np.minimum(sh, 39), 0)
    gb = np.where(sh >= 1, (m >> np.maximum(sh - 1, 0)) & 1, 0)
    stb = np.where(sh >= 2, (m & ((np.int64(1) << np.maximum(sh - 1, 0)) - 1)) != 0, False)
    q = q + (gb & (stb | (q & 1)).astype(np.int64))
    out = np.where(sb, q, out)                                     # q = 1024 -> exponent field 1 (smallest normal)
    out = out | (s << 15)
    return out.astype(np.uint16).reshape(np.shape(z))


def ywr_ref(y_int, s_x, S):
    """Golden Y writer: y_int (d_out,) int, s_x fp32, S (d_out,) fp16 -> (z fp32, y16 bits uint16)."""
    import vu_a3 as V
    z = V.final_scale(np.asarray(y_int, np.int64), np.float32(s_x), np.asarray(S, np.float16))
    return z, f32_to_f16_sat(z)


def y16_words(y16, n_tiles, hs):
    """fp16 row values (n_tiles * h,) -> list of (word offset from y_dst, 64-b word) in reduce-beat order."""
    h = tile_h(hs); y16 = np.asarray(y16, np.uint16).astype(np.uint64); out = []
    for tau in range(n_tiles):
        for blk in range(h // 64):
            for m in range(16):
                r = 64 * blk + m; base = tau * h
                w = 0
                for k in range(4): w |= int(y16[base + r + 16 * k]) << (16 * k)
                out.append((tau * h // 4 + blk * 16 + m, w))
    return out
