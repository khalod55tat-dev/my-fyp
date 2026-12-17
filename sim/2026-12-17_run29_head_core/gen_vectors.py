"""Run 29: vectors for the LM-head pass 1 through rtl/bs_core.sv (topk_en / gumbel_en path: engine -> bs_gumbel ->
bs_topk -> scratchpad), from the A3.1 golden model (model/golden/bitsieve_a3.py).
Each case directory (Run-20 layout + head files):
  desc.hex   descriptor w0..w7 with w0.topk_en[25], log2K[29:26], gumbel_en[30], w6[31:16] = n_pad (tb sets w5)
  x.hex, tiers.hex, plan.hex          as Run 8 / 20 (x int8, tier map, Plan RAM entries)
  ddr.hex    DRAM image (synthetic cases); real cases share work/run29/<img>/ddr.hex (+DDR=<file> in the tb)
  topk.hex   expected tracker words in scratchpad order y_dst + i: [57:40] row, [39:0] ok = key + 2^35 (descending)
  cnt.hex    golden beats, golden AXI reads (whole matrix), n_rows
  csr.hex    Gumbel CSRs: GSEED[31:0], GSEED[63:32], TOK, GSCALE, GSH (0 when gumbel_en = 0)
  case.json  sizes, budgets, K, gumbel settings, golden tracker counters (behavioural, index order)
Sets:
  syn   -> vectors/syn_*  (random weights, no model needed; small: d_in 256 / 384, 2-3 tiles, padding rows)
  real  -> work/run29/real_* (real Qwen3-0.6B tied head, Run-16 uniform-S planes, FP-model final hidden state,
           S2.0 screen (M0, N_any 512) or N3.0 (M1); full 149 tiles; needs models/qwen3-0.6b and work/run16/head_q.npz
           (rebuilt by headspec.build() if missing, ~5 min))
Every synthetic case asserts run_matrix (beat-level golden replay) == reference_int; the real ones assert
reference_int == headspec.screen on the first 4 096 rows (the full int64 GEMV does not fit in memory) and use screen().
usage (repo root): python3 sim/2026-12-17_run29_head_core/gen_vectors.py syn|real"""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
SEED = 0x1918111009080100


def wr(path, vals, bits, cmt):
    nd = (bits + 3) // 4; m = (1 << bits) - 1
    with open(path, "w") as f:
        f.write(f"// {cmt}\n"); f.write("".join(f"{int(v) & m:0{nd}x}\n" for v in vals))


def wr_ddr(path, img, cmt):
    w = img.reshape(-1, 16)
    with open(path, "w") as f:
        f.write(f"// {cmt}\n")
        h = w[:, ::-1].tobytes().hex()
        f.write("\n".join(h[32 * i:32 * i + 32] for i in range(len(w))) + "\n")


def read_counts(ent, lay):
    """golden AXI reads of the whole matrix (agu16 order): (reads, beats)."""
    us = A.units(ent); n = b = 0
    for tau in range(lay["n_tiles"]):
        for u in us:
            for e in u:
                for (_a, nb) in A.agu16(e, tau, lay): n += 1; b += nb
    return n, b


def head_desc(mode, d_in, lay, Nh, Na, th, lk, gum, n_pad):
    d = A.descriptor(mode, d_in, lay["n_tiles"], lay, Nh, Na, th, 0)
    d[0] |= (1 << 25) | ((lk & 15) << 26) | ((gum & 1) << 30)
    d[6] = (n_pad & 0xFFFF) << 16
    return d


def write_case(d, desc, x, tiers, ent, lay, keys, n_rows, lk, csr, meta, img=None):
    os.makedirs(d, exist_ok=True); K = 1 << lk
    rows, _ = A.topk_reference(np.asarray(keys[:n_rows], np.int64), None, K)
    ok = (np.asarray(keys, np.int64)[rows] + (1 << 35)).astype(np.uint64)
    wr(f"{d}/desc.hex", desc, 32, "descriptor w0..w7 (Run 29 head: topk_en, log2K, gumbel_en, w6[31:16] n_pad)")
    wr(f"{d}/x.hex", x, 8, "x (int8)")
    wr(f"{d}/tiers.hex", tiers, 4, "tier map (2 hi, 1 lo, 0 skip)")
    wr(f"{d}/plan.hex", [A.plan_word(e) for e in ent], 32, "Plan RAM entries (A3 §6.2)")
    wr(f"{d}/topk.hex", [(int(r) << 40) | int(o) for r, o in zip(rows, ok)], 64, "expected tracker words y_dst + i: [57:40] row [39:0] ok")
    nrd, nb = read_counts(ent, lay)
    wr(f"{d}/cnt.hex", [nb, nrd, n_rows], 32, "golden beats, golden reads, n_rows")
    wr(f"{d}/csr.hex", [csr[0] & 0xFFFFFFFF, csr[0] >> 32, csr[1], csr[2], csr[3]], 32, "GSEED lo, GSEED hi, TOK, GSCALE, GSH")
    if img is not None:
        wr_ddr(f"{d}/ddr.hex", img, f"DRAM image; N0_base {lay['N0_base']:#x} N1_base {lay['N1_base']:#x} SC_base {lay['SC_base']:#x}")
    K_ = K
    _, _, st = A.topk_tracker(np.asarray(keys[:n_rows], np.int64), None, K_, fifo_depth=8, c_ins=8)
    meta = dict(meta, n_rows=int(n_rows), n_tiles=int(lay["n_tiles"]), d_in=int(lay["d_in"]), log2K=lk, K=K_,
                golden_reads=nrd, golden_beats=nb, plan_entries=len(ent), top_row=int(rows[0]),
                golden_tracker_fifo8_cins8={k: int(v) for k, v in st.items()})
    json.dump(meta, open(f"{d}/case.json", "w"), indent=1)
    return meta


def syn():
    rng = np.random.default_rng(29); out = {}
    cfgs = [  # name, mode, d_in, n_tiles, n_pad, B, r_hi, theta, log2K, gumbel
        ("syn_s2_k64", A.M0, 256, 3, 300, 2.0, 0.0, 0, 6, 0),
        ("syn_s2_g16", A.M0, 256, 3, 300, 2.0, 0.0, 0, 4, 1),
        ("syn_n3_k128", A.M1, 384, 2, 0, 3.0, 0.05, 0, 7, 0),
        ("syn_n3_g32", A.M1, 384, 2, 1000, 3.0, 0.05, 1, 5, 1),
    ]
    rk = A.speck_round_keys(SEED); ROM, _ = A.gn_lut_seg(); ROM = ROM.astype(np.int64)
    for (nm, mode, d_in, nt, n_pad, B, rh, th, lk, gum) in cfgs:
        n_rows = 1024 * nt - n_pad
        x = np.clip(np.rint(rng.standard_normal(d_in) * 30 * (1 + 3 * (rng.random(d_in) < 0.05))), -127, 127).astype(np.int64)
        W = rng.standard_normal((1024 * nt, d_in)) * (1 + 3 * (rng.random((1024 * nt, 1)) < 0.05))
        W[n_rows:] = 3 * np.abs(W[n_rows:]) * np.sign(x + 0.5)[None, :]   # padding rows: large garbage aligned with x (y >> real rows; must be ignored)
        s8, _S, shw = A.hw_scales(W); t, r = A.quantise(W, shw)
        Nh, Na = A.budgets(mode, B, rh, d_in)
        img, lay = A.pack_image(t, r, s8, mode)
        tiers = A.front_end(x.astype(np.int8), Nh, Na, mode)["tiers"]; ent = A.plan(tiers, mode, th)
        y = A.reference_int(t, r, s8, x, tiers)
        yg, _info = A.run_matrix(img, lay, mode, tiers, x, S=4, theta=th); assert (yg == y).all()
        if gum:
            c = 1.0 / float(np.std(y[:n_rows]) * 0.5 + 1)   # noise std ~ comparable to the y spread (stress the order)
            gs, gsh = A.gn_scale_csr(1.0, c); tok = 1234 + lk
            keys = A.gumbel_unit_seg(y, np.arange(len(y)), rk, tok, ROM, gs, gsh)["key"]
            csr = (SEED, tok, gs, gsh)
        else:
            keys = y; csr = (0, 0, 0, 0)
        desc = head_desc(mode, d_in, lay, Nh, Na, th, lk, gum, n_pad)
        out[nm] = write_case(f"{HERE}/vectors/{nm}", desc, x, tiers, ent, lay, keys, n_rows, lk, csr,
                             dict(source=f"synthetic random weights, mode {mode}, B {B}, gumbel {gum}"), img=img)
        print(nm, out[nm], flush=True)
    json.dump(out, open(f"{HERE}/vectors/syn_summary.json", "w"), indent=1)


def real():
    sys.path.insert(0, f"{ROOT}/sim/2026-12-10_run16_whole_token"); sys.path.insert(0, f"{ROOT}/model")
    import headspec as HS; from headspec import Q, V
    from tokenizers import Tokenizer
    t0 = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b"); hq = HS.build(); Su = hq["Su"][0]
    tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json")
    texts = {"en": "The Malaysian city of Johor Bahru lies at the southern tip of the peninsula, across a narrow strait from Singapore. "
                   "Its university campus is known for engineering research, and many students commute",
             "code": "def moving_average(values, window):\n    total = sum(values[:window])\n    out = [total / window]\n    for i in range(window, len(values)):\n        total +="}
    NV = HS.NV; NT = (NV + 1023) // 1024; n_pad = NT * 1024 - NV
    W = f"{ROOT}/work/run29"; os.makedirs(W, exist_ok=True); out = {}
    rk = A.speck_round_keys(SEED); ROM, _ = A.gn_lut_seg(); ROM = ROM.astype(np.int64)
    imgs = {}
    for mode, tag in ((A.M0, "S2"), (A.M1, "N3")):
        pad = lambda a: np.concatenate([a, np.zeros((NT * 1024 - NV,) + a.shape[1:], a.dtype)])
        img, lay = A.pack_image(pad(hq["tu"]), pad(hq["ru"]), pad(hq["s8u"]), mode)
        os.makedirs(f"{W}/img_{tag}", exist_ok=True)
        wr_ddr(f"{W}/img_{tag}/ddr.hex", img, f"real Qwen3-0.6B head planes ({tag}); N0 {lay['N0_base']:#x} N1 {lay['N1_base']:#x} SC {lay['SC_base']:#x}")
        imgs[tag] = lay; print("image", tag, len(img), round(time.time() - t0), flush=True); del img
    hidden = {}
    for name, txt in texts.items():
        ids = tok.encode(txt).ids; hidden[name] = (len(ids), Q.hidden(np.array([ids]))[0].astype(np.float32))
    cases = [("en", -1, "S2", 9, 0), ("en", -1, "S2", 7, 1), ("code", -1, "S2", 9, 0), ("en", -1, "N3", 7, 0)]
    for (name, pi, tag, lk, gum) in cases:
        n_ids, hn = hidden[name]; p = n_ids - 1 if pi < 0 else pi
        xq, sx = V.q8(hn[p]); xq = np.asarray(xq).reshape(-1).astype(np.int64)
        mode = A.M0 if tag == "S2" else A.M1
        Nh, Na = A.budgets(A.M0, 2.0, 0.0, 1024) if tag == "S2" else A.budgets(A.M1, 3.0, 0.05, 1024)
        tiers = A.front_end(xq.astype(np.int8), Nh, Na, mode)["tiers"]; ent = A.plan(tiers, mode, 0)
        y = HS.screen(xq, tiers)[:, 0]
        y4 = A.reference_int(hq["tu"][:4096], hq["ru"][:4096], hq["s8u"][:4096], xq, tiers); assert (y4 == y[:4096]).all()
        y = np.concatenate([y, np.zeros(n_pad, np.int64)])
        if gum:
            c = float(np.float32(np.float32(sx) / np.float32(16) * np.float32(Su))); gs, gsh = A.gn_scale_csr(1.0, c)
            keys = A.gumbel_unit_seg(y, np.arange(len(y)), rk, p, ROM, gs, gsh)["key"]; csr = (SEED, p, gs, gsh)
        else:
            keys = y; csr = (0, 0, 0, 0)
        lay = imgs[tag]; desc = head_desc(mode, 1024, lay, Nh, Na, 0, lk, gum, n_pad)
        cn = f"real_{name}_p{p}_{tag}{'G' if gum else ''}_K{1 << lk}"
        out[cn] = write_case(f"{W}/{cn}", desc, xq, tiers, ent, lay, keys, NV, lk, csr,
                             dict(source=f"real Qwen3-0.6B head, {tag} screen, {'Gumbel T = 1' if gum else 'normal mode'}, prompt {name} position {p} (FP layers)",
                                  ddr=f"work/run29/img_{tag}/ddr.hex", sx=float(sx), Su=float(Su),
                                  **({"GSCALE": gs, "GSH": gsh, "TOK": p} if gum else {})))
        print(cn, out[cn], round(time.time() - t0), flush=True)
    json.dump(out, open(f"{HERE}/vectors/real_summary.json", "w"), indent=1)


if __name__ == "__main__":
    {"syn": syn, "real": real}[sys.argv[1]]()
