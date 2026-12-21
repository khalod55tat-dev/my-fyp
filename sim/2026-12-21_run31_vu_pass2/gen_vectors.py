"""Run 31: vectors for RTL block 11 (rtl/bs_refine.sv, LM-head pass 2) from the golden model
(model/golden/bitsieve_a3.py refine_records / refine_reads / refine_ref, vu_gumbel_pick; Run-16 headspec for real data).
Case directory:
  cfg.hex   n_rows, q_base, sc_base, s_x (fp32 bits), 1/T (fp32 bits), gumbel_en, TOK, GSEED[31:0], GSEED[63:32]
  x.hex     64 words of 128 b (x[16w + j] at byte j)
  rows.hex  K row ids in list (tracker) order
  exp.hex   K result words {[49:32] row, [31:0] z} in list order
  tok.hex   picked row, its score (fp32 bits), its z (fp32 bits)
  ddr.hex   sparse DRAM image ($readmemh with @word addresses): the K rows' Q records and scale records only
  case.json sizes, read counts, golden notes
Sets:
  syn  -> vectors/syn_*      (random rows, no model; K 512 / 64 / 5 / 1, ties, zero x, max |y2| (34 b), Gumbel)
  real -> work/run31/real_*  (real Qwen3-0.6B tied head: Run-16 per-row-S INT8 copy, FP-model final hidden state,
          S2.0 screen + golden tracker order; greedy K 512 and Gumbel K 128 at T 0.7 / 1.0 / 1.5; needs
          models/qwen3-0.6b and work/run16/head_q.npz (headspec.build(), ~5 min if missing))
usage (repo root): python3 sim/2026-12-21_run31_vu_pass2/gen_vectors.py syn|real"""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); sys.path.insert(0, f"{ROOT}/model")
import bitsieve_a3 as A, vu_a3 as V
ROM, _ = A.gn_lut_seg(); ROM = ROM.astype(np.int64)
SEED = 0x1918111009080100                      # Run 27-30 real Gumbel key (Beaulieu test key)
QB_SYN, SCB_SYN = 0x0123_4400, 0x0ABC_DEF0     # relocated bases (1 KB / 16 B aligned, not 4 KB / 256 B)
QB_REAL, SCB_REAL = 0x0010_0000, 0x0A00_0000   # real layout: Q region 155.6 MB from 1 MB, scale region 2.4 MB at 160 MB


def f32b(v): return int(np.asarray(v, np.float32).view(np.uint32))


def g_for(rows, seed, tok):
    return np.asarray(A.gumbel_unit_seg(np.zeros(len(rows), np.int64), np.asarray(rows), A.speck_round_keys(seed),
                                        tok, ROM, 1, 0)["g_q"], np.int64)


def write_case(d, xq, sx, rows, q8, s8, S, qb, scb, gum=0, T=1.0, seed=0, tok=0, meta=None):
    """q8 / s8 / S: records of the listed rows (in list order)."""
    os.makedirs(d, exist_ok=True); rows = np.asarray(rows, np.int64); K = len(rows)
    invT = np.float32(1.0) / np.float32(T)
    g = g_for(rows, seed, tok) if gum else None
    ref = A.refine_ref(xq, sx, rows, q8, s8, S, invT if gum else None, g)
    qrec, screc = A.refine_records(q8, s8, S)
    with open(f"{d}/cfg.hex", "w") as f:
        for v in [K, qb, scb, f32b(sx), f32b(invT), gum, tok, seed & 0xFFFFFFFF, seed >> 32]: f.write(f"{v & 0xFFFFFFFF:08x}\n")
    xb = np.asarray(xq, np.int64).astype(np.int8).view(np.uint8).reshape(64, 16)
    with open(f"{d}/x.hex", "w") as f: f.write("".join(xb[w, ::-1].tobytes().hex() + "\n" for w in range(64)))
    with open(f"{d}/rows.hex", "w") as f: f.write("".join(f"{r:05x}\n" for r in rows))
    zb = np.asarray(ref["z"], np.float32).view(np.uint32)
    with open(f"{d}/exp.hex", "w") as f: f.write("".join(f"{(int(r) << 32) | int(z):016x}\n" for r, z in zip(rows, zb)))
    i = ref["idx"]
    with open(f"{d}/tok.hex", "w") as f:
        f.write(f"{ref['row']:08x}\n{f32b(np.asarray(ref['score'])[i]):08x}\n{int(zb[i]):08x}\n")
    with open(f"{d}/ddr.hex", "w") as f:
        f.write("// sparse image: Q records (64 words) and scale records (1 word) of the listed rows\n")
        for k, r in enumerate(rows):
            f.write(f"@{(qb + A.REF_QB * int(r)) >> 4:x}\n")
            f.write("".join(qrec[k].reshape(64, 16)[w, ::-1].tobytes().hex() + "\n" for w in range(64)))
            f.write(f"@{(scb + A.REF_SCB * int(r)) >> 4:x}\n{screc[k][::-1].tobytes().hex()}\n")
    rd = A.refine_reads(rows, qb, scb)
    m = dict(K=K, gumbel_en=int(gum), T=float(T), tok=int(tok), seed=f"{seed:016x}", q_base=qb, sc_base=scb,
             reads=[len(p) for p in rd], beats=[sum(b for _, b, _ in p) for p in rd], bytes=int(K * (1024 + 16)),
             y2_absmax=int(np.abs(ref["y2"]).max()), y2_bits=int(np.abs(ref["y2"]).max()).bit_length() + 1,
             P_absmax=int(np.abs(ref["P"]).max()), pick_row=ref["row"], pick_index=i,
             ties=int(np.sum(np.asarray(ref["score"], np.float32) == np.asarray(ref["score"], np.float32)[i]) - 1))
    if meta: m.update(meta)
    json.dump(m, open(f"{d}/case.json", "w"), indent=1)
    return m


def syn():
    rng = np.random.default_rng(31); VD = f"{HERE}/vectors"; NVs = 4096; out = {}
    q8 = rng.integers(-127, 128, (NVs, 1024)).astype(np.int8); s8 = rng.integers(1, 256, (NVs, 8)).astype(np.uint8)
    S = rng.uniform(1e-4, 1e-2, NVs).astype(np.float16)
    x = rng.integers(-127, 128, 1024); sx = np.float32(0.0371)

    def case(name, rows, xx=x, s=sx, **kw):
        rows = np.asarray(rows, np.int64)
        out[name] = write_case(f"{VD}/{name}", xx, s, rows, q8[rows], s8[rows], S[rows], QB_SYN, SCB_SYN, **kw)
        print(name, out[name]["pick_row"], out[name]["y2_bits"], flush=True)
    case("syn_k512", rng.permutation(NVs)[:512])
    case("syn_k64", rng.permutation(NVs)[:64])
    case("syn_k5", rng.permutation(NVs)[:5])
    case("syn_k1", [NVs - 1])
    # ties: rows 100, 900, 2000, 3000 get identical records; listed higher row first; plus 60 random rows below them
    tie = [3000, 2000, 900, 100]
    for r in tie[:-1]: q8[r] = q8[100]; s8[r] = s8[100]; S[r] = S[100]
    others = [r for r in rng.permutation(NVs) if r not in tie][:60]
    # make the tied rows the maximum: scale x so the tie row has the largest z among the listed ones
    case("syn_ties", others[:30] + tie + others[30:], xx=np.sign(q8[100].astype(np.int64)) * 127)
    case("syn_zero_x", rng.permutation(NVs)[:37], xx=np.zeros(1024, np.int64))                  # all z = +0: lowest row
    # max |y2|: rows 10..41 q = +-127 matching x signs (positive y2), rows 50..81 opposite (negative y2), s8 = 255
    sg = np.where(rng.random(1024) < 0.5, -1, 1); xm = 127 * sg
    for r in range(10, 42): q8[r] = 127 * sg; s8[r] = 255
    for r in range(50, 82): q8[r] = -127 * sg; s8[r] = 255
    case("syn_maxy", list(range(50, 82)) + list(range(10, 42)), xx=xm)
    # fp16 subnormal S_i (71 % of the real head's per-row scales are fp16 subnormals, 3.1e-5 .. 6.1e-5)
    sub = rng.permutation(NVs)[:96]; S[sub] = rng.uniform(6e-8, 6.1e-5, 96).astype(np.float16)
    case("syn_subS", sub)
    case("syn_g128", rng.permutation(NVs)[:128], gum=1, T=0.7, seed=0x0123456789ABCDEF, tok=5)
    case("syn_g512", rng.permutation(NVs)[:512], gum=1, T=1.5, seed=0xFEDCBA9876543210, tok=16383)
    case("syn_g7", rng.permutation(NVs)[:7], gum=1, T=1.0, seed=SEED, tok=300)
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
    W = f"{ROOT}/work/run31"; os.makedirs(W, exist_ok=True); out = {}
    Nh, Na = A.budgets(A.M0, 2.0, 0.0, 1024)
    for name, txt in texts.items():
        ids = tk.encode(txt).ids; hn = Q.hidden(np.array([ids]))[0].astype(np.float32)
        poss = [len(ids) - 1, len(ids) // 2, 4] if name == "en" else [len(ids) - 1, len(ids) // 2]
        for p in poss:
            xq, sx = V.q8(hn[p]); xq = np.asarray(xq).reshape(-1); sx = np.float32(sx)
            tS = A.front_end(xq.astype(np.int8), Nh, Na, A.M0)["tiers"]
            y = np.asarray(HS.screen(xq, tS)[:, 0], np.int64)
            yfull = HS.pass2_all(xq)[:, 0]; zfull = V.final_scale(yfull, sx, hq["S"])     # full INT8 head (reference)
            full_greedy = int(np.lexsort((np.arange(len(zfull)), -zfull.astype(np.float64)))[0])
            tag = f"{name}_p{p}"
            rows, _ = A.topk_reference(y, None, 512)                                        # tracker order
            m = write_case(f"{W}/real_{tag}_greedy_K512", xq, sx, rows, hq["q8"][rows], hq["s8"][rows], hq["S"][rows],
                           QB_REAL, SCB_REAL, meta=dict(source=f"real Qwen3-0.6B head, {name} position {p}, S2.0 screen, greedy K 512",
                                                        full_int8_greedy=full_greedy, screen_rank_of_full=int(np.where(rows == full_greedy)[0][0]) if full_greedy in rows else -1))
            m["two_pass_eq_full"] = bool(m["pick_row"] == full_greedy); out[f"real_{tag}_greedy_K512"] = m
            c = float(np.float32(np.float32(sx) / np.float32(16) * np.float32(Su)))
            for T in ([1.0, 0.7, 1.5] if p == poss[0] else [1.0]):
                gs, gsh = A.gn_scale_csr(T, c)
                key = A.gumbel_unit_seg(y, np.arange(len(y)), A.speck_round_keys(SEED), p, ROM, gs, gsh)["key"]
                rows, _ = A.topk_reference(np.asarray(key, np.int64), None, 128)
                # same noise on the full INT8 head: does the K = 128 pick equal the full-vocabulary Gumbel argmax?
                gall = g_for(np.arange(len(y)), SEED, p)
                invT = np.float32(1.0) / np.float32(T)
                fr, _ = A.vu_gumbel_pick(zfull, np.arange(len(y)), gall, invT)
                d = f"{W}/real_{tag}_gumbel_T{T:.1f}_K128"
                m = write_case(d, xq, sx, rows, hq["q8"][rows], hq["s8"][rows], hq["S"][rows], QB_REAL, SCB_REAL, gum=1, T=T,
                               seed=SEED, tok=p, meta=dict(source=f"real Qwen3-0.6B head, {name} position {p}, S2.0 screen + Gumbel keys (GSCALE {gs}, GSH {gsh}), K 128",
                                                           full_int8_gumbel_pick=int(fr)))
                m["two_pass_eq_full"] = bool(m["pick_row"] == fr); out[os.path.basename(d)] = m
            print(tag, round(time.time() - t0), out[f"real_{tag}_greedy_K512"]["pick_row"], flush=True)
    json.dump(out, open(f"{HERE}/vectors/real_summary.json", "w"), indent=1)


if __name__ == "__main__":
    {"syn": syn, "real": real}[sys.argv[1]]()
