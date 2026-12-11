"""Run 18 E2: top-K tracker load in Gumbel mode with the S2.0 screen [sim, golden timed tracker on real keys].
Keys = sat36(y_int + n) of the real spec head input (the 8 positions of Run-17 head_time.py: wiki0 + code0, positions
40/100/160/220), noise from the golden Speck32/64 + segmented ROM (GSEED = the Speck test key, TOK = position), T = 1.0 / 0.7.
Tracker = golden topk_tracker (fill + heapify, 4-wide pre-filter, FIFO 8, 8-cycle inserts) with each screen's tile period
(Run-17 head_time.json, nominal DRAM). Also checks tracker rows == topk_reference.
usage (repo root): python3 sim/2026-12-11_run18_gumbel_s2/tracker_gumbel.py  (~3 min) -> tracker_gumbel.json"""
import sys, os, json, time, numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(f"{HERE}/../..")
sys.path.insert(0, f"{ROOT}/sim/2026-12-11_run17_head_screen"); import screens as SC
HS, A, V, Q = SC.HS, SC.A, SC.V, SC.Q
W17 = f"{ROOT}/work/run17"; POS = [40, 100, 160, 220]; F = 250e6; NT = 149
HT = json.load(open(f"{ROOT}/sim/2026-12-11_run17_head_screen/head_time.json"))
if __name__ == "__main__":
    t0 = time.time(); Q.load(f"{ROOT}/models/qwen3-0.6b"); hq = HS.build(); Su = hq["Su"][0]
    ROM, _ = A.gn_lut_seg(); rk = A.speck_round_keys(0x1918111009080100); ROWS = np.arange(HS.NV); out = {}
    hns = [(w, p, np.load(f"{W17}/{w}_hn.npy")[p]) for w in ("wiki0", "code0") for p in POS]
    for s in ("N3.0", "S2.0"):
        cyc = HT["head"]["nominal"][s]["ms"] * 1e-3 * F / NT
        for T in (1.0, 0.7):
            for K in (32, 128, 512):
                st = []
                for w, p, hn in hns:
                    xq, sx = V.q8(hn[None]); y = HS.screen(xq, SC.tiers(xq, s))[:, 0]
                    c = float(np.float32(sx[0]) / np.float32(16) * np.float32(Su)); gs, gsh = A.gn_scale_csr(T, c)
                    key = A.gumbel_unit_seg(y, ROWS, rk, p, ROM, gs, gsh)["key"]
                    rows, _, stt = A.topk_tracker(key, None, K, fifo_depth=8, cyc_per_tile=cyc)
                    assert (rows == A.topk_reference(key, None, K)[0]).all(); st.append(stt)
                r = dict(tile_cycles=cyc, inserts_max=max(x["inserts"] for x in st), inserts_mean=float(np.mean([x["inserts"] for x in st])),
                         stall_max=max(x["stall_cycles"] for x in st), stall_mean=float(np.mean([x["stall_cycles"] for x in st])),
                         max_fifo=max(x["max_fifo"] for x in st))
                out[f"{s}|T{T}|{K}"] = r; print(s, T, K, r, flush=True)
    out["sec"] = round(time.time() - t0); json.dump(out, open(f"{HERE}/tracker_gumbel.json", "w"), indent=1); print("done", out["sec"])
