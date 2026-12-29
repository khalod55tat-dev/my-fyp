"""Run 46: test vectors for the fp16 Y writer (rtl/bs_ywr.sv in bs_core, descriptor w0.y16_en[7]), from the golden model
(model/golden/bitsieve_a3.py, Run-41 + Run-46 sections). Each case = one directory in the Run-41 layout plus:
  ddr.hex    : the Run-41 DRAM image with the SS region (per-row fp16 S_i, 4 bank sub-regions) at SS_base = SC_base + n_tiles*ng*h
  desc.hex   : w0[7] = y16_en set
  sx.hex     : fp32 s_x (the word the testbench puts at x_src + d_in/4)
  y16.hex    : expected 64-b words at y_dst + i (i = 0 .. n_tiles*h/4 - 1), golden ywr_ref + y16_words
  y16info.hex: [0] SS beats, [1] SS reads (what the loader adds to BEATS_TOTAL / AXI_TXN per job), [2] rows saturated,
               [3] fp16-subnormal rows, [4] rows flushed to 0
  y.hex / tiers.hex / plan.hex / reads.hex as Run 41 (y_int, for reference)
Every case asserts run_matrix_h == reference_int and ywr_ref == vu_a3.final_scale followed by numpy's fp16 cast (inf ->
saturation).
Sets:
  syn  : synthetic (random weights / activations), M0 / M1 / M3 x hs 0..3 + M1 with moved regions, s_x from a random
         FP vector; plus 3 edge cases: s_x scaled up (rows saturate), down (fp16 subnormals and flushes), and S_i fp16
         subnormal rows -> vectors/syn/<case>                                                          (synthetic)
  real : real Qwen3-0.6B weights x real activations (FP forward of the Run-19 'en' prompt, q8 at the matrix input, so x and
         s_x are real): L13 o N3.0 at hs 0..3, L0 qkv N3.0 hs 3 (32 tiles), L2 down N3.0 at position 0 (the massive
         activation, max |z| 5 803), L27 down S2.5 hs 2, L13 gu N3.5 hs 1 -> work/run46/real/<case>
usage (repo root): python3 sim/2026-12-29_run46_y16_writer/gen_vectors.py [syn] [real]"""
import os, sys, json, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A, vu_a3 as V
sys.path.insert(0, f"{ROOT}/sim/2026-12-26_run41_tile_height")
import importlib.util
spec = importlib.util.spec_from_file_location("g41", f"{ROOT}/sim/2026-12-26_run41_tile_height/gen_vectors.py")
_src = open(spec.origin).read().split("sets = sys.argv")[0]          # reuse the Run-41 helpers (wr, wr_ddr, reads_list, shifted)
G41 = {"__file__": spec.origin}; exec(compile(_src, spec.origin, "exec"), G41)
wr, wr_ddr, reads_list, shifted = G41["wr"], G41["wr_ddr"], G41["reads_list"], G41["shifted"]


def ss_reads(lay, d_out):
    """reads of the SS loader: port k reads d_out/2 B from SS_base + k*d_out/2 in pieces that never cross 256 B."""
    b0 = A.ss_base(lay); n = 0; beats = 0
    for k in range(4):
        a, rem = b0 + k * d_out // 2, d_out // 2
        while rem:
            l = min(rem, 256 - a % 256); n += 1; beats += l // 16; a += l; rem -= l
    return n, beats


def make(d, t, r, s8, S, x, sx, mode, Nh, Na, hs, note, shift=False):
    img, lay = A.pack_image_h(t, r, s8, mode, hs)
    lay = dict(lay, hs=hs)
    if shift: lay, img = shifted(lay, img, mode); lay = dict(lay, hs=hs)
    fe = A.front_end(x, Nh, Na, mode); tiers = fe["tiers"]; ent = A.plan(tiers, mode, 0)
    yref = A.reference_int(t, r, s8, x, tiers)
    y, info = A.run_matrix_h(img, lay, mode, tiers, x)
    assert (y == yref).all(), "run_matrix_h != reference_int"
    d_out = len(y)
    # SS region after SC
    sb = A.ss_base(lay); ss = A.ss_region(S)
    img2 = np.zeros(A._align(max(len(img), sb + len(ss))), np.uint8); img2[:len(img)] = img; img2[sb:sb + len(ss)] = ss
    z, y16 = A.ywr_ref(y, sx, S)
    with np.errstate(over="ignore"):
        ref16 = V.final_scale(y, np.float32(sx), S).astype(np.float16).view(np.uint16)
    ref16 = np.where((ref16 & 0x7FFF) == 0x7C00, (ref16 & 0x8000) | 0x7BFF, ref16)
    assert (ref16 == y16).all(), "integer f2h != numpy cast"
    words = A.y16_words(y16, lay["n_tiles"], hs)
    assert sorted(w for w, _ in words) == list(range(d_out // 4))
    ew = np.zeros(d_out // 4, np.uint64)
    for i, w in words: ew[i] = w
    d_in = len(x)
    desc = A.descriptor_h(mode, d_in, lay["n_tiles"], lay, Nh, Na, hs); desc[0] |= 1 << 7
    os.makedirs(d, exist_ok=True)
    wr(f"{d}/desc.hex", desc, 32, f"descriptor w0..w7, y16_en = w0[7], hs = {hs} ({note})")
    wr(f"{d}/x.hex", x, 8, "x (int8)")
    wr(f"{d}/sx.hex", [int(np.float32(sx).view(np.uint32))], 32, f"s_x fp32 = {float(sx):.6g}")
    wr_ddr(f"{d}/ddr.hex", img2, f"DRAM image h = {A.tile_h(hs)}; N0 {lay['N0_base']:#x} N1 {lay['N1_base']:#x} SC {lay['SC_base']:#x} SS {sb:#x}")
    wr(f"{d}/tiers.hex", tiers, 4, "tier map"); wr(f"{d}/plan.hex", [A.plan_word(e) for e in ent], 32, "Plan RAM entries")
    wr(f"{d}/y.hex", y, 48, "y_int per row (reference)")
    wr(f"{d}/y16.hex", ew, 64, "expected fp16 Y words at y_dst + i (lanes k = rows r + 16k)")
    rl = reads_list(ent, lay)
    wr(f"{d}/reads.hex", rl, 96, "golden engine reads")
    nr, nbt = ss_reads(lay, d_out)
    az = np.abs(z.astype(np.float64)); e16 = (y16 >> 10) & 0x1F
    sat, sub, fl = int((az > 65504).sum()), int(((e16 == 0) & ((y16 & 0x3FF) != 0)).sum()), int(((az > 0) & ((y16 & 0x7FFF) == 0)).sum())
    wr(f"{d}/y16info.hex", [nbt, nr, sat, sub, fl], 32, "SS beats, SS reads, rows saturated, fp16 subnormal rows, rows flushed")
    nb = [((v >> 48) & 0xFF) + 1 for v in rl]
    return dict(hs=hs, h=A.tile_h(hs), mode=mode, d_in=d_in, d_out=d_out, n_tiles=lay["n_tiles"], reads=len(rl), beats=int(sum(nb)),
                ss_reads=nr, ss_beats=nbt, sx=float(sx), max_abs_z=float(az.max()), saturated=sat, f16_subnormal=sub, flushed=fl,
                s_subnormal=int((np.abs(S.astype(np.float64)) < 2.0 ** -14).sum()), y_words=d_out // 4)


sets = sys.argv[1:] or ["syn", "real"]
summ = json.load(open(f"{HERE}/vectors_summary.json")) if os.path.exists(f"{HERE}/vectors_summary.json") else {}
if "syn" in sets:
    rng = np.random.default_rng(46); out = {}
    for hs in range(4):
        for mode, d_in, B, rh in ((A.M0, 256, 2.0, 0.0), (A.M1, 512, 3.0, 0.1), (A.M3, 256, 4.0, 0.0)):
            W = rng.standard_normal((1024, d_in)) * 0.05 * (1 + 3 * (rng.random(d_in) < 0.03))[None]
            xf = (rng.standard_normal(d_in) * (1 + 4 * (rng.random(d_in) < 0.05))).astype(np.float32)
            xq, sx = V.q8(xf); x = xq.astype(np.int64); sx = np.float32(np.asarray(sx).ravel()[0])
            s8, S, shw = A.hw_scales(W); t, r = A.quantise(W, shw); Nh, Na = A.budgets(mode, B, rh, d_in)
            name = f"syn_m{mode}_d{d_in}_hs{hs}"
            out[name] = make(f"{HERE}/vectors/syn/{name}", t, r, s8, S, x, sx, mode, Nh, Na, hs, "synthetic"); print(name, out[name], flush=True)
            if mode == A.M1:
                out[name + "_shift"] = make(f"{HERE}/vectors/syn/{name}_shift", t, r, s8, S, x, sx, mode, Nh, Na, hs, "synthetic, regions moved", True)
                print(name + "_shift", out[name + "_shift"], flush=True)
    # edge cases (M1 d 512, hs 1): s_x up -> saturation, s_x down -> fp16 subnormals / flushes, S_i fp16 subnormal rows
    W = rng.standard_normal((1024, 512)) * 0.05; xf = rng.standard_normal(512).astype(np.float32)
    xq, sx = V.q8(xf); x = xq.astype(np.int64); sx = np.float32(np.asarray(sx).ravel()[0])
    s8, S, shw = A.hw_scales(W); t, r = A.quantise(W, shw); Nh, Na = A.budgets(A.M1, 3.0, 0.1, 512)
    for nm, f in (("edge_sat", 2.0 ** 16), ("edge_sub", 2.0 ** -12), ("edge_tiny", 2.0 ** -20)):
        out[nm] = make(f"{HERE}/vectors/syn/{nm}", t, r, s8, S, x, np.float32(sx * f), A.M1, Nh, Na, 1, f"synthetic, s_x x {f:g}"); print(nm, out[nm], flush=True)
    Wl = W * np.where(np.arange(1024) % 3 == 0, 1e-4, 1.0)[:, None]       # every third row tiny -> S_i fp16 subnormal
    s8, S, shw = A.hw_scales(Wl); t, r = A.quantise(Wl, shw)
    out["edge_ssub"] = make(f"{HERE}/vectors/syn/edge_ssub", t, r, s8, S, x, sx, A.M1, Nh, Na, 0, "synthetic, S_i subnormal rows"); print("edge_ssub", out["edge_ssub"], flush=True)
    summ["syn"] = out
if "real" in sets:
    sys.path.insert(0, f"{ROOT}/model"); import qwen3np as Q
    from tokenizers import Tokenizer
    sys.path.insert(0, f"{ROOT}/sim/2026-12-06_run8_golden_vectors"); import wload
    text = ("The memory wall limits how fast a small language model can generate text on an embedded board. "
            "Each new token needs every weight to be read from DRAM once, so the number of bytes moved per token "
            "sets the speed. A near-memory engine can read fewer bits for the inputs that matter least.")
    tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json"); Q.load(f"{ROOT}/models/qwen3-0.6b")
    ids = np.array([tok.encode(text).ids]); cap = {}
    def lin(xx, w, name): cap[name] = xx.astype(np.float32).copy(); return xx @ w
    Q.hidden(ids, lin)
    want = [("13.o", "N3.0", hs, -1) for hs in range(4)] + [("0.qkv", "N3.0", 3, -1), ("2.down", "N3.0", 0, 0),
            ("27.down", "S2.5", 2, -1), ("13.gu", "N3.5", 1, -1)]
    menu = {"N3.0": (A.M1, 3.0, 0.05), "N3.5": (A.M1, 3.5, 0.1), "S2.5": (A.M0, 2.5, 0.0)}
    out = {}
    for name, pt, hs, pos in want:
        l, g = name.split("."); xf = cap[name][pos]
        xq, sx = V.q8(xf); x = xq.astype(np.int64); sx = np.float32(np.asarray(sx).ravel()[0])
        mode, B, rh = menu[pt]; Nh, Na = A.budgets(mode, B, rh, len(x))
        W = wload.matrix(int(l), g); s8, S, shw = A.hw_scales(W); t, r = A.quantise(W, shw)
        cn = f"en.{name}.p{pos if pos >= 0 else ids.shape[1] - 1}.{pt}.hs{hs}"
        out[cn] = make(f"{ROOT}/work/run46/real/{cn}", t, r, s8, S, x, sx, mode, Nh, Na, hs, f"real Qwen3-0.6B {cn}"); print(cn, out[cn], flush=True)
    summ["real"] = out
json.dump(summ, open(f"{HERE}/vectors_summary.json", "w"), indent=1)
