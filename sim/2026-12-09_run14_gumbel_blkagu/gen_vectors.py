"""Run 14: test vectors for the Gumbel noise unit (GNU) and the block-refine AGU + lanes ($readmemh, format in
vectors/FORMAT_RUN14.md). Golden functions: model/golden/bitsieve_a3.py (Run 14 section).
Cases: gnu_speck (published Speck32/64 vector + 1 023 random), gnu_rom (the segmented Gumbel ROM image), gnu_real (16 384 rows
of a real Qwen3-0.6B screen, firmware CSRs at T = 1), gnu_edge (4 096 synthetic rows: saturation, every GSH, extreme
GSCALE), topk_gumbel_real (Gumbel keys of the whole real screen for the Run-12 tb_topk, K = 32), blk_syn (synthetic M1
matrix, DDR image, 4 blocks), blk_real (the real head layout, the blocks of the real top-32 rows; beat data + y for 4).
usage (repo root, after prep_logits.py): python3 sim/2026-12-09_run14_gumbel_blkagu/gen_vectors.py  (~1 min)"""
import sys, os, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
VD = f"{HERE}/vectors"; os.makedirs(VD, exist_ok=True); summ = {}
def tc(v, bits): return int(v) & ((1 << bits) - 1)
def wr(case, name, lines):
    os.makedirs(f"{VD}/{case}", exist_ok=True); open(f"{VD}/{case}/{name}", "w").write("\n".join(lines) + "\n")
rng = np.random.default_rng(1401)
# ---------------- gnu_speck
keys = [0x1918111009080100] + [int(v) for v in rng.integers(0, 2 ** 64, 1023, dtype=np.uint64)]
pts = [0x6574694C] + [int(v) for v in rng.integers(0, 2 ** 32, 1023, dtype=np.int64)]
L = []
for k, p in zip(keys, pts):
    cx, cy = A.speck32(A.speck_round_keys(k), p >> 16, p & 0xFFFF); L.append(f"{k:016x}{p:08x}{int(cx):04x}{int(cy):04x}")
wr("gnu_speck", "speck.hex", L); summ["gnu_speck"] = dict(n=len(L), first=L[0])
# ---------------- gnu_rom (Run-14 segmented Gumbel ROM, 32 x 2^b entries, Q5.11 in 17 b)
SB = A.GN_SEG_B; lut, lpr = A.gn_lut_seg(SB, 11)
wr("gnu_rom", "rom.hex", [f"{tc(v, 17):05x}" for v in lut])
summ["gnu_rom"] = dict(entries=len(lut), b=SB, min=int(lut.min()), max=int(lut.max()), F=11, reachable=int((lpr > 0).sum()))
# ---------------- gnu_real + topk_gumbel_real
d = np.load(f"{ROOT}/work/run14/logits.npz"); Y, Z, C = d["y"], d["z8"], d["c"]
P = 128; y = Y[P]; T = 1.0; SEED = 0x0123456789ABCDEF; TOK = 7; rk = A.speck_round_keys(SEED)
gs, gsh = A.gn_scale_csr(T, C[P]); V = len(y); allr = np.arange(V)
gu = A.gumbel_unit_seg(y, allr, rk, TOK, lut, gs, gsh)
def gnu_case(case, toks, rows, gss, gshs, ys, seed):
    rk_ = A.speck_round_keys(seed); toks = np.asarray(toks); rows = np.asarray(rows)
    v = np.array([int(A.gn_v32(rk_, int(t), [int(r)])[0]) for t, r in zip(toks, rows)], np.uint64) if len(set(toks.tolist())) > 1 \
        else A.gn_v32(rk_, int(toks[0]), rows)
    idx = A.gn_seg_index(v, SB); g = lut[idx].astype(np.int64)
    n = np.array([int(A.gn_noise(gq, int(a), int(b))) for gq, a, b in zip(g, gss, gshs)])
    k = A.gn_key(ys, n)
    wr(case, "params.hex", [f"{seed:016x}"])
    wr(case, "rows.hex", [f"{tc(t,14):04x}{tc(r,18):05x}{tc(a,18):05x}{tc(b,5):02x}{tc(v_,36):09x}" for t, r, a, b, v_ in zip(toks, rows, gss, gshs, ys)])
    wr(case, "exp.hex", [f"{int(a):08x}{int(i):04x}{tc(b,20):05x}{tc(c,40):010x}{tc(e,36):09x}" for a, i, b, c, e in zip(v, idx, g, n, k)])
    return dict(n=len(rows), max_abs_n=int(np.abs(n).max()), saturated=int(((k == A.Y_MAX) | (k == A.Y_MIN)).sum()))
NR = 16384
summ["gnu_real"] = gnu_case("gnu_real", [TOK] * NR, list(range(NR)), [gs] * NR, [gsh] * NR, y[:NR], SEED)
assert (A.gn_key(y[:NR], gu["n"][:NR]) == gu["key"][:NR]).all()
summ["gnu_real"].update(pos=int(d["pos"][P]), T=T, tok=TOK, GSCALE=gs, GSH=gsh, c=float(C[P]))
NE = 4096; toks = rng.integers(0, 1 << 14, NE); rws = rng.integers(0, 1 << 18, NE)
gss = rng.integers(1, 1 << 18, NE); gss[:64] = (1 << 18) - 1; gshs = rng.integers(0, 32, NE); gshs[:32] = 0
ye = rng.integers(-(1 << 35), 1 << 35, NE); ye[:512:2] = A.Y_MAX - rng.integers(0, 1 << 20, 256); ye[1:512:2] = A.Y_MIN + rng.integers(0, 1 << 20, 256)
summ["gnu_edge"] = gnu_case("gnu_edge", [int(v) for v in toks], [int(v) for v in rws], [int(v) for v in gss], [int(v) for v in gshs], ye, 0xFEDCBA9876543210)
K = 32; key = gu["key"]
rows_t, _, st = A.topk_tracker(key, None, K, c_ins=8, fifo_depth=8, cyc_per_tile=6443)
rr, _ = A.topk_reference(key, None, K); assert (rows_t == rr).all()
wr("topk_gumbel_real", "y.hex", [f"{tc(v,48):012x}" for v in key])
_, ok = A.topk_key(key); wr("topk_gumbel_real", "topk.hex", [f"{(int(r) << 40) | int(ok[r]):016x}" for r in rows_t])
tokv, _ = A.vu_gumbel_pick(Z[P][rows_t], rows_t, gu["g_q"][rows_t], np.float32(1 / T))
ref_full = int(np.argmax(Z[P].astype(np.float32) / np.float32(T) + gu["g_q"].astype(np.float32) * np.float32(2 ** -11)))  # full INT8 head, same g
json.dump(dict(K=K, log2K=5, tracker=st, vu_token=tokv, full_int8_gumbel_token=ref_full, seed=f"{SEED:016x}", tok=TOK, GSCALE=gs, GSH=gsh),
          open(f"{VD}/topk_gumbel_real/expected.json", "w"), indent=1)
summ["topk_gumbel_real"] = dict(K=K, tracker=st, vu_token=tokv, equals_full_head_sample=tokv == ref_full)
# ---------------- blk_syn
W = rng.standard_normal((2048, 256)).astype(np.float32); W[:, 7] *= 6
s8, S, shw = A.hw_scales(W); t, r = A.quantise(W, shw); img, lay = A.pack_image(t, r, s8, A.M1)
x = rng.integers(-127, 128, 256); x[3] = -127; blocks = np.array([0, 5, 17, 31])
def blk_case(case, img_, lay, blocks, x, yref, ddr=None, ndata=None):
    _, lst = A.blk_list(blocks * 64); desc = A.blk_descriptor(lay, 0x200)
    wr(case, "desc.hex", [f"{w & 0xFFFFFFFF:08x}" for w in desc]); wr(case, "list.hex", [f"{v:08x}" for v in lst])
    wr(case, "x.hex", [f"{tc(v,8):02x}" for v in x])
    rd = A.blk_agu(blocks, lay); wr(case, "reads.hex", [f"{a:08x}{nb:x}{k:x}" for a, nb, k in rd])
    nd = len(blocks) if ndata is None else ndata
    yv, mx = A.blk_refine(img_, lay, blocks[:nd], x)
    assert (yv.reshape(-1) == yref).all(), case
    wr(case, "y.hex", [f"{tc(v,48):012x}" for v in yv.reshape(-1)])
    if ddr is not None: wr(case, "ddr.hex", ddr)
    else:
        bt = []
        for a, nb, k in rd[:nd * len(rd) // len(blocks)]:
            for q in range(nb): bt.append(bytes(img_[a + 16 * q:a + 16 * q + 16])[::-1].hex())
        wr(case, "beats.hex", bt)
    return dict(blocks=len(blocks), data_blocks=nd, reads=len(rd), bytes=int(sum(16 * nb for _, nb, _ in rd)), max_acc=mx["acc"], max_y=mx["y"])
rows = (blocks[:, None] * 64 + np.arange(64)).reshape(-1)
ref = A.reference_int(t, r, s8, x, np.full(256, 2))[rows]
ddr = [bytes(img[a:a + 16])[::-1].hex() for a in range(0, len(img), 16)]
summ["blk_syn"] = blk_case("blk_syn", img, lay, blocks, x, ref, ddr=ddr); summ["blk_syn"]["image_bytes"] = len(img)
# ---------------- blk_real: the real head, uniform-S planes (A3 §4 head rule), blocks of the real top-32 rows
hp = np.load(f"{ROOT}/work/run14/head_planes.npz"); tU, rU, s8u = hp["t"], hp["r"], hp["s8u"]
nt = (V + 1023) // 1024; din = 1024; ng = 8
N1b = A._align(nt * din * 512); SCb = A._align(N1b + nt * din * 512)
layF = dict(N0_base=0, N1_base=N1b, SC_base=SCb, n_tiles=nt, d_in=din, n_groups=ng)
bl, _ = A.blk_list(rows_t); ND = 4
class VImg:
    """Global head image, built lazily per tile from pack_image of that tile's 1024 rows (rows >= V are zero)."""
    def __init__(s): s.c = {}
    def tile(s, tau):
        if tau not in s.c:
            a, b = tau * 1024, min(V, tau * 1024 + 1024); tt = np.zeros((1024, din), np.int8); rr_ = tt.copy(); ss = np.ones((1024, ng), np.uint8)
            tt[:b - a] = tU[a:b]; rr_[:b - a] = rU[a:b]; ss[:b - a] = s8u[a:b]; s.c[tau] = A.pack_image(tt, rr_, ss, A.M1)
        return s.c[tau]
    def __getitem__(s, sl):
        a = sl.start
        for base, sz, key in ((0, nt * din * 512, "N0_base"), (N1b, nt * din * 512, "N1_base"), (SCb, nt * ng * 1024, "SC_base")):
            if base <= a < base + sz:
                per = din * 512 if key != "SC_base" else ng * 1024
                tau, off = (a - base) // per, (a - base) % per; im, ll = s.tile(tau)
                return im[ll[key] + off:ll[key] + off + (sl.stop - a)]
        raise IndexError(a)
h = np.load(f"{ROOT}/work/run13/h_FP.npz")["h"][::3][P]; sx = np.abs(h).max() / 127.0
xr = np.clip(np.rint(h / sx), -127, 127).astype(np.int64)
rows4 = (bl[:ND, None] * 64 + np.arange(64)).reshape(-1)
ref4 = A.reference_int(tU[rows4], rU[rows4], s8u[rows4], xr, np.full(din, 2))
summ["blk_real"] = blk_case("blk_real", VImg(), layF, bl, xr, ref4, ndata=ND)
summ["blk_real"].update(pos=int(d["pos"][P]), K=K, rows_from="topk_gumbel_real")
open(f"{VD}/FORMAT_RUN14.md", "w").write(open(f"{HERE}/FORMAT_RUN14.md").read()) if os.path.exists(f"{HERE}/FORMAT_RUN14.md") else None
json.dump(summ, open(f"{HERE}/vectors_summary.json", "w"), indent=1); print(json.dumps(summ, indent=1, default=str))
