"""BitSieve shared-fetch golden model (A5 draft, 29 Dec 2026): one steered plane stream serves K tokens. Bit-exact target of rtl/sf/.

Difference to bitsieve_a3.py (the K = 1, {8, 4, skip} engine):
  weights   : 8-bit offset-binary code u = clip(floor(w / s), -128, 127) + 128 with s = max|w| / 128 per (row, 128-column group), stored as four
              2-bit planes P0 = u[7:6], P1 = u[5:4], R0 = u[3:2], R1 = u[1:0]. Every bit is a +-1 digit, so any prefix of the planes decodes to
              the midpoint of its interval: value = s/2 * sum over the planes read of digit(p) * 4^(3-p), digit = 2*(2*hi-1) + (2*lo-1) in {-3,-1,1,3}.
  layout    : inside a tile the planes lie region by region: N0 = [P0 of all columns][P1 of all columns], N1 = [R0 ...][R1 ...]; a plane of a
              column is h/4 bytes, so neighbouring columns of one plane are one burst. Scales (SC) as in A3 section 5.
  front-end : score a_j = sum over the K tokens of |x_jk| (XB-bit signed x), half-octave bin b_j = 2e + m (0 if a = 0). One cut c per matrix:
              a column in bin b gets 1 + (b >= c+3) + (b >= c+6) + (b >= c+10) planes if b >= c, else 0. c = lowest value whose total stays
              within the budget (in planes); the planes left over go, in column order, to the columns one bin below a step.
  y         : for each token k, y_ik = sum over groups s8_ig * sum over fetched columns x_jk * code_ij (integer), then * S_i/2 * s_xk (float).
"""
import numpy as np
T, G, ALIGN = 1024, 128, 4096
STEP = (0, 3, 6, 10); NEAR = (0, 2, 6, 10); REG_SC, REG_N0, REG_N1 = 0, 1, 2

def hw_scales(w):
    """w (d_out, d_in): s8 (d_out, ng) uint8, S (d_out,) fp16, step s_hw = S * s8 >= max|w| / 128"""
    d_out, d_in = w.shape; s = np.abs(w.reshape(d_out, d_in // G, G)).max(2).astype(np.float64) / 128; m = s.max(1); m[m == 0] = 1e-8; S = (m / 255).astype(np.float16); S[S == 0] = np.float16(6e-8)
    s8 = np.clip(np.ceil(s / S.astype(np.float64)[:, None] - 1e-9), 1, 255).astype(np.uint8); return s8, S, S.astype(np.float64)[:, None] * s8
def quantise(w, s_hw):
    d_out, d_in = w.shape; return (np.clip(np.floor(w.reshape(d_out, -1, G) / s_hw[:, :, None]), -128, 127) + 128).reshape(d_out, d_in).astype(np.uint8)
def planes_of(u): return [(u >> 6) & 3, (u >> 4) & 3, (u >> 2) & 3, u & 3]
def digit(code): return 2 * (2 * (code.astype(np.int64) >> 1) - 1) + (2 * (code.astype(np.int64) & 1) - 1)

def chunk(c): c = c.reshape(-1, 4).astype(np.uint8); return c[:, 0] | (c[:, 1] << 2) | (c[:, 2] << 4) | (c[:, 3] << 6)
def _al(n): return (n + ALIGN - 1) // ALIGN * ALIGN
def pack_image(u, s8, hs=0):
    d_out, d = u.shape; h = T >> hs; nt = d_out // h; ng = d // G; assert d_out % h == 0; P = planes_of(u); cb = h // 4
    reg = [np.zeros(nt * d * 2 * cb, np.uint8) for _ in range(2)]; sc = np.zeros(nt * ng * h, np.uint8)
    for t in range(nt):
        rows = slice(t * h, t * h + h)
        for p in range(4): reg[p >> 1][(t * 2 + (p & 1)) * d * cb:(t * 2 + (p & 1) + 1) * d * cb] = chunk(P[p][rows].T.reshape(-1))
        sc[t * ng * h:(t + 1) * ng * h] = s8[rows].T.reshape(-1)
    b1 = _al(len(reg[0])); b2 = b1 + _al(len(reg[1])); img = np.zeros(_al(b2 + len(sc)), np.uint8); img[:len(reg[0])] = reg[0]; img[b1:b1 + len(reg[1])] = reg[1]; img[b2:b2 + len(sc)] = sc
    return img, dict(N0_base=0, N1_base=b1, SC_base=b2, n_tiles=nt, d_in=d, hs=hs)

def score(x, sh=None):
    """joint score, x (K, d). Run 50: sh (K,) = right shift of every token's |x| (0..3), so that a guessed token counts less than a certain one"""
    a = np.abs(np.asarray(x, np.int64)); return (a if sh is None else a >> np.asarray(sh, np.int64)[:, None]).sum(0)
def log_bin(v):
    v = np.asarray(v, np.int64); e = np.zeros_like(v)
    for k in range(1, 20): e = np.where(v >> k > 0, k, e)
    return np.where(v == 0, 0, 2 * e + np.where(e == 0, 1, (v >> np.maximum(e - 1, 0)) & 1))
def front_end(x, budget, NB=22, sh=None, STEP=STEP):
    """STEP = NEAR (Run 53) for passes of 2 to 4 tokens. Returns bins, histogram, cut (NB = nothing fetched below a step), left, planes per column (0..4)"""
    bn = log_bin(score(x, sh)); H = np.bincount(bn, minlength=NB + 12); H[0] = 0; use, cut = 0, NB
    for c in range(NB - 1, 0, -1):
        n = use + sum(int(H[c + s]) for s in STEP)
        if n > budget: break
        use, cut = n, c
    left = budget - use; pl = np.zeros(len(bn), np.int64); r = left
    for j, b in enumerate(bn):
        p = sum(b >= cut + s for s in STEP)
        if b > 0 and any(b == cut + s - 1 for s in STEP) and r > 0: p += 1; r -= 1
        pl[j] = p
    return dict(bins=bn, hist=H[:NB], cut=cut, left=left, planes=pl)

def plan(pl):
    """entries (region, start column, columns, plane field 1 / 2 = first / second plane of the region, group_end, last)"""
    ent = []
    for g in range(len(pl) // G):
        q = pl[g * G:(g + 1) * G]; ge = []
        if (q > 0).any(): ge.append([REG_SC, g, 0, 3, 0, 0])
        for p in range(4):
            e = np.flatnonzero(np.diff(np.concatenate([[0], (q > p) * 1, [0]])))
            ge += [[1 + (p >> 1), g * G + int(a), int(b - a), 1 + (p & 1), 0, 0] for a, b in zip(e[::2], e[1::2])]
        if ge: ge[-1][4] = 1
        ent += ge
    if ent: ent[-1][5] = 1
    return ent
def plan_word(e): return (e[0] << 30) | (e[1] << 18) | (e[2] << 10) | (e[3] << 8) | (e[4] << 7) | (e[5] << 6)

def reads(ent, lay):
    """every AXI read of the matrix (address, beats), tile by tile: 256-B reads, cut at 4 KB"""
    out = []; h = T >> lay["hs"]; cb = h // 4; d = lay["d_in"]
    for t in range(lay["n_tiles"]):
        for reg, sc, nc, pf, _, _ in ent:
            if reg == REG_SC: a, n = lay["SC_base"] + (t * (d // G) + sc) * h, h
            else: a, n = lay["N0_base" if reg == 1 else "N1_base"] + ((2 * t + pf - 1) * d + sc) * cb, nc * cb
            while n > 0: k = min(256, n, ALIGN - a % ALIGN); out.append((a, k // 16)); a += k; n -= k
    return out

def y_int(u, s8, x, pl):
    """integer outputs (K, d_out)"""
    P = planes_of(u); code = sum(np.where(pl[None] > p, digit(P[p]) * 4 ** (3 - p), 0) for p in range(4)); d_out, d = u.shape; x = np.asarray(x, np.int64)
    acc = np.einsum("igj,kgj->kig", code.reshape(d_out, d // G, G), x.reshape(len(x), d // G, G)); assert np.abs(acc).max() < 1 << 23, np.abs(acc).max()
    y = (acc * s8.astype(np.int64)[None]).sum(2); assert np.abs(y).max() < 1 << 35; return y

# ---------------- LM head by word clusters (Run 48, 30 Dec 2026): rtl/sf/bsf_head.sv
def tile_bins(yp, w, used, sh, flags=None, bonus=0):
    """yp (K, C) integer probe outputs, w (K,) 8-bit weights (s_xk relative to the largest), used (K,) bool -> distance bin of every tile, 0 = best tile of some token, 32 = far away.
    flags (C,) bool (Run 49): tiles that hold a word of the text so far; they get bonus bins off, not below 0"""
    yp = np.asarray(yp, np.int64); g = np.minimum((yp.max(1, keepdims=True) - yp) >> sh, (1 << 24) - 1); b = ((g * np.asarray(w, np.int64)[:, None]) >> 19)[np.asarray(used, bool)].min(0)
    if flags is not None: b = np.where(np.asarray(flags, bool), np.maximum(b - bonus, 0), b)
    return np.minimum(b, 32)
def tile_cut(bins, bmax, p_max):
    """one cut: bins are added from 0 up to bmax while at most p_max tiles are chosen (bin 0 always); the list in the order of the reduce stage, at most p_max long"""
    H = np.bincount(bins, minlength=33); n, cut = int(H[0]), 1
    while cut <= bmax and n + H[cut] <= p_max: n += int(H[cut]); cut += 1
    t = np.flatnonzero(bins < cut); return t[np.lexsort(((t >> 4) & 3, t & 15, t >> 6))][:p_max]
def cut_setting(limit):
    """distance limit in units of y_int x 255 -> (sh, bmax) with bmax in 16 .. 31 where possible"""
    sh = max(0, int(np.ceil(np.log2(max(limit, 1) / (32 << 19))))); return sh, int(np.clip(round(limit / (1 << (19 + sh))) - 1, 0, 31))
def token_weights(s):
    """relative x scales of the K tokens as 8-bit numbers"""
    s = np.asarray(s, np.float64); return np.clip(np.round(255 * s / s.max()), 1, 255).astype(np.int64)
def list_reads(ent, lay, tiles):
    """reads() for a list of tiles: list entry i is fetched from the addresses of tile tiles[i]"""
    one = dict(lay, n_tiles=1); h = T >> lay["hs"]; d = lay["d_in"]; out = []
    for t in tiles: out += reads(ent, dict(one, N0_base=lay["N0_base"] + t * d * h // 2, N1_base=lay["N1_base"] + t * d * h // 2, SC_base=lay["SC_base"] + t * d // G * h))
    return out

# ---------------- dense 4-bit read on the same engine (Run 53, 2 Jan 2027): bsf_engine input dense, rtl/sf/bsf_fixplan.sv. Image, reads() and y_int() as above with 2 planes for every column
def plan_dense(d):
    """the same three entries for every group: scales, P0 and P1 of all 128 columns. plan() gives the same list when every column has 2 planes"""
    ent = []
    for g in range(d // G): ent += [[REG_SC, g, 0, 3, 0, 0], [REG_N0, g * G, G, 1, 0, 0], [REG_N0, g * G, G, 2, 1, 0]]
    ent[-1][5] = 1; return ent
