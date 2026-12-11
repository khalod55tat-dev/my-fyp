"""Run 17 E2: time of each LM-head screen on the KV260 and the full-token tok/s [sim].
Pass 1: Run-9 cycle-level engine model (model/cycle/bitsieve_cycle.py), nominal and pessimistic DRAM (Run-10 configs),
real per-token head plans = golden front-end on the real spec head input xq of 8 positions (wiki0 positions 40/100/160/220,
code0 40/100/160/220; captured by capture.py).
Full token: Run-11 op-level model (model/cycle/bitsieve_vu.py, all Run-11 fixes, KV via the 4 HP ports, ctx 512 and 2048)
with the N3.0 layer engine times of Run 11 (engine_N3.0.json, variant pfhf) and pass 2 = K rows through STREAM + VU.
Tracker load: golden timed topk_tracker (FIFO 8, 8-cycle inserts) with the tile period of each screen, on the same 8 positions.
usage (repo root): python3 sim/2026-12-11_run17_head_screen/head_time.py   (~5 min) -> head_time.json"""
import os, sys, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/sim/2026-12-07_run9_cycle_model"); import common as M
sys.path.insert(0, f"{ROOT}/model/cycle"); import bitsieve_vu as VU
sys.path.insert(0, HERE); import screens as SC
A, C = M.A, M.C
HS, V = SC.HS, SC.V
PEN = json.load(open(f"{ROOT}/sim/2026-12-07_run9_cycle_model/calib.json"))["pen_ns"]
DRAM = {"nominal": dict(eta=0.845, pen_ns=PEN, L_ns=300), "pessimistic": dict(eta=0.845, pen_ns=28.0, L_ns=600)}
W17 = f"{ROOT}/work/run17"; D, NT, F = 1024, 149, 250e6
POS = [40, 100, 160, 220]


def plan_tiers(scr, xi):
    mode, B, rh = SC.SCREENS[scr]
    if mode == A.M3: return np.ones(D, np.uint8), mode
    Nh, Na = A.budgets(mode, B, rh, D); return A.front_end(xi.astype(np.int8), Nh, Na, mode)["tiers"], mode


if __name__ == "__main__":
    t0 = time.time()
    X = [V.q8(np.load(f"{W17}/{w}_hn.npy")[POS])[0] for w in ("wiki0", "code0")]; X = np.concatenate(X)
    # check: golden front-end tiers == the vectorised scan used in screens.py
    for s in SC.SCREENS:
        t, _ = plan_tiers(s, X[0]); assert (t.astype(int) == SC.tiers(X[:1], s)[0]).all(), s
    out = {"positions": "wiki0 + code0, positions 40/100/160/220 (spec head input)", "dram": DRAM, "head": {}}
    for dn, dk in DRAM.items():
        cfg = M.cfg(**dk); out["head"][dn] = {}
        for s in SC.SCREENS:
            ms, mb = [], []
            for x in X:
                t, mode = plan_tiers(s, x); pg = C.matrix_units(t, mode, NT)
                nb = NT * 256 * sum(len(rd) for _, parts in pg for rd in parts)
                T, _ = C.token([(pg, D, NT, s)], cfg); ms.append(T / cfg["f"] * 1e3); mb.append(nb / 1e6)
            out["head"][dn][s] = dict(ms=float(np.mean(ms)), MB=float(np.mean(mb)))
            print(dn, s, round(np.mean(ms), 3), round(np.mean(mb), 1), flush=True)
    # full token (Run-11 model with all fixes)
    eng = json.load(open(f"{ROOT}/sim/2026-12-08_run11_vu_token/engine_N3.0.json"))["pfhf"]
    FIX = dict(VU.VU_KV260, cmdq=True, tile_stream=True, kv_ports=4, kv_L_ns=300.0)
    tok = {}
    for ctx in (512, 2048):
        for dn in DRAM:
            for s in SC.SCREENS:
                for K in SC.KS:
                    vv = dict(FIX, ctx=ctx, p2_K=K)
                    Ts = [VU.token_time(e, vv, head_cyc=out["head"][dn][s]["ms"] * 1e-3 * F)[0] for e in eng]
                    tok[f"{dn}|ctx{ctx}|{s}|{K}"] = F / float(np.mean(Ts))
    # references: one-pass INT8 head (Run 10 I8n) and dense INT4 layers + INT8 head
    h10 = json.load(open(f"{ROOT}/sim/2026-12-07_run10_lm_head/cycle_results.json"))["head"]["nominal"]
    eD = json.load(open(f"{ROOT}/sim/2026-12-08_run11_vu_token/engine_D4.json"))["pfhf"]
    for ctx in (512, 2048):
        vv = dict(FIX, ctx=ctx, p2_K=0)
        tok[f"ref|ctx{ctx}|N3.0+I8head"] = F / float(np.mean([VU.token_time(e, vv, head_cyc=h10["I8n"]["ms"] * 1e-3 * F)[0] for e in eng]))
        tok[f"ref|ctx{ctx}|D4+I8head"] = F / float(np.mean([VU.token_time(e, vv, head_cyc=h10["I8n"]["ms"] * 1e-3 * F)[0] for e in eD]))
    out["tok_s"] = tok
    # tracker load per screen with that screen's tile period
    trk = {}
    for s in ("N3.0", "S2.0", "S1.0"):
        cyc = out["head"]["nominal"][s]["ms"] * 1e-3 * F / NT
        for K in (128, 512, 1024):
            st = []
            for x in X:
                t = SC.tiers(x[None], s); y = HS.screen(x[None], t)[:, 0]
                rows, _, stt = A.topk_tracker(y, None, K, fifo_depth=8, cyc_per_tile=cyc)
                assert (rows == A.topk_reference(y, None, K)[0]).all(); st.append(stt)
            trk[f"{s}|{K}"] = dict(tile_cycles=cyc, inserts_max=max(x["inserts"] for x in st), stall_max=max(x["stall_cycles"] for x in st),
                                   stall_mean=float(np.mean([x["stall_cycles"] for x in st])), max_fifo=max(x["max_fifo"] for x in st))
            print("tracker", s, K, trk[f"{s}|{K}"], flush=True)
    out["tracker"] = trk; out["sec"] = round(time.time() - t0)
    json.dump(out, open(f"{HERE}/head_time.json", "w"), indent=1); print("done", out["sec"])
