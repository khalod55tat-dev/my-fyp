"""Run 28: vectors for the RTL Gumbel noise unit + tracker chain (rtl/bs_gumbel.sv -> rtl/bs_topk.sv).
Each case dir: y.hex (raw reduce output y_int, 48-b hex, int36 sign-extended, rows 0 .. n-1), keys.hex (golden key per
row = gumbel_unit_seg(...)['key'], or y when gumbel_en = 0), topk.hex (K entries on the keys, Run-12 format, descending
{ok, ~row}), cfg.hex (line 0 GSEED, line 1 {[40] gumbel_en, [36:23] TOK, [22:5] GSCALE, [4:0] GSH}), case.json.
  python3 gen_vectors.py syn    -> vectors/syn_*            (synthetic + the Run-14 gnu_real rows; no weights)
  python3 gen_vectors.py real   -> work/run28/real_*         (real Qwen3-0.6B head screens; needs models/qwen3-0.6b)
Golden: model/golden/bitsieve_a3.py (speck_round_keys, gn_lut_seg, gn_scale_csr, gumbel_unit_seg, topk_reference,
topk_tracker). The ROM file rtl/bs_gumbel_rom.hex is checked against gn_lut_seg() here."""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
Y_MIN, Y_MAX = -(1 << 35), (1 << 35) - 1
ROM, _ = A.gn_lut_seg(); ROM = ROM.astype(np.int64)
SEED_R27 = 0x1918111009080100                  # Run-27 real Gumbel cases (Beaulieu test key)


def check_rom():
    f = [int(l, 16) for l in open(f"{ROOT}/rtl/bs_gumbel_rom.hex").read().split()]
    g = [((v ^ 0x10000) - 0x10000) for v in f]
    assert len(g) == 2048 and np.array_equal(np.array(g), ROM), "rtl/bs_gumbel_rom.hex != gn_lut_seg()"
    return dict(entries=len(g), g_min=int(min(g)), g_max=int(max(g)))


def write_case(d, y, lk, period, src, gen, seed, tok, gs, gsh, tracker=True, extra=None):
    os.makedirs(d, exist_ok=True); y = np.asarray(y, np.int64); K = 1 << lk; rows = np.arange(len(y))
    if gen:
        u = A.gumbel_unit_seg(y, rows, A.speck_round_keys(seed), tok, ROM, gs, gsh); key = np.asarray(u["key"], np.int64)
        nst = dict(n_absmax=int(np.abs(u["n"]).max()), sat=int(np.sum((key == Y_MAX) | (key == Y_MIN))),
                   g_hist=np.bincount(np.asarray(u["g_q"]) - int(ROM.min()), minlength=int(ROM.max() - ROM.min()) + 1).tolist())
    else:
        key = y.copy(); nst = dict(n_absmax=0, sat=0)
    tr, _ = A.topk_reference(key, None, K); ok = (key[tr] + (1 << 35)).astype(np.uint64)
    m48 = (1 << 48) - 1
    with open(f"{d}/y.hex", "w") as f: f.write("\n".join(f"{int(v) & m48:012x}" for v in y) + "\n")
    with open(f"{d}/keys.hex", "w") as f: f.write("\n".join(f"{int(v) & m48:012x}" for v in key) + "\n")
    with open(f"{d}/topk.hex", "w") as f: f.write("\n".join(f"{(int(r) << 40) | int(o):016x}" for r, o in zip(tr, ok)) + "\n")
    with open(f"{d}/cfg.hex", "w") as f:
        f.write(f"{seed:016x}\n{(int(gen) << 40) | ((tok & 0x3FFF) << 23) | ((gs & 0x3FFFF) << 5) | (gsh & 31):016x}\n")
    meta = dict(source=src, n_rows=int(len(y)), log2K=lk, K=K, PERIOD=period, gumbel_en=int(gen), GSEED=f"{seed:016x}",
                TOK=int(tok), GSCALE=int(gs), GSH=int(gsh), noise=nst, topk_rows=[int(r) for r in tr[:8]])
    if tracker:
        _, _, st = A.topk_tracker(key, None, K, fifo_depth=8, c_ins=8, cyc_per_tile=(period or None))
        meta["golden_tracker_fifo8_cins8"] = {k: int(v) for k, v in st.items()}
    if extra: meta.update(extra)
    json.dump(meta, open(f"{d}/case.json", "w"), indent=1)
    return meta


def syn():
    rng = np.random.default_rng(28); V = f"{HERE}/vectors"; out = {"rom": check_rom()}
    gs, gsh = 159109, 10                                           # Run-14 real values (T = 1)
    out["syn_g_rand"] = write_case(f"{V}/syn_g_rand", rng.integers(-(1 << 30), 1 << 30, 20000), 9, 0,
        "uniform random y in +-2^30, 20 000 rows (last tile partial), Gumbel T=1 scale", 1, 0x0123456789ABCDEF, 5, gs, gsh)
    ys = np.concatenate([rng.integers(Y_MAX - (1 << 22), Y_MAX + 1, 1500), rng.integers(Y_MIN, Y_MIN + (1 << 22), 1500),
                         rng.integers(-1000, 1000, 1096)])
    out["syn_g_sat"] = write_case(f"{V}/syn_g_sat", ys, 6, 0,
        "4 096 rows, 1 500 within 2^22 of +2^35, 1 500 of -2^35 (saturating add), K = 64 (ties at +max by row)", 1, 0xFEDCBA9876543210, 16383, (1 << 18) - 1, 0)
    out["syn_g_gsh0"] = write_case(f"{V}/syn_g_gsh0", rng.integers(-(1 << 34), 1 << 34, 3000), 4, 0,
        "GSH = 0 (no rounding term), GSCALE = 2^18 - 1: |n| up to 2^34.4", 1, 0x00000000FFFFFFFF, 1, (1 << 18) - 1, 0)
    out["syn_g_bypass"] = write_case(f"{V}/syn_g_bypass", np.arange(8192) * 1000 - 4_000_000, 7, 0,
        "gumbel_en = 0: keys = y (ascending, every row an insert)", 0, 0x0123456789ABCDEF, 5, gs, gsh)
    # Run-14 gnu_real: rows 0..16383 of a real screen (position 384, FP layers, T = 1, TOK 7, seed 0123456789abcdef)
    R14 = f"{ROOT}/sim/2026-12-09_run14_gumbel_blkagu/vectors/gnu_real"
    rw = [int(l, 16) for l in open(f"{R14}/rows.hex").read().split()]
    y14 = np.array([((v & ((1 << 36) - 1)) ^ (1 << 35)) - (1 << 35) for v in rw], np.int64)
    gs14, gsh14, tok14 = (rw[0] >> 44) & 0x3FFFF, (rw[0] >> 36) & 31, (rw[0] >> 84) & 0x3FFF
    assert all(((v >> 64) & 0x3FFFF) == i for i, v in enumerate(rw))
    m = write_case(f"{V}/r14_gnu_real", y14, 7, 0, "Run-14 gnu_real rows (real screen rows 0..16 383, position 384, FP layers)",
                   1, 0x0123456789ABCDEF, tok14, gs14, gsh14)
    ex = [int(l, 16) & ((1 << 36) - 1) for l in open(f"{R14}/exp.hex").read().split()]
    k28 = [int(l, 16) & ((1 << 36) - 1) for l in open(f"{V}/r14_gnu_real/keys.hex").read().split()]
    assert ex == k28, "Run-14 exp.hex keys != Run-28 keys"; m["matches_run14_exp_hex"] = True; out["r14_gnu_real"] = m
    for k in out:
        if isinstance(out[k], dict): out[k].get("noise", {}).pop("g_hist", None)
    json.dump(out, open(f"{V}/syn_summary.json", "w"), indent=1)
    for k, v in out.items(): print(k, v.get("golden_tracker_fifo8_cins8", v))


def real():
    sys.path.insert(0, f"{ROOT}/sim/2026-12-10_run16_whole_token"); sys.path.insert(0, f"{ROOT}/model")
    import headspec as HS; from headspec import Q, V
    from tokenizers import Tokenizer
    t0 = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b"); hq = HS.build(); Su = hq["Su"][0]
    tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json")
    texts = {"en": "The Malaysian city of Johor Bahru lies at the southern tip of the peninsula, across a narrow strait from Singapore. "
                   "Its university campus is known for engineering research, and many students commute",
             "code": "def moving_average(values, window):\n    total = sum(values[:window])\n    out = [total / window]\n    for i in range(window, len(values)):\n        total +="}
    W = f"{ROOT}/work/run28"; os.makedirs(W, exist_ok=True); out = {}; ghist = {}
    for name, txt in texts.items():
        ids = tok.encode(txt).ids; hn = Q.hidden(np.array([ids]))[0].astype(np.float32)
        poss = [len(ids) - 1, len(ids) // 2, 4] if name == "en" else [len(ids) - 1, len(ids) // 2]
        for p in poss:
            xq, sx = V.q8(hn[p]); xq = np.asarray(xq).reshape(-1)
            Nh, Na = A.budgets(A.M0, 2.0, 0.0, 1024); tS = A.front_end(xq.astype(np.int8), Nh, Na, A.M0)["tiers"]
            yS = np.asarray(HS.screen(xq, tS)[:, 0], np.int64)
            c = float(np.float32(np.float32(sx) / np.float32(16) * np.float32(Su)))
            tag = f"{name}_p{p}"
            Ts = [1.0, 0.7, 1.5] if p == poss[0] else [1.0]
            for T in Ts:
                gs, gsh = A.gn_scale_csr(T, c)
                d = f"{W}/real_{tag}_T{T:.1f}"
                out[os.path.basename(d)] = write_case(d, yS, 7, 4418, f"real Qwen3-0.6B head, S2.0 screen, Gumbel mode T = {T}, K = 128, {name} position {p} (FP layers)",
                                                      1, SEED_R27, p, gs, gsh, extra=dict(c=c, T=T))
                ghist[os.path.basename(d)] = out[os.path.basename(d)]["noise"].pop("g_hist")
            if name == "en" and p == poss[0]:
                d = f"{W}/real_{tag}_bypass_K512"
                out[os.path.basename(d)] = write_case(d, yS, 9, 4418, f"real, S2.0 screen, normal mode (gumbel_en = 0), K = 512, {name} position {p}",
                                                      0, SEED_R27, p, 0, 0)
            print(tag, round(time.time() - t0), flush=True)
    json.dump(out, open(f"{HERE}/vectors/real_summary.json", "w"), indent=1)
    json.dump(dict(g_min=int(ROM.min()), hist=ghist), open(f"{W}/g_hist.json", "w"))


if __name__ == "__main__":
    {"syn": syn, "real": real}[sys.argv[1]]()
