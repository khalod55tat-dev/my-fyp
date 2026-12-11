"""Run 18 E1: is Gumbel mode (A3 §6.6) still exact when pass 1 uses the cheaper S2.0 screen (Run 17) instead of N3.0?

Gumbel mode: key_i = sat36(y_int_i + n_i) (screen + noise) goes into the top-K tracker; the VU returns
argmax_i over the K tracker rows of  fp32(z_i * 1/T) + g_i * 2^-11  (z = refined INT8 logit of row i).
Reference ("full-vocabulary Gumbel sample of the INT8 head with the SAME ROM noise"): the same argmax over ALL 151 936 rows.
The hardware token differs from the reference token  iff  the reference winner i* is not in the tracker's top-K,
i.e. iff rank(i*) >= K in the perturbed screen order {key desc, row asc}.  (i* is the lowest-row maximum over all rows,
so if it is among the K rows the VU picks it.)  So one rank per draw gives P(differ) for every K at once.
P(differ) is a coupled upper bound on TV(hardware sampler, full-vocabulary ROM sampler); with Run 14's exact
TV(ROM sampler, softmax(z/T)) (seg6: 5.3e-5 mean, 1.6e-4 worst) the triangle inequality bounds the total.

Everything at spec (Run 17 capture.py): N3.0 layers + §7.5 VU + K smoothing; head input hn -> q8 -> screen y_int with the
golden scan (uniform-S planes) and the per-row-S INT8 copy for z (headspec.py).  Noise: golden segmented ROM (b = 6)
indexed by gn_seg_index of an ideal 32-bit uniform (numpy PCG64 instead of Speck32/64; Speck's statistics = PCG64 in
Run 14), golden gn_scale_csr / gn_noise / gn_key; c = (s_x/16)*Su per position.  A check at the start of every window runs
the literal golden path (gumbel_unit_seg with Speck, topk_reference, vu_gumbel_pick) and asserts rank logic == golden token.
Screens: N3.0 (A3 Gumbel mode now), S2.5, S2.0 (A3 normal mode since Run 17).  T = 0.7, 1.0, 1.5.  ND draws per position.
usage (repo root): ND=32 python3 sim/2026-12-11_run18_gumbel_s2/gumbel_s2.py   (~25 min, ~4 GB; needs Run-17 capture.py)
-> gumbel_s2.json (summary) + work/run18/ranks.npz (all ranks, git-ignored)"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/sim/2026-12-11_run17_head_screen"); import screens as SC
HS, A, V, Q = SC.HS, SC.A, SC.V, SC.Q
W17 = f"{ROOT}/work/run17"; W18 = f"{ROOT}/work/run18"; SKIP, BT = 16, 64
SCR = ["N3.0", "S2.5", "S2.0"]; TS = [0.7, 1.0, 1.5]; KS = [32, 64, 128, 256, 512, 1024]
ND = int(os.environ.get("ND", "32")); STEP = int(os.environ.get("STEP", "1"))
ROM, _ = A.gn_lut_seg(A.GN_SEG_B, A.GN_F); ROM = ROM.astype(np.int64); H11 = np.float32(2.0 ** -A.GN_F)
NV = HS.NV; ROWS = np.arange(NV)


def rank_of(key, i):
    k = key[i]; return int((key > k).sum() + ((key == k) & (ROWS < i)).sum())


def golden_check(y, z, sx, Su, T, rk, tok):
    """literal golden path for one draw (Speck noise): returns (token_hw, token_ref, rank) and asserts the rank rule."""
    c = float(np.float32(sx) / np.float32(16) * np.float32(Su)); gs, gsh = A.gn_scale_csr(T, c)
    u = A.gumbel_unit_seg(y, ROWS, rk, tok, ROM, gs, gsh); invT = np.float32(1.0 / T)
    ref, _ = A.vu_gumbel_pick(z, ROWS, u["g_q"], invT)
    out = {}
    for K in (32, 512):
        rows, _ = A.topk_reference(u["key"], None, K)
        hw, _ = A.vu_gumbel_pick(z[rows], rows, u["g_q"][rows], invT)
        r = rank_of(u["key"], ref); assert (hw == ref) == (r < K), (K, hw, ref, r); out[K] = (hw, ref, r)
    return out


if __name__ == "__main__":
    t00 = time.time(); os.makedirs(W18, exist_ok=True); Q.load(f"{ROOT}/models/qwen3-0.6b"); hq = HS.build()
    Su = hq["Su"][0]; rng = np.random.default_rng(18); rk = A.speck_round_keys(0x1918111009080100)
    R = {f"{s}|{T}": [] for s in SCR for T in TS}; REF = {f"{T}": [] for T in TS}; meta = []; checks = 0
    for name in ("wiki0", "wiki1", "wiki2", "code0"):
        t0 = time.time(); hn = np.load(f"{W17}/{name}_hn.npy"); ids = np.load(f"{W17}/{name}_ids.npy")
        allpos = np.arange(SKIP, len(ids) - 1, STEP)
        for b0 in range(0, len(allpos), BT):
            pos = allpos[b0:b0 + BT]; n = len(pos)
            xq, sx = V.q8(hn[pos]); y8 = HS.pass2_all(xq)
            z8 = np.stack([V.final_scale(y8[:, i], sx[i], hq["S"]) for i in range(n)]).astype(np.float32); del y8
            Y = {s: HS.screen(xq, SC.tiers(xq, s)) for s in SCR}
            if b0 == 0:                                                     # literal golden path, one draw per screen x T
                for s in SCR:
                    for T in TS: golden_check(Y[s][:, 0], z8[0], sx[0], Su, T, rk, int(pos[0])); checks += 1
            for i in range(n):
                c = float(np.float32(sx[i]) / np.float32(16) * np.float32(Su)); a8 = int(z8[i].argmax())
                CS = {T: A.gn_scale_csr(T, c) for T in TS}; meta.append((name, int(pos[i]), a8))
                for d in range(ND):
                    v = rng.integers(0, 1 << 32, NV, dtype=np.uint64); g = ROM[A.gn_seg_index(v)]
                    gf = g.astype(np.float32) * H11
                    for T in TS:
                        sc = (z8[i] * np.float32(1.0 / T)).astype(np.float32) + gf; ist = int(sc.argmax())
                        REF[f"{T}"].append(int(ist == a8)); nn = A.gn_noise(g, *CS[T])
                        for s in SCR: R[f"{s}|{T}"].append(rank_of(A.gn_key(Y[s][:, i], nn), ist))
            print(name, b0, n, round(time.time() - t0), flush=True)
    rk_ = {k: np.asarray(v, np.int64) for k, v in R.items()}
    np.savez(f"{W18}/ranks.npz", **{k.replace("|", "_"): v for k, v in rk_.items()})
    out = dict(draws_per_pos=ND, positions=len(meta), golden_checks=checks, screens=SCR, T=TS, K=KS, res={})
    for k, r in rk_.items():
        nd = len(r); res = dict(n=nd, rank_max=int(r.max()), rank_p99=float(np.percentile(r, 99)), rank_p999=float(np.percentile(r, 99.9)),
                                rank_mean=float(r.mean()))
        for K in KS:
            m = int((r >= K).sum()); res[f"miss_{K}"] = m; res[f"p_{K}"] = m / nd
            res[f"p95hi_{K}"] = (3.0 / nd) if m == 0 else float((m + 1.96 * np.sqrt(m) + 2) / nd)   # rule of three / rough Poisson
        # per-window split
        out["res"][k] = res; print(k, {q: res[q] for q in ("rank_max", "rank_p99", "miss_32", "miss_128", "miss_512")}, flush=True)
    out["ref_is_int8_argmax"] = {T: float(np.mean(v)) for T, v in REF.items()}
    out["sec"] = round(time.time() - t00); json.dump(out, open(f"{HERE}/gumbel_s2.json", "w"), indent=1); print("done", out["sec"])
