"""Run 38 E2: placement study at token level [sim, cycle-level engine on real Qwen3-0.6B plans + Run-11 op-level VU].

Same engine, weights, plans, DDR model and VU in three places (A3 numbers, KV260 DDR4: 19.2 GB/s peak, eta 0.845):
  HOST   : the whole BitSieve engine + VU sit at the host; every weight byte, head byte, pass-2 row and KV byte crosses
           the host link. The engine's reads see rate min(DDR, link) and latency DDR + link round trip (RTT).
  MEM-A  : the matrix engine (layers + head pass 1 + pass 2) sits next to the DDR; the host keeps the VU and attention.
           The link carries descriptor + x (INT8) + s_x in, y (64-b words, as bs_core writes them) out, and the KV
           stream for attention (K/V cross the link).
  MEM-B  : as MEM-A, but the KV stream and the attention MACs are also memory side (A3 STREAM mode stays local);
           the link adds q + new k, v (INT8) in and the attention output (fp32) out per layer.
Rule (from BitSieve-FPGA-LLM-Decoding research/nmp): every placement gets the same buffers, layout and scheduler; only
the position of the link changes. Link transfers of MEM-A / MEM-B are serial with the engine (x must exist before the
matrix starts, y is needed before the next VU step): an upper bound on their cost; one RTT per matrix.
Inputs: work/run9/acts.npz (sim/2026-12-07_run9_cycle_model/capture.py, 8 decode positions of 2 prompts).
Head pass 1: S2.0 screen planned on a proxy input (layer-27 input-norm activation of the same position; the real
final-norm input of Run 17 is not stored) -> labelled [sim, proxy plan].
usage (repo root): python3 sim/2026-12-25_run38_nm_placement/token_place.py [quick]  -> token_place.json (~15 min, 2 CPUs)"""
import os, sys, json, time, itertools, numpy as np
from multiprocessing import Pool
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/sim/2026-12-07_run9_cycle_model"); import common as M
sys.path.insert(0, f"{ROOT}/model/cycle"); import bitsieve_vu as VU
A, C = M.A, M.C
F = 250e6; PEAK = 19.2e9; ETA = 0.845; DDR = PEAK * ETA; L_DDR = 300.0
PEN = json.load(open(f"{ROOT}/sim/2026-12-07_run9_cycle_model/calib.json"))["pen_ns"]
FIX = dict(VU.VU_KV260, cmdq=True, tile_stream=True, kv_ports=4, kv_L_ns=L_DDR)   # Run-11 fixes (as Runs 11 / 17)
TOKS = [0, 4]                                      # one position of each prompt
RATES = [1, 2, 4, 6, 8, 10, 12, 14, 16, 20, 24, 32, 64]  # host-link GB/s (one direction)
RTTS = [0, 200, 500, 1000, 2000]                   # extra round-trip latency of the link, ns
POINTS = ["N3.0", "D4"]
YB = 8                                             # bytes per y row on the link (bs_core 64-b result word)
K = 512                                            # head pass 2 rows (A3 default S2.0 + K 512)
if len(sys.argv) > 1 and sys.argv[1] == "quick": RATES, RTTS, TOKS = [4, 16], [0, 1000], [0]


def head_mat(tok):
    x = M.acts()["27.qkv"][tok].astype(np.float64)
    xi = np.clip(np.round(x / (np.abs(x).max() / 127)), -127, 127).astype(np.int64)
    Nh, Na = A.budgets(A.M0, 2.0, 0.0, 1024); fe = A.front_end(xi, Nh, Na, A.M0)
    pg = C.matrix_units(fe["tiers"], A.M0, 149)
    return pg, 149 * 256 * sum(len(rd) for _, parts in pg for rd in parts)


def eng_cfg(rate, rtt):
    bw = DDR if rate is None else min(DDR, rate * 1e9)
    return M.cfg(eta=bw / PEAK, pen_ns=PEN, L_ns=L_DDR + rtt, desc_prefetch=True, hist_fused=True)


def run_engine(job):
    point, tok, rate, rtt = job
    cfg = eng_cfg(rate, rtt); mats, nb = M.layer_mats(point, tok); lay = []
    for pg, d_in, nt, lab in mats:
        r = C.sim_matrix(pg, d_in, nt, cfg, t0=0.0); g = lab.split(".")[1]
        if g == "qkv": lay.append({})
        lay[-1][g] = dict(total=r["t_done"], red_end=r["red_end"], fe=r["t_first_issue"])
    hp, hb = head_mat(tok); hr = C.sim_matrix(hp, 1024, 149, cfg, t0=0.0)
    return job, dict(layers=lay, layer_bytes=nb, head_cyc=hr["t_done"], head_bytes=hb)


def link_mem(ctx, attn_mem, rate, rtt):
    """Link bytes and cycles of the memory-side placements per token (serial, one RTT per transfer pair)."""
    m = VU.QWEN3; H, qd, kd, Fd = m["H"], m["nq"] * m["hd"], m["nkv"] * m["hd"], m["F"]
    shapes = [(H, qd + 2 * kd), (qd, H), (H, 2 * Fd), (Fd, H)]       # (d_in, rows): qkv, o, gate;up, down
    per_layer_in = sum(32 + d + 4 for d, r in shapes); per_layer_out = sum(YB * r for d, r in shapes)
    pairs = 4
    kv = 2 * m["nkv"] * ctx * (m["hd"] + 2)                          # K and V bytes read per layer (INT8 + fp16 scale)
    if attn_mem:
        per_layer_in += qd + 2 * kd; per_layer_out += 4 * qd; pairs += 1; kv_link = 0
    else:
        kv_link = kv; per_layer_in += 2 * kd                           # KV append crosses the link
    head_in = 32 + H + 4 + 16; head_out = YB * (2 * K + 2)             # descriptor + x + CSRs; refine + token words
    b_in = m["layers"] * per_layer_in + head_in; b_out = m["layers"] * per_layer_out + head_out
    n_pairs = m["layers"] * pairs + 1
    cyc = (b_in + b_out) / (rate * 1e9) * F + n_pairs * rtt * 1e-9 * F
    return dict(bytes_in=b_in, bytes_out=b_out, kv_link=m["layers"] * kv_link, cycles=cyc, pairs=n_pairs)


def token(eng_res, place, ctx, rate, rtt):
    """Per-token cycles, breakdown and link bytes for one placement."""
    v = dict(FIX, ctx=ctx, p2_K=K)
    if place == "HOST":
        bw = min(DDR, rate * 1e9); v.update(dram_Bpc=bw / F, kv_L_ns=L_DDR + rtt)
    elif place == "MEM-A":                                             # KV stream crosses the link
        bw = min(DDR, rate * 1e9); v.update(dram_Bpc=bw / F, kv_L_ns=L_DDR + rtt)
    Ts = []
    for e in eng_res:
        # head pass 2 in head_steps uses kv_rate(v): memory side for MEM-A / MEM-B -> recompute it at DDR rate
        T, br = VU.token_time(e["layers"], v, head_cyc=e["head_cyc"])
        if place == "MEM-A":
            vd = dict(FIX, ctx=ctx, p2_K=K)
            p2_link = [c for p, n, c in VU.head_steps(v) if "pass 2" in n][0]
            p2_mem = [c for p, n, c in VU.head_steps(vd) if "pass 2" in n][0]
            T -= p2_link - p2_mem; br["head"] -= p2_link - p2_mem
        if place != "HOST":
            lk = link_mem(ctx, place == "MEM-B", rate, rtt); T += lk["cycles"]; br["link"] = lk["cycles"]
        Ts.append((T, br))
    T = float(np.mean([t for t, _ in Ts])); br = {k: float(np.mean([b[k] for _, b in Ts])) for k in Ts[0][1]}
    m = VU.QWEN3; kvb = m["layers"] * 2 * m["nkv"] * ctx * (m["hd"] + 2)
    wb = float(np.mean([e["layer_bytes"] + e["head_bytes"] for e in eng_res])) + K * 1040
    if place == "HOST": link_b = wb + kvb + 8 * (wb / 256)   # data + 8-B read requests
    else:
        lk = link_mem(ctx, place == "MEM-B", rate, rtt); link_b = lk["bytes_in"] + lk["bytes_out"] + lk["kv_link"]
    return dict(cycles=T, tok_s=F / T, ms=T / F * 1e3, br=br, link_MB=link_b / 1e6, ddr_MB=(wb + kvb) / 1e6)


if __name__ == "__main__":
    t0 = time.time()
    jobs = [(p, t, None, 0) for p in POINTS for t in TOKS] + [(p, t, r, d) for p in POINTS for t in TOKS for r in RATES for d in RTTS]
    with Pool(2) as pool:
        res = {}
        for i, (job, r) in enumerate(pool.imap_unordered(run_engine, jobs)):
            res[job] = r
            if i % 10 == 0: print(i, len(jobs), round(time.time() - t0), flush=True)
    out = dict(rates_GBps=RATES, rtts_ns=RTTS, points=POINTS, toks=TOKS, K=K, y_bytes=YB, ddr_GBps=DDR / 1e9, results={})
    for p in POINTS:
        mem = [res[(p, t, None, 0)] for t in TOKS]
        out.setdefault("engine_only_ms", {})[p] = dict(
            mem_layers=float(np.mean([sum(sum(g["total"] for g in l.values()) for l in e["layers"]) for e in mem])) / F * 1e3,
            mem_head=float(np.mean([e["head_cyc"] for e in mem])) / F * 1e3,
            layer_MB=float(np.mean([e["layer_bytes"] for e in mem])) / 1e6, head_MB=float(np.mean([e["head_bytes"] for e in mem])) / 1e6)
        for ctx in (512, 4096):
            for r in RATES:
                for d in RTTS:
                    host = [res[(p, t, r, d)] for t in TOKS]
                    for place, e in (("HOST", host), ("MEM-A", mem), ("MEM-B", mem)):
                        out["results"][f"{p}|{ctx}|{place}|{r}|{d}"] = token(e, place, ctx, r, d)
            out["results"][f"{p}|{ctx}|LOCAL|0|0"] = token(mem, "HOST", ctx, 1e6, 0)   # no link at all (= A3 KV260 build)
    json.dump(out, open(f"{HERE}/token_place.json", "w"), indent=1)
    print("done", round(time.time() - t0), "s")
