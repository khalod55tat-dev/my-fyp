"""Run 32: vectors for the whole two-pass LM head in one descriptor through rtl/bs_core.sv
(w0.topk_en + refine_en: engine -> bs_gumbel -> bs_topk -> bs_refine -> token), from the golden model
(model/golden/bitsieve_a3.py: pass 1 = Run-29 path, pass 2 = refine_ref / refine_records / refine_reads of Run 31).
Case directory (Run-29 files + pass-2 files):
  desc.hex, x.hex, tiers.hex, plan.hex, topk.hex, cnt.hex, csr.hex   as Run 29 (desc has w0.refine_en[6] = 1)
  rf.hex     pass-2 CSRs: RQ_BASE, RSC_BASE, RSX (fp32 bits), RINVT (fp32 bits)
  exp.hex    K refine words {[49:32] row, [31:0] z} in tracker order (scratchpad y_dst + K + i)
  tok.hex    picked row, its score (fp32 bits), its z (fp32 bits) (y_dst + 2K, y_dst + 2K + 1)
  rfd.hex    sparse DRAM image of the K rows' Q / scale records ($readmemh with @ word addresses)
  ddr.hex    pass-1 DRAM image (synthetic cases); real cases share work/run32/img_S2/ddr.hex
  case.json  sizes, golden counts (pass-1 beats / reads, pass-2 beats / reads), pick
Sets:
  syn  -> vectors/syn_*      (random weights, d_in 1024, 2 tiles, padding rows; random pass-2 records)
  real -> work/run32/real_*  (real Qwen3-0.6B tied head: Run-16 uniform-S planes for pass 1 (S2.0), Run-16 per-row-S
          INT8 copy for pass 2, FP-model final hidden state, prompts of Runs 27-31; needs models/qwen3-0.6b and
          work/run16/head_q.npz (headspec.build(), ~5 min if missing))
usage (repo root): python3 sim/2026-12-22_run32_refine_core/gen_vectors.py syn|real"""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); sys.path.insert(0, f"{ROOT}/model")
import bitsieve_a3 as A, vu_a3 as V
R29 = f"{ROOT}/sim/2026-12-17_run29_head_core"; sys.path.insert(0, R29)
import importlib.util
_s = importlib.util.spec_from_file_location("g29", f"{R29}/gen_vectors.py"); G29 = importlib.util.module_from_spec(_s); _s.loader.exec_module(G29)
ROM, _ = A.gn_lut_seg(); ROM = ROM.astype(np.int64)
SEED = 0x1918111009080100
QB_SYN, SCB_SYN = 0x0040_0400, 0x0070_0FF0      # 1 KB / 16 B aligned, not 4 KB aligned (Q rows never cross 4 KB)
QB_REAL, SCB_REAL = 0x0600_0000, 0x0FC0_0000    # after the 79 MB S2.0 image: Q 155.6 MB from 96 MB, scale 2.4 MB at 252 MB


def f32b(v): return int(np.asarray(v, np.float32).view(np.uint32))


def g_for(rows, seed, tok):
    return np.asarray(A.gumbel_unit_seg(np.zeros(len(rows), np.int64), np.asarray(rows), A.speck_round_keys(seed),
                                        tok, ROM, 1, 0)["g_q"], np.int64)


def pass2_files(d, xq, sx, rows, q8, s8, S, qb, scb, gum, T, seed, tok):
    """q8 / s8 / S indexed by row id (full arrays). Writes rf.hex, exp.hex, tok.hex, rfd.hex; returns meta."""
    rows = np.asarray(rows, np.int64); K = len(rows); invT = np.float32(1.0) / np.float32(T)
    g = g_for(rows, seed, tok) if gum else None
    ref = A.refine_ref(xq, sx, rows, q8[rows], s8[rows], S[rows], invT if gum else None, g)
    qrec, screc = A.refine_records(q8[rows], s8[rows], S[rows])
    with open(f"{d}/rf.hex", "w") as f:
        f.write("// RQ_BASE, RSC_BASE, RSX (fp32), RINVT (fp32)\n")
        for v in [qb, scb, f32b(sx), f32b(invT)]: f.write(f"{v & 0xFFFFFFFF:08x}\n")
    zb = np.asarray(ref["z"], np.float32).view(np.uint32)
    with open(f"{d}/exp.hex", "w") as f: f.write("".join(f"{(int(r) << 32) | int(z):016x}\n" for r, z in zip(rows, zb)))
    i = ref["idx"]
    with open(f"{d}/tok.hex", "w") as f:
        f.write(f"{ref['row']:08x}\n{f32b(np.asarray(ref['score'])[i]):08x}\n{int(zb[i]):08x}\n")
    with open(f"{d}/rfd.hex", "w") as f:
        f.write("// sparse image: Q records (64 words) and scale records (1 word) of the K listed rows\n")
        for k, r in enumerate(rows):
            f.write(f"@{(qb + A.REF_QB * int(r)) >> 4:x}\n")
            f.write("".join(qrec[k].reshape(64, 16)[w, ::-1].tobytes().hex() + "\n" for w in range(64)))
            f.write(f"@{(scb + A.REF_SCB * int(r)) >> 4:x}\n{screc[k][::-1].tobytes().hex()}\n")
    rd = A.refine_reads(rows, qb, scb)
    return dict(K=K, gumbel_en=int(gum), T=float(T), q_base=qb, sc_base=scb, sx=float(sx),
                p2_reads=int(sum(len(p) for p in rd)), p2_beats=int(sum(b for p in rd for _, b, _ in p)),
                p2_reads_port=[len(p) for p in rd], pick_row=ref["row"], pick_index=i,
                pick_z=float(np.asarray(ref["z"], np.float32)[i]), pick_score=float(np.asarray(ref["score"], np.float32)[i]),
                y2_bits=int(np.abs(ref["y2"]).max()).bit_length() + 1)


def head_desc_rf(mode, d_in, lay, Nh, Na, th, lk, gum, n_pad):
    d = G29.head_desc(mode, d_in, lay, Nh, Na, th, lk, gum, n_pad)
    d[0] |= 1 << 6                                    # Run 32: refine_en
    return d


def syn():
    rng = np.random.default_rng(32); out = {}; VD = f"{HERE}/vectors"
    cfgs = [  # name, n_tiles, n_pad, log2K, gumbel, T
        ("syn_rf_k64", 2, 300, 6, 0, 1.0),
        ("syn_rf_g16", 2, 300, 4, 1, 0.7),
        ("syn_rf_k256", 2, 700, 8, 0, 1.0),
        ("syn_rf_g128", 3, 1000, 7, 1, 1.5),
    ]
    rk = A.speck_round_keys(SEED); d_in = 1024; mode = A.M0
    for (nm, nt, n_pad, lk, gum, T) in cfgs:
        n_rows = 1024 * nt - n_pad; NR = 1024 * nt
        x = np.clip(np.rint(rng.standard_normal(d_in) * 30 * (1 + 3 * (rng.random(d_in) < 0.05))), -127, 127).astype(np.int64)
        W = rng.standard_normal((NR, d_in)) * (1 + 3 * (rng.random((NR, 1)) < 0.05))
        W[n_rows:] = 3 * np.abs(W[n_rows:]) * np.sign(x + 0.5)[None, :]   # padding rows: large garbage (must be ignored)
        s8w, _S, shw = A.hw_scales(W); t, r = A.quantise(W, shw)
        Nh, Na = A.budgets(mode, 2.0, 0.0, d_in)
        img, lay = A.pack_image(t, r, s8w, mode)
        tiers = A.front_end(x.astype(np.int8), Nh, Na, mode)["tiers"]; ent = A.plan(tiers, mode, 0)
        y = A.reference_int(t, r, s8w, x, tiers)
        yg, _info = A.run_matrix(img, lay, mode, tiers, x, S=4, theta=0); assert (yg == y).all()
        sx = np.float32(0.0371 + 0.001 * lk)
        tok = 777 + lk
        if gum:
            c = 1.0 / float(np.std(y[:n_rows]) * 0.5 + 1); gs, gsh = A.gn_scale_csr(T, c)
            keys = A.gumbel_unit_seg(y, np.arange(len(y)), rk, tok, ROM, gs, gsh)["key"]; csr = (SEED, tok, gs, gsh)
        else:
            keys = y; csr = (0, 0, 0, 0)
        # pass-2 records for every row (synthetic, independent of the pass-1 planes); fp16 S incl. subnormals
        q8 = rng.integers(-127, 128, (NR, 1024)).astype(np.int8); s8 = rng.integers(1, 256, (NR, 8)).astype(np.uint8)
        S = rng.uniform(1e-4, 1e-2, NR).astype(np.float16); sub = rng.random(NR) < 0.5
        S[sub] = rng.uniform(6e-8, 6.1e-5, int(sub.sum())).astype(np.float16)
        desc = head_desc_rf(mode, d_in, lay, Nh, Na, 0, lk, gum, n_pad); d = f"{VD}/{nm}"
        m = G29.write_case(d, desc, x, tiers, ent, lay, keys, n_rows, lk, csr,
                           dict(source=f"synthetic random weights, S2.0, d_in 1024, {nt} tiles, gumbel {gum} T {T}"), img=img)
        rows, _ = A.topk_reference(np.asarray(keys[:n_rows], np.int64), None, 1 << lk)
        m.update(pass2_files(d, x, sx, rows, q8, s8, S, QB_SYN, SCB_SYN, gum, T, SEED, tok))
        assert len(img) < QB_SYN
        json.dump(m, open(f"{d}/case.json", "w"), indent=1); out[nm] = m
        print(nm, m["pick_row"], m["p2_reads"], m["p2_beats"], flush=True)
    json.dump(out, open(f"{VD}/syn_summary.json", "w"), indent=1)


def real():
    sys.path.insert(0, f"{ROOT}/sim/2026-12-10_run16_whole_token")
    import headspec as HS; from headspec import Q
    from tokenizers import Tokenizer
    t0 = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b"); hq = HS.build(); Su = hq["Su"][0]
    tk = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json")
    texts = {"en": "The Malaysian city of Johor Bahru lies at the southern tip of the peninsula, across a narrow strait from Singapore. "
                   "Its university campus is known for engineering research, and many students commute",
             "code": "def moving_average(values, window):\n    total = sum(values[:window])\n    out = [total / window]\n    for i in range(window, len(values)):\n        total +="}
    NV = HS.NV; NT = (NV + 1023) // 1024; n_pad = NT * 1024 - NV
    W = f"{ROOT}/work/run32"; os.makedirs(f"{W}/img_S2", exist_ok=True); out = {}
    rk = A.speck_round_keys(SEED)
    pad = lambda a: np.concatenate([a, np.zeros((NT * 1024 - NV,) + a.shape[1:], a.dtype)])
    img, lay = A.pack_image(pad(hq["tu"]), pad(hq["ru"]), pad(hq["s8u"]), A.M0)
    assert len(img) <= QB_REAL, len(img)
    if not os.path.exists(f"{W}/img_S2/ddr.hex"):
        G29.wr_ddr(f"{W}/img_S2/ddr.hex", img, f"real Qwen3-0.6B head planes (S2); N0 {lay['N0_base']:#x} SC {lay['SC_base']:#x}")
    img_bytes = len(img); del img
    print("image", img_bytes, round(time.time() - t0), flush=True)
    Nh, Na = A.budgets(A.M0, 2.0, 0.0, 1024)
    cases = [("en", "greedy", 9, 0, 1.0), ("en", "gumbel", 7, 1, 1.0), ("code", "greedy", 9, 0, 1.0), ("en", "gumbel", 7, 1, 0.7)]
    for (name, kind, lk, gum, T) in cases:
        ids = tk.encode(texts[name]).ids; p = len(ids) - 1
        hn = Q.hidden(np.array([ids]))[0].astype(np.float32)
        xq, sx = V.q8(hn[p]); xq = np.asarray(xq).reshape(-1).astype(np.int64); sx = np.float32(sx)
        tiers = A.front_end(xq.astype(np.int8), Nh, Na, A.M0)["tiers"]; ent = A.plan(tiers, A.M0, 0)
        y = np.asarray(HS.screen(xq, tiers)[:, 0], np.int64)
        y4 = A.reference_int(hq["tu"][:4096], hq["ru"][:4096], hq["s8u"][:4096], xq, tiers); assert (y4 == y[:4096]).all()
        y = np.concatenate([y, np.zeros(n_pad, np.int64)])
        if gum:
            c = float(np.float32(np.float32(sx) / np.float32(16) * np.float32(Su))); gs, gsh = A.gn_scale_csr(T, c)
            keys = A.gumbel_unit_seg(y, np.arange(len(y)), rk, p, ROM, gs, gsh)["key"]; csr = (SEED, p, gs, gsh)
        else:
            keys = y; csr = (0, 0, 0, 0)
        desc = head_desc_rf(A.M0, 1024, lay, Nh, Na, 0, lk, gum, n_pad)
        cn = f"real_{name}_p{p}_S2{'G' if gum else ''}_K{1 << lk}" + (f"_T{T:.1f}" if gum else "")
        d = f"{W}/{cn}"
        m = G29.write_case(d, desc, xq, tiers, ent, lay, keys, NV, lk, csr,
                           dict(source=f"real Qwen3-0.6B head, S2.0 screen + INT8 pass 2, {'Gumbel T = %.1f' % T if gum else 'greedy'}, prompt {name} position {p} (FP layers)",
                                ddr="work/run32/img_S2/ddr.hex", Su=float(Su), **({"GSCALE": gs, "GSH": gsh, "TOK": p} if gum else {})))
        rows, _ = A.topk_reference(np.asarray(keys[:NV], np.int64), None, 1 << lk)
        m.update(pass2_files(d, xq, sx, rows, hq["q8"], hq["s8"], hq["S"], QB_REAL, SCB_REAL, gum, T, SEED, p))
        # reference: the full INT8 head (every row through pass 2) with the same noise
        yfull = HS.pass2_all(xq)[:, 0]; zfull = V.final_scale(yfull, sx, hq["S"])
        if gum:
            fr, _ = A.vu_gumbel_pick(zfull, np.arange(NV), g_for(np.arange(NV), SEED, p), np.float32(1.0) / np.float32(T))
        else:
            fr = int(np.lexsort((np.arange(NV), -zfull.astype(np.float64)))[0])
        m.update(full_int8_pick=int(fr), two_pass_eq_full=bool(int(fr) == m["pick_row"]), image_bytes=img_bytes,
                 token=tk.decode([m["pick_row"]]))
        json.dump(m, open(f"{d}/case.json", "w"), indent=1); out[cn] = m
        print(cn, m["pick_row"], repr(m["token"]), m["two_pass_eq_full"], round(time.time() - t0), flush=True)
    json.dump(out, open(f"{HERE}/vectors/real_summary.json", "w"), indent=1)


if __name__ == "__main__":
    {"syn": syn, "real": real}[sys.argv[1]]()
