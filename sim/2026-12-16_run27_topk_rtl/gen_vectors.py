"""Run 27: vectors for the RTL top-K tracker (rtl/bs_topk.sv), Run-12 topk.hex format.
Each case dir: y.hex (48-b hex, int36 sign-extended, rows 0 .. n-1), topk.hex (K entries, descending {ok, ~row}:
[57:40] row, [39:0] ok = y + 2^35), case.json (n_rows, log2K, PERIOD, source, golden tracker counters).
  python3 gen_vectors.py syn        -> vectors/syn_*   (synthetic, no weights)
  python3 gen_vectors.py real       -> work/run27/real_* (real Qwen3-0.6B head screens; needs models/qwen3-0.6b, ~15 min)
Golden: model/golden/bitsieve_a3.py topk_reference (the set and order) and topk_tracker (behavioural timing, rows in
index order; the RTL receives them in reduce order, so its counters differ slightly)."""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/model/golden"); import bitsieve_a3 as A
Y_MIN, Y_MAX = -(1 << 35), (1 << 35) - 1


def write_case(d, y, lk, period, src, extra=None, tracker=True):
    os.makedirs(d, exist_ok=True); y = np.asarray(y, np.int64); K = 1 << lk
    rows, _ = A.topk_reference(y, None, K); ok = (y[rows] + (1 << 35)).astype(np.uint64)
    with open(f"{d}/y.hex", "w") as f: f.write("\n".join(f"{int(v) & ((1 << 48) - 1):012x}" for v in y) + "\n")
    with open(f"{d}/topk.hex", "w") as f: f.write("\n".join(f"{(int(r) << 40) | int(o):016x}" for r, o in zip(rows, ok)) + "\n")
    meta = dict(source=src, n_rows=int(len(y)), log2K=lk, K=K, PERIOD=period)
    if tracker:
        _, _, st = A.topk_tracker(y, None, K, fifo_depth=8, c_ins=8, cyc_per_tile=(period or None))
        meta["golden_tracker_fifo8_cins8"] = {k: int(v) for k, v in st.items()}
    if extra: meta.update(extra)
    json.dump(meta, open(f"{d}/case.json", "w"), indent=1)
    return meta


def syn():
    rng = np.random.default_rng(27); out = {}
    V = f"{HERE}/vectors"
    out["syn_rand512"] = write_case(f"{V}/syn_rand512", rng.integers(Y_MIN, Y_MAX + 1, 20000), 9, 0, "uniform random int36, 20 000 rows (last tile partial)")
    out["syn_asc128"] = write_case(f"{V}/syn_asc128", np.arange(8192) * 1000 - 4_000_000, 7, 0, "ascending: every row after the fill is an insert (FIFO / insert-rate stress)")
    out["syn_asc512"] = write_case(f"{V}/syn_asc512", np.arange(8192) * 1000 - 4_000_000, 9, 0, "ascending, K = 512: insert cost at 9 heap levels")
    out["syn_desc128"] = write_case(f"{V}/syn_desc128", 4_000_000 - np.arange(8192) * 1000, 7, 0, "descending: no insert after the fill")
    out["syn_equal64"] = write_case(f"{V}/syn_equal64", np.full(4096, 12345), 6, 0, "all equal: order decided by the row (lower row wins)")
    ext = np.concatenate([[Y_MIN, Y_MAX, 0, -1, Y_MAX, Y_MIN], rng.integers(-50, 50, 3000)])
    out["syn_ext2"] = write_case(f"{V}/syn_ext2", ext, 1, 0, "K = 2, extremes -2^35 / 2^35-1 and many small ties, 3 006 rows")
    out["syn_ext16"] = write_case(f"{V}/syn_ext16", ext, 4, 0, "K = 16 on the same rows")
    out["syn_few512"] = write_case(f"{V}/syn_few512", rng.integers(-1000, 1000, 600), 9, 0, "n_rows = 600 (one partial tile), K = 512 (> 4/5 of the rows)")
    json.dump(out, open(f"{HERE}/vectors/syn_summary.json", "w"), indent=1)
    for k, v in out.items(): print(k, v.get("golden_tracker_fifo8_cins8"))


def real():
    sys.path.insert(0, f"{ROOT}/sim/2026-12-10_run16_whole_token"); sys.path.insert(0, f"{ROOT}/model")
    import headspec as HS; from headspec import Q, V
    from tokenizers import Tokenizer
    t0 = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b"); hq = HS.build(); Su = hq["Su"][0]
    tok = Tokenizer.from_file(f"{ROOT}/models/qwen3-0.6b/tokenizer.json")
    texts = {"en": "The Malaysian city of Johor Bahru lies at the southern tip of the peninsula, across a narrow strait from Singapore. "
                   "Its university campus is known for engineering research, and many students commute",
             "code": "def moving_average(values, window):\n    total = sum(values[:window])\n    out = [total / window]\n    for i in range(window, len(values)):\n        total +="}
    W = f"{ROOT}/work/run27"; os.makedirs(W, exist_ok=True); out = {}
    rk = A.speck_round_keys(0x1918111009080100); ROM, _ = A.gn_lut_seg(); ROM = ROM.astype(np.int64); NV = HS.NV; rows = np.arange(NV)
    for name, txt in texts.items():
        ids = tok.encode(txt).ids; hn = Q.hidden(np.array([ids]))[0].astype(np.float32)   # hidden() ends with the final RMSNorm
        poss = [len(ids) - 1, len(ids) // 2, 4] if name == "en" else [len(ids) - 1, len(ids) // 2]
        for p in poss:
            xq, sx = V.q8(hn[p]); xq = np.asarray(xq).reshape(-1)
            Nh, Na = A.budgets(A.M0, 2.0, 0.0, 1024); tS = A.front_end(xq.astype(np.int8), Nh, Na, A.M0)["tiers"]
            yS = HS.screen(xq, tS)[:, 0]
            Nh3, Na3 = A.budgets(A.M1, 3.0, 0.05, 1024); tN = A.front_end(xq.astype(np.int8), Nh3, Na3, A.M1)["tiers"]
            yN = HS.screen(xq, tN)[:, 0]
            c = float(np.float32(np.float32(sx) / np.float32(16) * np.float32(Su))); gs, gsh = A.gn_scale_csr(1.0, c)
            u = A.gumbel_unit_seg(yS, rows, rk, p, ROM, gs, gsh)
            tag = f"{name}_p{p}"
            out[f"real_{tag}_S2_K512"] = write_case(f"{W}/real_{tag}_S2_K512", yS, 9, 4418, f"real Qwen3-0.6B head, S2.0 screen, normal mode, {name} position {p} (FP layers)")
            out[f"real_{tag}_S2G_K128"] = write_case(f"{W}/real_{tag}_S2G_K128", u["key"], 7, 4418, f"real, S2.0 screen + Gumbel keys (T = 1, seed 1918..0100, tok {p}), {name} position {p}", dict(GSCALE=gs, GSH=gsh))
            out[f"real_{tag}_N3_K128"] = write_case(f"{W}/real_{tag}_N3_K128", yN, 7, 6443, f"real, N3.0 screen, K = 128, {name} position {p}")
            print(tag, round(time.time() - t0), flush=True)
    json.dump(out, open(f"{HERE}/vectors/real_summary.json", "w"), indent=1)


if __name__ == "__main__":
    {"syn": syn, "real": real}[sys.argv[1]]()
