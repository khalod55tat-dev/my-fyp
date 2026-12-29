"""Speed of the shared-fetch engine (K tokens per plane read) [sim: Run-39 cycle-level engine model + Run-11 op-level VU model, real
Qwen3-0.6B activations]. Baseline = today's N3.0 engine in the same model and with the same rules.
Changes against the baseline: column precision from the ladder (2/4/6/8 b), planes stored region by region (P0 | P1 | R0 | R1) so that
neighbouring columns form one burst, one joint column choice for K tokens, K copies of the lanes / accumulators / drain multipliers (same cycles),
K x attention MACs on one KV stream (tokens of one sequence share the cache), VU lanes unchanged (every element-wise pass K times longer).
usage: python3 speed.py -> speed.json"""
from ebasis import *
sys.path.insert(0, f"{ROOT}/sim/2026-12-25_run39_nm2_ranks"); sys.path.insert(0, f"{ROOT}/sim/2026-12-26_run40_nm3_a4")
import nm2_engine as E39, nm2_token as T39, nm_cycle as NC, a4_packets as A4
VU = T39.VU; M6 = E39.MODELS["Qwen3-0.6B"]; CFG = E39.CFGS["run9"]; SH = E39.shapes(M6); FCLK = 250e6
BUD = {1: 2.6, 2: 3.1, 3: 3.35, 4: 3.5, 5: 3.6, 6: 3.65, 7: 3.7, 8: 3.7}; HBUD = {1: 1.5, 2: 1.8, 3: 2.0, 4: 2.1, 5: 2.15, 6: 2.2, 7: 2.25, 8: 2.25}

def reads(bits, h, layout):
    """per group: [(run_start, bytes)] of the plane reads of one tile of h rows; a plane of a column = h/4 bytes"""
    out = []; pb = h // 4
    for g in range(len(bits) // G):
        b = bits[g * G:(g + 1) * G]
        if not b.any(): continue
        rd = [(1, max(64, min(256, h - k))) if k == 0 else (0, min(256, h - k)) for k in range(0, h, 256)]                    # s8 scales
        regs = [(b >= 2) * 1, (b >= 4) * 1, (b >= 6) * 1, (b >= 8) * 1] if layout == "plane" else None
        if layout == "pair": regs = [np.stack([b >= 2, b >= 4], 1).ravel() * 1, np.stack([b >= 6, b >= 8], 1).ravel() * 1]     # today's order: P0_j P1_j
        for r in regs:
            e = np.flatnonzero(np.diff(np.concatenate([[0], r, [0]])))
            for s, t in zip(e[::2], e[1::2]):
                n = (t - s) * pb; f = 1
                while n > 0: x = min(256, n); rd.append((f, max(64, x))); f = 0; n -= x
        out.append((g, rd))
    return out

def plan_bits(xg, B, K):
    a = np.abs(xg[:K]).astype(np.int64).sum(0)[None]; return ladder_hw(a, B, 2 * (9 + int(np.ceil(np.log2(K)))))[0][0]

def engine(acts, tok, K, N, layout="plane", head=True, bud=None):
    lay = []; by = 0
    for l in range(NL):
        d = {}
        for g, (d_out, d_in) in SH.items():
            ntu, h = E39.split(d_out, N, "row"); pg = reads(plan_bits(acts[f"{l}.{g}"][tok:tok + 8], (bud or BUD)[K], K), h, layout); r = NC.sim_matrix_h(pg, d_in, ntu, h, CFG)
            d[g] = dict(total=r["t_done"], red_end=r["red_end"]); by += ntu * NC.unit_bytes(pg)
        lay.append(d)
    ntu, h = E39.split(M6["vocab"], N, "tile"); pg = reads(plan_bits(acts["head"][tok:tok + 8], HBUD[K], K), h, layout); hc = NC.sim_matrix_h(pg, 1024, ntu, h, CFG)["t_done"] if head else 0.0
    return lay, hc, by, ntu * NC.unit_bytes(pg)

def pass_ms(lay, hc, K, N, ctx=512, E=16, share_kv=True, head=True, link=True, ho=512):
    v = dict(T39.FIX, ctx=ctx, E=E / K, p2_K=ho * K if head else 0); m = dict(M6, nkv=M6["nkv"] / N, nq=M6["nq"] / N)
    T, br = VU.token_time(lay, v, dict(M6), head_cyc=hc)
    va = dict(v, E=E, M=v["M"] * (K if share_kv else 1)); a0 = VU.attention(v, dict(M6)); a1 = VU.attention(va, dict(m, nq=m["nq"] * (K if share_kv else 1)))      # one KV stream, K query sets
    at = NL * (a1["qk"] + a1["av"]) * (1 if share_kv else K); T += at - NL * (a0["qk"] + a0["av"]); br["attention"] = at
    if N > 1 and link:                                   # A4 packets P3, payload x K, same number of round trips
        lk = A4.link("Qwen3-0.6B", "N3.0", N, "P3"); rt = lk["rtts"] * 100e-9 * FCLK; c = (lk["cyc"] - rt) * K + rt; T += c; br["link"] = c
    return T / FCLK * 1e3, {k: round(x / FCLK * 1e3, 3) for k, x in br.items()}

if __name__ == "__main__":
    A = np.load(f"{WK}/acts.npz"); A = {k: A[k] for k in A.files}; out = {}; DR = json.load(open(f"{HERE}/draft.json")); toks = (0, 8, 16)
    base = {N: T39.token("Qwen3-0.6B", "N3.0", N, "row", "run9", 512, None) if N == 1 else A4.token("Qwen3-0.6B", "N3.0", N, "P3") for N in (1, 8)}
    print("today:", {N: round(b["tok_s"], 1) for N, b in base.items()}, "tok/s"); out["today"] = {N: b["tok_s"] for N, b in base.items()}
    for N in (1, 8):
        for lay_ in ("pair", "plane"):
            P = {}
            for K in (1, 2, 3, 4, 5, 6, 7, 8) if lay_ == "plane" else (1, 4):
                rs = [engine(A, t, K, N, lay_) for t in toks]; pm = [pass_ms(r[0], r[1], K, N) for r in rs]; pf = [pass_ms(r[0], 0.0, K, N, head=False)[0] for r in rs]; ms_ = [pass_ms(r[0], r[1], K, N, share_kv=False)[0] for r in rs]
                P[K] = dict(ms=float(np.mean([p[0] for p in pm])), prefill_ms=float(np.mean(pf)), multi_ms=float(np.mean(ms_)), br={k: round(float(np.mean([p[1][k] for p in pm])), 3) for k in pm[0][1]}, layer_MB=rs[0][2] * N / 1e6, head_MB=rs[0][3] * N / 1e6)
                print(f"N {N} {lay_:5s} K {K}: pass {P[K]['ms']:.2f} ms | K tokens at once {K / P[K]['multi_ms'] * 1e3:.0f} tok/s (K users) | prompt {K / P[K]['prefill_ms'] * 1e3:.0f} tok/s | MB layers {P[K]['layer_MB']:.0f} head {P[K]['head_MB']:.0f} | {P[K]['br']}", flush=True)
            out[f"{N}|{lay_}"] = P
        P = out[f"{N}|plane"]
        for K in (1, 2, 4, 8):
            for nm in (["n1"] if K == 1 else ["n1", "n2", "n3"]):
                rows = DR[f"K{K}|{nm}"]; t = sum(P[int(w)]["ms"] * c for r in rows for w, c in r["passes"].items()); n = sum(r["tokens"] for r in rows); each = {}
                for r in rows: e = each.setdefault(r["name"], [0, 0]); e[0] += sum(P[int(w)]["ms"] * c for w, c in r["passes"].items()); e[1] += r["tokens"]
                out[f"spec|{N}|{K}|{nm}"] = dict(tok_s=n / t * 1e3, each={k: b / a * 1e3 for k, (a, b) in each.items()})
                print(f"N {N} one user, lookup K {K} {nm}: {n / t * 1e3:.1f} tok/s = {n / t * 1e3 / out['today'][N]:.2f} x today |", " ".join(f"{k} {b / a * 1e3:.0f}" for k, (a, b) in each.items()), flush=True)
    json.dump(out, open(f"{HERE}/speed.json", "w"), indent=1)
